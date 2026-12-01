#!/usr/bin/env python3
"""Copy authoritative tablet design tokens into the NEXUS stylesheet."""
from pathlib import Path
import re

root = Path(__file__).resolve().parents[1]
theme = (root / "theme/Theme.qml").read_text()
values = dict(re.findall(r'property color (\w+): "(#[\da-fA-F]+)"', theme))
tokens = {"base": "background", "rail": "rail", "surface": "surface", "inset": "panel", "line": "border",
          "control": "controlBorder", "ink": "text", "muted": "muted", "amber": "accent", "deep": "accentFill",
          "green": "success", "warn": "warning", "cyan": "cyan"}
path = root / "astra_core/nexus_web/nexus.css"
css = path.read_text()
line = ":root{" + ";".join(f"--{key}:{values[value]}" for key, value in tokens.items()) + (
    ";--faint:#101D24;--gap:10px;--fast:140ms;--display:Rajdhani,system-ui,sans-serif;"
    "--mono:ui-monospace,Menlo,Consolas,monospace}"
)
path.write_text(re.sub(r"(?m)^:root\{[^\n]+\}", line, css, count=1))
