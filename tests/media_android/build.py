"""Build isolated playback probe. Does NOT install or touch ASTRA; use explicit adb commands afterwards."""
import os
from pathlib import Path
import shutil
import subprocess
ROOT=Path(__file__).resolve().parents[2]
SDK=Path(os.environ.get('ANDROID_SDK_ROOT',str(Path.home()/'Library/Android/sdk')))
TOOLS=SDK/'build-tools/37.0.0'
JAR=SDK/'platforms/android-37.0/android.jar'
OUT=ROOT/'build/media-android-probe'
JAVA=Path(subprocess.check_output(['/usr/libexec/java_home','-v','21'],text=True).strip())/'bin'

def run(*args):
    return subprocess.run([str(x) for x in args],check=True,capture_output=True,text=True).stdout
OUT.mkdir(parents=True,exist_ok=True)
for directory in ('classes','dex','assets'):
    shutil.rmtree(OUT/directory,ignore_errors=True);(OUT/directory).mkdir()
sample=ROOT/'build/jove-solar-2000.mp3'
if not sample.exists():raise SystemExit('Run public provider check first to fetch the official NASA solar recording.')
shutil.copy(sample,OUT/'assets/jove-solar-2000.mp3')
run(JAVA/'javac','-source','8','-target','8','-classpath',JAR,'-d',OUT/'classes',
    ROOT/'android/src/org/astra/terminal/NativeMediaBridge.java',ROOT/'tests/media_android/src/org/astra/mediaprobe/PlayerProbe.java')
run(TOOLS/'d8','--lib',JAR,'--min-api','28','--output',OUT/'dex',*sorted((OUT/'classes').rglob('*.class')))
run(TOOLS/'aapt2','link','-I',JAR,'--manifest',ROOT/'tests/media_android/AndroidManifest.xml',
    '-A',OUT/'assets','-0','mp3','-o',OUT/'unsigned.apk')
shutil.copy(OUT/'dex/classes.dex',OUT/'classes.dex')
run('zip','-j',OUT/'unsigned.apk',OUT/'classes.dex')
run(TOOLS/'zipalign','-f','4',OUT/'unsigned.apk',OUT/'aligned.apk')
key=OUT/'test-only.jks'
if not key.exists():run(JAVA/'keytool','-genkeypair','-keystore',key,'-storepass','android','-keypass','android',
    '-alias','test','-dname','CN=ASTRA isolated media probe','-keyalg','RSA','-validity','3650')
env=os.environ.copy();env['JAVA_HOME']=str(JAVA.parent)
subprocess.run([str(TOOLS/'apksigner'),'sign','--ks',str(key),'--ks-pass','pass:android',
    '--out',str(OUT/'probe.apk'),str(OUT/'aligned.apk')],check=True,env=env)
print(OUT/'probe.apk')
