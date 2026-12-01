"""Read allowlisted secrets from systemd's service-scoped credential directory."""
from pathlib import Path
import os


def home_assistant_token():
    directory = os.environ.get("CREDENTIALS_DIRECTORY")
    if not directory:
        return None
    path = Path(directory) / "aegis-home-assistant"
    try:
        with path.open("rb") as credential:
            value = credential.read(8193)
    except FileNotFoundError:
        return None
    if not 0 < len(value) <= 8192:
        raise ValueError("The Home Assistant credential has an invalid size.")
    return value.decode("ascii").strip()


def service_vault_key():
    directory = os.environ.get("CREDENTIALS_DIRECTORY")
    if not directory:
        return None
    try:
        return (Path(directory) / "astra-vault-key").read_bytes().strip()
    except FileNotFoundError:
        return None
