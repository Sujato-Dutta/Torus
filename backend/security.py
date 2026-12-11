"""Local key custody, encrypted records, and credential-aware log redaction."""

import json
import os
import re
from pathlib import Path

from cryptography.fernet import Fernet


class RecordCipher:
    prefix = "fernet:"

    def __init__(self, directory: Path):
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / "storage.key"
        supplied = os.environ.get("TORUS_STORAGE_KEY")
        if supplied:
            key = supplied.encode()
        else:
            try:
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            except FileExistsError:
                key = path.read_bytes().strip()
            else:
                key = Fernet.generate_key()
                with os.fdopen(fd, "wb") as stream:
                    stream.write(key)
        self.fernet = Fernet(key)

    def seal(self, text: str) -> str:
        return self.prefix + self.fernet.encrypt(text.encode()).decode()

    def open(self, text: str) -> str:
        # Existing version-1 rows stay readable; explicit storage migration handles them.
        return self.fernet.decrypt(text[len(self.prefix):].encode()).decode() if text.startswith(self.prefix) else text


SECRET_PATTERN = re.compile(
    r"\b(?:sk-(?:proj-|ant-)?[A-Za-z0-9_-]{18,}|AIza[A-Za-z0-9_-]{30,}|AKIA[A-Z0-9]{16}|gh[pousr]_[A-Za-z0-9]{20,})\b"
)
PEM_PATTERN = re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")


def contains_secret(text: str) -> bool:
    return bool(SECRET_PATTERN.search(text) or PEM_PATTERN.search(text))


def redact(value, secrets=()):
    """Redact known keys and common credential shapes before durable/logged output."""
    serialized = json.dumps(value, ensure_ascii=True)
    for secret in secrets:
        if secret:
            serialized = serialized.replace(json.dumps(secret)[1:-1], "[REDACTED]")
    serialized = SECRET_PATTERN.sub("[REDACTED]", serialized)
    return json.loads(serialized)
