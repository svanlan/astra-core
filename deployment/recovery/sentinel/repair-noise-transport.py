#!/usr/bin/env python3
"""Checked, operator-only repair for Tapo's ignored noise-sensor TCP option.

Default: diagnose source compatibility. --apply explicitly backs up and patches
the existing integration. Restart Home Assistant separately to load the change.
No configuration files or credentials are modified.
"""
import argparse
import ast
import hashlib
from pathlib import Path
import shutil

MARKER = "# SENTINEL: honor the configured TCP input transport."
OLD = '        LOGGER.debug(getStreamSource(self._config_entry, "stream2"))'
NEW = '''        # SENTINEL: honor the configured TCP input transport.
        source = getStreamSource(self._config_entry, "stream2")
        if self._config_entry.data.get("rtsp_transport") == "tcp" and source.startswith(("rtsp://", "rtsps://")):
            import shlex
            source = "-rtsp_transport tcp -i " + shlex.quote(source)
        LOGGER.debug("Starting noise detection with the configured transport")'''
INPUT = '            input_source=getStreamSource(self._config_entry, "stream2"),'


def repaired_source(original):
    if MARKER in original:
        return original
    if original.count(OLD) != 1 or original.count(INPUT) != 1:
        raise ValueError("Unrecognized integration source; no changes made")
    result = original.replace(OLD, NEW).replace(INPUT, '            input_source=source,')
    ast.parse(result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--source", type=Path, default=Path(
        "/var/lib/astra/homeassistant/config/custom_components/tapo_control/binary_sensor.py"))
    args = parser.parse_args()
    original = args.source.read_text()
    repaired = repaired_source(original)
    print("already_applied" if repaired == original else "compatible_patch_available")
    if args.apply and repaired != original:
        backup = args.source.with_suffix(".py.sentinel-pre-tcp.bak")
        if backup.exists():
            raise SystemExit("Backup already exists; inspect it before retrying")
        shutil.copy2(args.source, backup)
        args.source.write_text(repaired)
        print("patched_sha256=" + hashlib.sha256(repaired.encode()).hexdigest())


if __name__ == "__main__":
    main()
