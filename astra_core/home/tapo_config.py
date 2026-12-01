"""Private RTSP source configuration for the camera relay."""
import ipaddress
import json
import re
from pathlib import Path
from urllib.parse import quote

CONFIG = Path("/var/lib/astra/tapo-rtsp.json")
CAMERA_ENTITY = re.compile(r"camera\.[a-z0-9_]{1,200}")


def source_url(source):
    address = ipaddress.IPv4Address(source["address"])
    if not address.is_private or address.is_loopback or address.is_unspecified or address.is_multicast:
        raise ValueError("Enter a private camera IPv4 address.")
    stream = source.get("stream", "stream1")
    if stream not in ("stream1", "stream2"):
        raise ValueError("Enter stream1 or stream2.")
    user, password = (source[key] for key in ("username", "password"))
    if any(not isinstance(value, str) or not value or len(value) > 256
           or any(ord(character) < 32 for character in value) for value in (user, password)):
        raise ValueError("Enter valid camera account credentials.")
    return f"rtsp://{quote(user, safe='')}:{quote(password, safe='')}@{address}:554/{stream}"


def credentials_for(source, sources):
    shared_from = source.get("shared_from")
    if shared_from:
        account = sources[shared_from]
        return {**source, "username": account["username"], "password": account["password"]}
    return source


def load_sources():
    try:
        with CONFIG.open() as file:
            sources = json.load(file) if CONFIG.stat().st_size <= 65536 else {}
            return sources if isinstance(sources, dict) else {}
    except (OSError, ValueError):
        return {}


def main():
    import grp
    import os
    import tempfile
    import sys
    from getpass import getpass

    if os.geteuid() != 0 or not os.isatty(0):
        raise SystemExit("Run with sudo in an interactive Ubuntu terminal.")
    if len(sys.argv) == 4:
        print("Which camera is at " + sys.argv[1] + "?")
        print("1. Jensen’s bedroom")
        print("2. Basement 3D printer")
        choice = input("Enter 1 or 2: ").strip()
        while choice not in ("1", "2"):
            choice = input("Enter 1 or 2: ").strip()
        entity = sys.argv[int(choice) + 1]
        address = sys.argv[1]
    else:
        entity = input("Home Assistant camera entity ID: ").strip()
        address = input("Camera IPv4 address: ").strip()
    if not CAMERA_ENTITY.fullmatch(entity):
        raise SystemExit("Enter a valid camera entity ID.")
    sources = load_sources()
    source = {"address": address, "stream": input("RTSP stream [stream1]: ").strip() or "stream1"}
    accounts = [key for key, account in sources.items()
                if key != entity and isinstance(account, dict) and account.get("username") and account.get("password")]
    if accounts:
        for index, account in enumerate(accounts, 1):
            print(f"{index}. Reuse account saved for {account}")
        print("0. Enter a separate account")
        choice = input("Account [1]: ").strip() or "1"
        while choice not in [str(index) for index in range(len(accounts) + 1)]:
            choice = input("Account [1]: ").strip() or "1"
        if choice != "0":
            source["shared_from"] = accounts[int(choice) - 1]
    if "shared_from" not in source:
        source["username"] = getpass("Tapo Camera Account username: ")
        source["password"] = getpass("Tapo Camera Account password: ")
    try:
        url = source_url(credentials_for(source, sources))
        import av
        with av.logging.Capture(), av.open(url, options={"rtsp_transport": "tcp"}, timeout=(4, 4)) as media:
            video = next(iter(media.streams.video), None)
            audio = next(iter(media.streams.audio), None)
            if not video or video.codec_context.name != "h264" or not audio:
                raise ValueError
            print("Verified video: H.264. Audio:", audio.codec_context.name)
    except Exception:
        raise SystemExit("RTSP verification failed. No configuration was saved.") from None

    if "shared_from" in source and any(isinstance(item, dict) and item.get("shared_from") == entity
                                       for item in sources.values()):
        raise SystemExit("This account is already shared. Enter its credentials to update it.")
    sources[entity] = source
    fd, name = tempfile.mkstemp(dir=CONFIG.parent, prefix=".tapo-")
    try:
        with os.fdopen(fd, "w") as file:
            os.fchown(file.fileno(), 0, grp.getgrnam("astra").gr_gid)
            os.fchmod(file.fileno(), 0o640)
            json.dump(sources, file)
            file.flush()
            os.fsync(file.fileno())
        os.replace(name, CONFIG)
    finally:
        Path(name).unlink(missing_ok=True)
    print("Saved on Ubuntu. No service restart was performed.")


if __name__ == "__main__":
    main()
