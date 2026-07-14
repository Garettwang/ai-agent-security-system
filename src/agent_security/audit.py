from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from Crypto.PublicKey import RSA

from .card_client import CHALLENGE_LEN, verify_signature


def audit_log(log_path: str | Path, command: str, challenge: bytes, signature: bytes) -> dict[str, Any]:
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "command": command,
        "challenge": challenge.hex(),
        "signature": signature.hex(),
    }
    path = Path(log_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as log_file:
        log_file.write(json.dumps(entry, ensure_ascii=False, separators=(",", ":")) + "\n")
        log_file.flush()
        os.fsync(log_file.fileno())
    return entry


def assert_audit_persisted(log_path: str | Path, expected_entry: dict[str, Any]) -> None:
    path = Path(log_path)
    if not path.exists():
        raise RuntimeError("audit log was not written before high-risk execution")

    expected_line = json.dumps(expected_entry, ensure_ascii=False, separators=(",", ":"))
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[-1] != expected_line:
        raise RuntimeError("latest audit log entry does not match the approved command")


def verify_audit_entry(entry: dict[str, Any], public_key: RSA.RsaKey) -> bool:
    for field in ("timestamp", "command", "challenge", "signature"):
        if field not in entry:
            return False

    try:
        challenge = bytes.fromhex(str(entry["challenge"]))
        signature = bytes.fromhex(str(entry["signature"]))
    except ValueError:
        return False

    if len(challenge) != CHALLENGE_LEN:
        return False
    return verify_signature(challenge, signature, public_key)


def verify_latest_audit_entry(log_path: str | Path, public_key: RSA.RsaKey) -> bool:
    path = Path(log_path)
    if not path.exists():
        return False

    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines:
        return False
    return verify_audit_entry(json.loads(lines[-1]), public_key)
