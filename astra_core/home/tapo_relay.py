"""Bounded RTSP-to-HLS relay for explicitly configured cameras."""
import asyncio
import threading
import time
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory

from .tapo_config import credentials_for, load_sources, source_url

MAX_RELAYS = 4
IDLE_SECONDS = 20
START_TIMEOUT = 12
MAX_RESOURCE = 12 * 1024 * 1024


def normalize_video_packet(packet, state, video_step):
    """Repair missing or non-monotonic RTSP timestamps instead of dropping H.264 frames."""
    if not packet.size:
        return False
    first_dts = state["first_dts"]
    last_dts = state["last_dts"]
    raw_dts = packet.dts if packet.dts is not None else packet.pts
    if first_dts is None:
        if not packet.is_keyframe:
            return False
        first_dts = 0 if raw_dts is None else raw_dts
        state["first_dts"] = first_dts
    if raw_dts is None:
        dts = 0 if last_dts is None else last_dts + video_step
    else:
        dts = raw_dts - first_dts
        if last_dts is not None and dts <= last_dts:
            dts = last_dts + video_step
    pts = dts if packet.pts is None else max(dts, packet.pts - first_dts)
    state["last_dts"] = dts
    packet.dts = dts
    packet.pts = pts
    return True


def _next_segment_number(folder, minimum):
    highest = minimum - 1
    for path in folder.glob("segment-*.ts"):
        try:
            highest = max(highest, int(path.stem.split("-", 1)[1]))
        except ValueError:
            continue
    return highest + 1


def mux_camera(source, folder, keep_running, segment_start=0, opened=None):
    import av

    flags = "delete_segments+independent_segments+omit_endlist+temp_file"
    options = {
        "hls_time": "1",
        "hls_list_size": "5",
        "hls_flags": flags + ("+append_list+discont_start" if segment_start > 0 else ""),
        "hls_segment_filename": str(folder / "segment-%d.ts"),
    }
    if segment_start > 0:
        options["start_number"] = str(segment_start)
    input_options = {"rtsp_transport": "tcp", "fflags": "+genpts"}
    with av.logging.Capture(), av.open(source, options=input_options, timeout=(4, 4)) as camera:
        if opened is not None:
            opened()
        video = next(iter(camera.streams.video), None)
        audio = next(iter(camera.streams.audio), None)
        if not video or video.codec_context.name != "h264" or not audio:
            return _next_segment_number(folder, segment_start)
        rate = video.average_rate or video.guessed_rate or Fraction(25, 1)
        time_base = video.time_base or Fraction(1, 90000)
        video_step = max(1, round((1 / rate) / time_base))
        with av.open(str(folder / "playlist.m3u8"), "w", format="hls", options=options) as output:
            copied_video = output.add_stream_from_template(video)
            encoded_audio = output.add_stream("aac", rate=48000)
            encoded_audio.layout = "mono"
            encoded_audio.bit_rate = 64000
            resampler = av.AudioResampler(format="fltp", layout="mono", rate=48000)
            video_state = {"first_dts": None, "last_dts": None}
            samples = 0
            audio_started = False
            audio_deadline = time.monotonic() + 4
            for packet in camera.demux(video, audio):
                if not keep_running():
                    break
                if packet.stream == audio:
                    if video_state["first_dts"] is None:
                        continue
                    for frame in packet.decode():
                        frame.pts = None
                        for resampled in resampler.resample(frame):
                            resampled.pts = samples
                            resampled.time_base = Fraction(1, 48000)
                            samples += resampled.samples
                            encoded = encoded_audio.encode(resampled)
                            if encoded:
                                output.mux(encoded)
                                if not audio_started:
                                    audio_started = True
                                    (folder / "audio-ready").write_bytes(b"1")
                elif normalize_video_packet(packet, video_state, video_step):
                    packet.stream = copied_video
                    output.mux(packet)
                if not audio_started and time.monotonic() >= audio_deadline:
                    raise ValueError("No camera audio packets")
    return _next_segment_number(folder, segment_start)


class TapoRelay:
    def __init__(self, source):
        self.folder = None
        self.last_access = time.monotonic()
        self.reachability = None
        self.video = None
        self.thread = threading.Thread(target=self._run, args=(source,), daemon=True)
        self.thread.start()

    def _run(self, source):
        try:
            with TemporaryDirectory(prefix="astra-camera-") as folder:
                self.folder = Path(folder)
                segment_start = 0
                next_check = 0
                last_playlist = None

                def opened():
                    self.reachability = "reachable", time.monotonic()

                def keep_running():
                    nonlocal next_check, last_playlist
                    now = time.monotonic()
                    if now >= next_check:
                        next_check = now + 1
                        try:
                            modified = self.folder.joinpath("playlist.m3u8").stat().st_mtime_ns
                        except OSError:
                            modified = None
                        if modified is not None and modified != last_playlist:
                            last_playlist = modified
                            self.reachability = "reachable", now
                            self.video = "operational", now
                    return now - self.last_access < IDLE_SECONDS

                while time.monotonic() - self.last_access < IDLE_SECONDS:
                    attempted = time.monotonic()
                    try:
                        segment_start = mux_camera(
                            source,
                            self.folder,
                            keep_running,
                            segment_start=segment_start, opened=opened,
                        )
                    except Exception:
                        # FFmpeg errors can include the private RTSP URL.
                        segment_start = _next_segment_number(self.folder, segment_start)
                    now = time.monotonic()
                    if now - self.last_access >= IDLE_SECONDS:
                        break
                    if self.reachability is None or self.reachability[1] < attempted:
                        self.reachability = "unavailable", now
                    if self.video is None or now - self.video[1] >= 12 or self.video[0] == "unavailable":
                        self.video = "unavailable", now
                    time.sleep(0.25)
        finally:
            self.folder = None

    def read(self, resource):
        folder = self.folder
        if folder is None:
            return None
        try:
            with (folder / resource).open("rb") as file:
                data = file.read(MAX_RESOURCE + 1)
        except OSError:
            return None
        if 0 < len(data) <= MAX_RESOURCE:
            self.last_access = time.monotonic()
            return data
        return None


def mux_camera_safari(source, folder, keep_running, segment_start=0, opened=None):
    import av

    flags = "delete_segments+independent_segments+omit_endlist+temp_file"
    options = {
        "hls_time": "1",
        "hls_list_size": "6",
        "hls_flags": flags + ("+append_list+discont_start" if segment_start > 0 else ""),
        "hls_segment_filename": str(folder / "segment-%d.ts"),
    }
    if segment_start > 0:
        options["start_number"] = str(segment_start)
    input_options = {"rtsp_transport": "tcp", "fflags": "+genpts"}
    with av.logging.Capture(), av.open(source, options=input_options, timeout=(4, 4)) as camera:
        if opened is not None:
            opened()
        video = next(iter(camera.streams.video), None)
        audio = next(iter(camera.streams.audio), None)
        if not video or video.codec_context.name != "h264" or not audio:
            return _next_segment_number(folder, segment_start)
        rate = video.average_rate or video.guessed_rate or Fraction(25, 1)
        in_tb = video.time_base or Fraction(1, 90000)
        video_step = max(1, round((1 / rate) / in_tb))
        with av.open(str(folder / "playlist.m3u8"), "w", format="hls", options=options) as output:
            encoded_video = output.add_stream("libx264", rate=25)
            encoded_video.width = video.codec_context.width or 1280
            encoded_video.height = video.codec_context.height or 720
            encoded_video.pix_fmt = "yuv420p"
            encoded_video.time_base = Fraction(1, 90000)
            encoded_video.codec_context.time_base = Fraction(1, 90000)
            encoded_video.bit_rate = 1_200_000
            encoded_video.options = {
                "preset": "ultrafast",
                "tune": "zerolatency",
                "profile": "main",
                "x264-params": "keyint=25:min-keyint=25:scenecut=0:aud=1:repeat-headers=1",
            }
            encoded_audio = output.add_stream("aac", rate=48000)
            encoded_audio.layout = "mono"
            encoded_audio.bit_rate = 64000
            resampler = av.AudioResampler(format="fltp", layout="mono", rate=48000)
            video_state = {"first_dts": None, "last_dts": None}
            last_enc_pts = -1
            samples = 0
            audio_started = False
            audio_deadline = time.monotonic() + 4
            for packet in camera.demux(video, audio):
                if not keep_running():
                    break
                if packet.stream == audio:
                    if video_state["first_dts"] is None:
                        continue
                    # Clamp audio sample clock if it lags video by >250ms.
                    if last_enc_pts > 0 and (last_enc_pts / 90000) - (samples / 48000) > 0.25:
                        samples = int(last_enc_pts * 48000 / 90000)
                    for frame in packet.decode():
                        frame.pts = None
                        for resampled in resampler.resample(frame):
                            resampled.pts = samples
                            resampled.time_base = Fraction(1, 48000)
                            samples += resampled.samples
                            encoded = encoded_audio.encode(resampled)
                            if encoded:
                                output.mux(encoded)
                                if not audio_started:
                                    audio_started = True
                                    (folder / "audio-ready").write_bytes(b"1")
                elif normalize_video_packet(packet, video_state, video_step):
                    for frame in packet.decode():
                        pts_90k = int(round(float(packet.pts * in_tb) * 90000))
                        if pts_90k <= last_enc_pts:
                            pts_90k = last_enc_pts + 1800
                        last_enc_pts = pts_90k
                        frame.pts = pts_90k
                        frame.time_base = Fraction(1, 90000)
                        for enc_pkt in encoded_video.encode(frame):
                            output.mux(enc_pkt)
                if not audio_started and time.monotonic() >= audio_deadline:
                    raise ValueError("No camera audio packets")
            for enc_pkt in encoded_video.encode(None):
                output.mux(enc_pkt)
    return _next_segment_number(folder, segment_start)


class SafariRelay(TapoRelay):
    def _run(self, source):
        try:
            with TemporaryDirectory(prefix="astra-safari-cam-") as folder:
                self.folder = Path(folder)
                segment_start = 0
                next_check = 0
                last_playlist = None

                def opened():
                    self.reachability = "reachable", time.monotonic()

                def keep_running():
                    nonlocal next_check, last_playlist
                    now = time.monotonic()
                    if now >= next_check:
                        next_check = now + 1
                        try:
                            modified = self.folder.joinpath("playlist.m3u8").stat().st_mtime_ns
                        except OSError:
                            modified = None
                        if modified is not None and modified != last_playlist:
                            last_playlist = modified
                            self.reachability = "reachable", now
                            self.video = "operational", now
                    return now - self.last_access < 30

                while time.monotonic() - self.last_access < 30:
                    attempted = time.monotonic()
                    try:
                        segment_start = mux_camera_safari(
                            source,
                            self.folder,
                            keep_running,
                            segment_start=segment_start,
                            opened=opened,
                        )
                    except Exception:
                        segment_start = _next_segment_number(self.folder, segment_start)
                    now = time.monotonic()
                    if now - self.last_access >= 30:
                        break
                    if self.reachability is None or self.reachability[1] < attempted:
                        self.reachability = "unavailable", now
                    if self.video is None or now - self.video[1] >= 12 or self.video[0] == "unavailable":
                        self.video = "unavailable", now
                    time.sleep(0.25)
        finally:
            self.folder = None


async def start_relay(relays, entity, relay_cls=TapoRelay):
    relay = relays.get(entity)
    if not relay or not relay.thread.is_alive():
        sources = load_sources()
        try:
            source = source_url(credentials_for(sources[entity], sources))
        except (KeyError, ValueError, TypeError, AttributeError):
            return None
        active = {key: value for key, value in relays.items() if value.thread.is_alive()}
        relays.clear()
        relays.update(active)
        if len(relays) >= MAX_RELAYS:
            return None
        relay = relays[entity] = relay_cls(source)
    deadline = time.monotonic() + START_TIMEOUT
    while relay.thread.is_alive() and time.monotonic() < deadline:
        if relay.read("audio-ready") is not None and relay.read("playlist.m3u8"):
            return relay
        await asyncio.sleep(0.15)
    return None
