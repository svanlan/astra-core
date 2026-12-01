import io,urllib.request,zipfile,hashlib,json
from pathlib import Path
url='https://dl.google.com/android/repository/android-ndk-r30-darwin.zip'
class RemoteZip(io.RawIOBase):
 def __init__(self):
  with urllib.request.urlopen(urllib.request.Request(url,method='HEAD')) as r:self.size=int(r.headers['Content-Length'])
  self.pos=0
 def seekable(self):return True
 def tell(self):return self.pos
 def seek(self,offset,whence=0):
  self.pos=offset if whence==0 else self.pos+offset if whence==1 else self.size+offset;return self.pos
 def read(self,size=-1):
  if size<0:size=self.size-self.pos
  size=min(size,self.size-self.pos)
  if size<=0:return b''
  req=urllib.request.Request(url,headers={'Range':f'bytes={self.pos}-{self.pos+size-1}'})
  with urllib.request.urlopen(req,timeout=60) as r:
   if r.status!=206:raise RuntimeError('Range requests unavailable; refused full SDK download')
   data=r.read(size)
  self.pos+=len(data);return data
root=Path('third_party/android-cxx-r30');root.mkdir(exist_ok=True)
with zipfile.ZipFile(RemoteZip()) as archive:
 name=next(n for n in archive.namelist() if n.endswith('sysroot/usr/lib/aarch64-linux-android/libc++_shared.so'))
 data=archive.read(name);(root/'libc++_shared.so').write_bytes(data)
 license_name=next(n for n in archive.namelist() if n.endswith('NOTICE'))
 (root/'NOTICE').write_bytes(archive.read(license_name))
(root/'source.json').write_text(json.dumps({'url':url,'entry':name,'sha256':hashlib.sha256(data).hexdigest(),'scope':'One shared C++ runtime for all Android native libraries; existing SDK unchanged'},indent=2))
print('Prepared official Android r30 ARM64 shared C++ runtime:',len(data),'bytes')
