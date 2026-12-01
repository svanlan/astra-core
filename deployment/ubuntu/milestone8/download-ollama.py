"""Fetch and verify the official Linux CPU-capable Ollama distribution."""
import hashlib,json,sys,tarfile,urllib.request
from pathlib import Path
root=Path(sys.argv[1]);root.mkdir(parents=True,exist_ok=True)
request=urllib.request.Request('https://api.github.com/repos/ollama/ollama/releases/latest',headers={'User-Agent':'ASTRA-Milestone8-Setup'})
with urllib.request.urlopen(request,timeout=60) as response:release=json.load(response)
asset=next(a for a in release['assets'] if a['name']=='ollama-linux-amd64.tar.zst')
digest=asset.get('digest','')
if not digest.startswith('sha256:'):raise RuntimeError('Official release asset has no SHA256 digest; refusing unverified install.')
archive=root/'ollama-linux-amd64.tar.zst'
if not archive.exists() or hashlib.file_digest(archive.open('rb'),'sha256').hexdigest()!=digest[7:]:
 print('Downloading official Ollama '+release['tag_name'],flush=True)
 with urllib.request.urlopen(asset['browser_download_url'],timeout=120) as response,archive.open('wb') as output:
  while block:=response.read(8*1024*1024):output.write(block)
if hashlib.file_digest(archive.open('rb'),'sha256').hexdigest()!=digest[7:]:raise RuntimeError('Ollama SHA256 verification failed.')
destination=root/release['tag_name'];destination.mkdir(exist_ok=True)
if (root/'release.json').is_file() and (destination/'bin/ollama').is_file():
 previous=json.loads((root/'release.json').read_text())
 if previous.get('sha256')==digest[7:] and previous.get('directory')==str(destination):
  print('Reusing verified official Ollama '+release['tag_name'],flush=True)
  sys.exit(0)
with tarfile.open(archive,mode='r:*') as source:source.extractall(destination,filter='data')
if not (destination/'bin/ollama').is_file():raise RuntimeError('Unexpected Ollama archive layout.')
(root/'release.json').write_text(json.dumps({'version':release['tag_name'],'sha256':digest[7:],'directory':str(destination)}))
print('Verified official Ollama '+release['tag_name'],flush=True)
