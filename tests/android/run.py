#!/usr/bin/env python3
"""Build and run isolated API-28 Keystore tests; never touches org.astra.terminal data."""
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[2]
SDK = Path(os.environ.get("ANDROID_SDK_ROOT", str(Path.home() / "Library/Android/sdk")))
TOOLS = SDK / "build-tools/37.0.0"
JAR = SDK / "platforms/android-37.0/android.jar"
OUT = ROOT / "build/credential-tests"
JAVA = Path(subprocess.check_output(["/usr/libexec/java_home", "-v", "21"], text=True).strip()) / "bin"
ADB = str(SDK / "platform-tools/adb")

def run(*args):
    return subprocess.run([str(a) for a in args], check=True, text=True, capture_output=True).stdout

OUT.mkdir(parents=True, exist_ok=True)
for name in ("classes", "dex"):
    shutil.rmtree(OUT / name, ignore_errors=True)
    (OUT / name).mkdir()
run(JAVA / "javac", "-source", "8", "-target", "8", "-classpath", JAR, "-d", OUT / "classes",
    ROOT / "android/src/org/astra/terminal/CoreTokenStore.java",
    ROOT / "tests/android/src/org/astra/credentialtests/CredentialTests.java")
run(TOOLS / "d8", "--lib", JAR, "--min-api", "28", "--output", OUT / "dex",
    *sorted((OUT / "classes").rglob("*.class")))
run(TOOLS / "aapt2", "link", "-I", JAR, "--manifest", ROOT / "tests/android/AndroidManifest.xml",
    "-o", OUT / "unsigned.apk")
shutil.copy(OUT / "dex/classes.dex", OUT / "classes.dex")
run("zip", "-j", OUT / "unsigned.apk", OUT / "classes.dex")
run(TOOLS / "zipalign", "-f", "4", OUT / "unsigned.apk", OUT / "aligned.apk")
key = OUT / "test-only.jks"
if not key.exists():
    run(JAVA / "keytool", "-genkeypair", "-keystore", key, "-storepass", "android", "-keypass", "android",
        "-alias", "test", "-dname", "CN=ASTRA isolated tests", "-keyalg", "RSA", "-validity", "3650")
env = os.environ.copy()
env["JAVA_HOME"] = str(JAVA.parent)
subprocess.run([str(TOOLS / "apksigner"), "sign", "--ks", str(key), "--ks-pass", "pass:android",
                "--out", str(OUT / "tests.apk"), str(OUT / "aligned.apk")], check=True, env=env)
run(ADB, "install", "-r", OUT / "tests.apk")
for phase in ("regression", "seed", "restore", "update-restore"):
    run(ADB, "shell", "am", "force-stop", "org.astra.credentialtests")
    if phase == "update-restore":
        run(ADB, "install", "-r", OUT / "tests.apk")
    actual = "restore" if phase == "update-restore" else phase
    output = run(ADB, "shell", "am", "instrument", "-w", "-e", "phase", actual,
                 "org.astra.credentialtests/org.astra.credentialtests.CredentialTests")
    if "PASS: " + actual not in output or "INSTRUMENTATION_CODE: -1" not in output:
        raise RuntimeError("Isolated credential test failed: " + output)
    print("PASS:", phase)
print("Only org.astra.credentialtests was installed/tested; real ASTRA data was untouched.")
