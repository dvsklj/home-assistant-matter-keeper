"""Small sealed file with atomic replacement. Called in a worker thread."""

import json
import os
import re
import tempfile
from dataclasses import asdict
from pathlib import Path

from cryptography.fernet import Fernet

from .model import Record


def atomic(path, content):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        tmp = Path(out.name)
        try:
            os.fchmod(out.fileno(), 0o600)
            out.write(content)
            out.flush()
            os.fsync(out.fileno())
            out.close()
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)
    fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class Vault:
    def __init__(self, base):
        self.root = Path(base)
        self.key = self.root / "vault.key"
        self.file = self.root / "devices.bin"

    def load(self):
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.root.is_symlink() or self.file.is_symlink() or self.key.is_symlink():
            raise ValueError("Unsafe vault path")
        os.chmod(self.root, 0o700)
        if not self.file.exists() and not self.key.exists():
            atomic(self.key, Fernet.generate_key())
            self.write([], False, 0)
        if not (self.file.is_file() and self.key.is_file()):
            raise ValueError("Incomplete vault. Restore both files together.")
        for path in (self.key, self.file):
            os.chmod(path, 0o600)
        self.box = Fernet(self.key.read_bytes())
        data = json.loads(self.box.decrypt(self.file.read_bytes()))
        if data["version"] != 1:
            raise ValueError("Unsupported vault version")
        records = [Record(**item) for item in data["records"]]
        if len({r.key[2] for r in records}) != len(records):
            raise ValueError("Conflicting records")
        return records, data["paused"], data["next"]

    def positions(self):
        path = self.root / "positions.json"
        if not path.exists():
            return {}
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 100000:
            raise ValueError("Invalid positions file")
        items = json.loads(path.read_text())
        if not isinstance(items, list) or len(items) > 256:
            raise ValueError("Invalid positions list")
        result = {}
        for item in items:
            if not isinstance(item, dict):
                raise ValueError("Invalid position")
            target, product = item.get("entity_id"), item.get("product")
            if (
                not isinstance(target, str)
                or not re.fullmatch(r"light\.[a-z0-9_]{1,200}", target)
                or target in result
                or not isinstance(product, list)
                or len(product) != 2
                or not all(type(value) is int and 1 <= value <= 65535 for value in product)
                or not all(
                    isinstance(item.get(key), str) and 1 <= len(item[key].strip()) <= 100
                    for key in ("name", "area", "row")
                )
            ):
                raise ValueError("Invalid or duplicate light position")
            result[target] = {
                "product": product,
                **{key: item[key].strip() for key in ("name", "area", "row")},
            }
        return result

    def write(self, records, paused, deadline):
        box = getattr(self, "box", None) or Fernet(self.key.read_bytes())
        payload = {
            "version": 1,
            "paused": paused,
            "next": deadline,
            "records": [asdict(r) for r in records],
        }
        atomic(self.file, box.encrypt(json.dumps(payload).encode()))
