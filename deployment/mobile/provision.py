"""Initialize a new FILES mobile password interactively. Credentials never enter Docker arguments."""
import getpass
import hashlib
import json
import os
from pathlib import Path
import secrets
import sys
import warnings

path = Path(sys.argv[1])
key = Path(sys.argv[2]).read_text().strip()
warnings.simplefilter("error", getpass.GetPassWarning)
password = getpass.getpass("New ASTRA MOBILE password (at least 16 characters): ")
if not 16 <= len(password) <= 128 or password != getpass.getpass("Repeat ASTRA MOBILE password: "):
    raise SystemExit("Password requirements or confirmation failed.")
salt = secrets.token_bytes(16)
digest = hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1)
with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o400), "w") as config:
    os.fchown(config.fileno(), 65532, 65532)
    json.dump({"core_key": key, "salt": salt.hex(), "password": digest.hex()}, config)
