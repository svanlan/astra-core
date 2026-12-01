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


def mux_camera(source, folder, keep_running, segment_start=0):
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
        self.thread = threading.Thread(target=self._run, args=(source,), daemon=True)
        self.thread.start()

    def _run(self, source):
        try:
            with TemporaryDirectory(prefix="astra-camera-") as folder:
                self.folder = Path(folder)
                segment_start = 0
                while time.monotonic() - self.last_access < IDLE_SECONDS:
                    try:
                        segment_start = mux_camera(
                            source,
                            self.folder,
                            lambda: time.monotonic() - self.last_access < IDLE_SECONDS,
                            segment_start=segment_start,
                        )
                    except Exception:
                        # FFmpeg errors can include the private RTSP URL.
                        segment_start = _next_segment_number(self.folder, segment_start)
                    if time.monotonic() - self.last_access >= IDLE_SECONDS:
                        break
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


async def start_relay(relays, entity):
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
        relay = relays[entity] = TapoRelay(source)
    deadline = time.monotonic() + START_TIMEOUT
    while relay.thread.is_alive() and time.monotonic() < deadline:
        if relay.read("audio-ready") is not None and relay.read("playlist.m3u8"):
            return relay
        await asyncio.sleep(0.15)
    return None
