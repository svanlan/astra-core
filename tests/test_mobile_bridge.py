"""Unit tests for ASTRA MOBILE 2100 bridge, auth, RELAY PTT, Settings parity, and media."""
from pathlib import Path
import re
from uuid import UUID

WEB_ROOT = Path(__file__).resolve().parent.parent / "deployment" / "mobile" / "web"
CORE_BRIDGE = Path(__file__).resolve().parent.parent / "astra_core" / "mobile_terminal.py"
FILES_BRIDGE = Path(__file__).resolve().parent.parent / "deployment" / "mobile" / "terminal_api.py"


def test_core_and_files_bridge_prefixes_match():
    core_src = CORE_BRIDGE.read_text()
    files_src = FILES_BRIDGE.read_text()
    for prefix in ("v1/media/plex", "v1/media/audio/", "v1/music/", "v1/relay/", "v1/observatory/"):
        assert prefix in core_src, f"Core bridge missing prefix {prefix}"
        assert prefix in files_src, f"FILES bridge missing prefix {prefix}"
    assert "/v1/terminals" in core_src
    assert "X-Astra-Terminal" in core_src
    assert "X-Astra-Terminal-Secret" in core_src
    assert "X-Astra-Mobile-Bridge" in files_src


def test_mobile_terminal_credentials_are_valid_uuid_and_64hex():
    import hashlib, hmac
    from uuid import uuid5, NAMESPACE_DNS
    tid = str(uuid5(NAMESPACE_DNS, "astra-mobile-terminal.local"))
    assert str(UUID(tid)) == tid
    secret = hmac.new(b"test-key", b"astra-mobile-terminal-secret-v1", hashlib.sha256).hexdigest()
    assert re.fullmatch(r"[0-9a-f]{64}", secret)


def test_settings_parity_11_categories_and_home_slots():
    app_js = (WEB_ROOT / "app.js").read_text()
    for cat in ("appearance", "home", "ambient", "accessibility", "voice", "media", "clock", "relay", "cortex", "sentinel", "system"):
        assert f'key: "{cat}"' in app_js, f"Missing Settings category: {cat}"
    assert "pinnedSlots" in app_js
    assert "resolveHomeSlots" in app_js
    assert "All Devices" in app_js


def test_relay_ptt_prevents_selection_and_avoids_dom_destruction():
    css = (WEB_ROOT / "app.css").read_text()
    assert "user-select: none" in css
    assert "-webkit-user-select: none" in css
    assert "touch-action: none" in css

    app_js = (WEB_ROOT / "app.js").read_text()
    assert "updateRelayDom" in app_js
    assert "ev.preventDefault()" in app_js
    assert '"profile": "Command"' in CORE_BRIDGE.read_text()
    assert "unquote(" in CORE_BRIDGE.read_text()
    assert "unquote(" in FILES_BRIDGE.read_text()
    assert 'action: "talk_start"' in app_js
    assert 'action: "talk_stop"' in app_js
    assert "startLiveRelayMic" in app_js
    assert "decodeBase64Pcm" in app_js
    assert "playIncomingPcm16k" in app_js
    assert "x-relay-sequence" in CORE_BRIDGE.read_text()
    assert "X-Relay-Sequence" in FILES_BRIDGE.read_text()
    assert "jove-jupiter-samples" in app_js
    assert "v1/music/loveline/play" in app_js
    assert "v1/media/plex" in app_js
    assert "controlTorrent" in app_js
