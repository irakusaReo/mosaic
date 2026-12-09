"""Signed, hash-chained audit log (02 §8).

Each line is canonical JSON with keys seq, ts, event, subject, payload_sha256, prev_hash, hash
and sig, where hash = sha256(canonical_json(record without hash, sig) + prev_hash) and
sig = base64(Ed25519(hash)). Runtime events chain on from the head of the committed log.
"""

from __future__ import annotations

import base64
import binascii
import datetime as dt
import hashlib
import json
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

GENESIS = "0" * 64
EVENTS = frozenset({"release", "access", "scenario", "ask", "verify"})
FIELDS = frozenset({"seq", "ts", "event", "subject", "payload_sha256", "prev_hash", "hash", "sig"})


def canonical_json(obj: Any) -> str:
    """Sorted keys, no spaces, UTF-8 kept as is."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _hash(body: Mapping[str, Any], prev_hash: str) -> str:
    return hashlib.sha256((canonical_json(body) + prev_hash).encode("utf-8")).hexdigest()


def _lines(path: Path) -> list[str]:
    if not path.exists():
        return []
    return [ln for ln in path.read_text(encoding="utf-8", errors="replace").split("\n") if ln]


def head_of(path: Path) -> tuple[int, str]:
    """(seq, hash) of the last record, or (-1, GENESIS) for an empty or missing log."""
    lines = _lines(path)
    if not lines:
        return -1, GENESIS
    last = json.loads(lines[-1])
    return int(last["seq"]), str(last["hash"])


class AuditLog:
    """Append-only writer. Continues the file's own chain, or `base_head` if the file is new."""

    def __init__(
        self, path: Path, key: Ed25519PrivateKey, base_head: tuple[int, str] | None = None
    ) -> None:
        self.path = path
        self.key = key
        own = head_of(path)
        self._seq, self._prev = own if own[0] >= 0 or base_head is None else base_head

    def append(
        self, event: str, subject: str, payload: Mapping[str, Any], ts: str | None = None
    ) -> dict[str, Any]:
        if event not in EVENTS:
            raise ValueError(f"unknown audit event {event!r}; expected one of {sorted(EVENTS)}")
        body: dict[str, Any] = {
            "seq": self._seq + 1,
            "ts": ts or dt.datetime.now(dt.UTC).replace(microsecond=0).isoformat(),
            "event": event,
            "subject": subject,
            "payload_sha256": hashlib.sha256(canonical_json(payload).encode()).hexdigest(),
            "prev_hash": self._prev,
        }
        digest = _hash(body, self._prev)
        sig = base64.b64encode(self.key.sign(digest.encode("ascii"))).decode("ascii")
        record = {**body, "hash": digest, "sig": sig}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(canonical_json(record) + "\n")
        self._seq, self._prev = body["seq"], digest
        return record


def _record_ok(line: str, seq: int, prev: str, pub: Ed25519PublicKey) -> bool:
    try:
        rec = json.loads(line)
    except json.JSONDecodeError:
        return False
    if not isinstance(rec, dict) or set(rec) != FIELDS or canonical_json(rec) != line:
        return False
    if rec["seq"] != seq or rec["prev_hash"] != prev or rec["event"] not in EVENTS:
        return False
    body = {k: v for k, v in rec.items() if k not in ("hash", "sig")}
    if _hash(body, prev) != rec["hash"]:
        return False
    try:
        pub.verify(base64.b64decode(rec["sig"], validate=True), str(rec["hash"]).encode("ascii"))
    except (InvalidSignature, binascii.Error, ValueError):
        return False
    return True


def verify(paths: Iterable[Path], public_key: Ed25519PublicKey) -> dict[str, Any]:
    """Check one chain across files in order, from GENESIS. first_bad_seq = expected seq."""
    seq, prev, checked = 0, GENESIS, 0
    for path in paths:
        for line in _lines(path):
            if not _record_ok(line, seq, prev, public_key):
                return {"ok": False, "checked": checked, "first_bad_seq": seq}
            prev = str(json.loads(line)["hash"])
            seq, checked = seq + 1, checked + 1
    return {"ok": True, "checked": checked, "first_bad_seq": None}


def runtime_log(committed: Path, runtime: Path, key: Ed25519PrivateKey) -> AuditLog:
    """Writer for runtime events, chained from the committed head.

    A runtime file that no longer chains from the committed head (the committed log moved on)
    is renamed to `*.stale`, and a fresh runtime chain starts.
    """
    head = head_of(committed)
    lines = _lines(runtime)
    if lines:
        first = json.loads(lines[0])
        if (first.get("seq"), first.get("prev_hash")) != (head[0] + 1, head[1]):
            runtime.replace(runtime.with_name(runtime.name + ".stale"))
    return AuditLog(runtime, key, base_head=head)
