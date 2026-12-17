"""Bundle the portable player into one offline HTML file, without ASTRA code."""
from pathlib import Path
import base64
import json
import re

root = Path(__file__).resolve().parents[1]
assets = root / "astra_core/kids_web"
html = (assets / "jw_play.html").read_text()
sounds = {
    wav.stem[3:]: "data:audio/wav;base64," + base64.b64encode(wav.read_bytes()).decode()
    for wav in sorted(assets.glob("jw_*.wav"))
}
html = re.sub(
    r'<script src="(jw_\w+\.js)"></script>',
    lambda match: "<script>\n" + (assets / match[1]).read_text() + "\n</script>",
    html,
)
html = html.replace("const canvas=document", "const audioFiles=" + json.dumps(sounds) + "\nconst canvas=document")
html = html.replace('mountJensen(canvas,"",', 'mountJensen(canvas,id=>audioFiles[id],')
out = root / "build/jensen/Jensens-World.html"
out.parent.mkdir(exist_ok=True, parents=True)
out.write_text(html)
print(out)
