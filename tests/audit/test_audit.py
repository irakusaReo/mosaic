"""Signed, hash-chained audit log (02 §8)."""

import json
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from mosaic.audit import (
    GENESIS,
    AuditLog,
    canonical_json,
    head_of,
    runtime_log,
    verify,
)
from mosaic.config import REPO_ROOT

COMMITTED = REPO_ROOT / "data" / "releases" / "audit.log.jsonl"
PUBKEY = REPO_ROOT / "data" / "releases" / "audit_pubkey.pem"


@pytest.fixture
def key() -> Ed25519PrivateKey:
    return Ed25519PrivateKey.generate()


def _log(tmp_path: Path, key: Ed25519PrivateKey, n: int = 5) -> Path:
    path = tmp_path / "audit.log.jsonl"
    log = AuditLog(path, key)
    for i in range(n):
        log.append("release", f"MOS-PRS-2025010{i}-abcdef", {"i": i, "note": "synthetic"})
    return path


def test_canonical_json_is_sorted_and_compact() -> None:
    assert (
        canonical_json({"b": 1, "a": [1, {"d": 2, "c": "é"}]}) == '{"a":[1,{"c":"é","d":2}],"b":1}'
    )


def test_chain_verifies(tmp_path: Path, key: Ed25519PrivateKey) -> None:
    path = _log(tmp_path, key)
    out = verify([path], key.public_key())
    assert out == {"ok": True, "checked": 5, "first_bad_seq": None}
    first = json.loads(path.read_text(encoding="utf-8").splitlines()[0])
    assert first["seq"] == 0 and first["prev_hash"] == GENESIS
    assert set(first) == {
        "seq",
        "ts",
        "event",
        "subject",
        "payload_sha256",
        "prev_hash",
        "hash",
        "sig",
    }


@pytest.mark.parametrize("line_no", [0, 2, 4])
def test_flipping_one_byte_points_at_that_line(
    tmp_path: Path, key: Ed25519PrivateKey, line_no: int
) -> None:
    path = _log(tmp_path, key)
    lines = path.read_bytes().split(b"\n")
    for pos in (5, len(lines[line_no]) // 2, len(lines[line_no]) - 3):
        bad = list(lines)
        b = bytearray(bad[line_no])
        b[pos] ^= 0x01
        bad[line_no] = bytes(b)
        path.write_bytes(b"\n".join(bad))
        out = verify([path], key.public_key())
        assert out["ok"] is False
        assert out["first_bad_seq"] == line_no, (line_no, pos)


def test_reordering_is_detected(tmp_path: Path, key: Ed25519PrivateKey) -> None:
    path = _log(tmp_path, key)
    lines = path.read_text(encoding="utf-8").splitlines()
    lines[1], lines[2] = lines[2], lines[1]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    out = verify([path], key.public_key())
    assert out["ok"] is False and out["first_bad_seq"] == 1


def test_dropping_a_line_is_detected(tmp_path: Path, key: Ed25519PrivateKey) -> None:
    path = _log(tmp_path, key)
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join(lines[:2] + lines[3:]) + "\n", encoding="utf-8")
    assert verify([path], key.public_key())["first_bad_seq"] == 2


def test_wrong_key_fails(tmp_path: Path, key: Ed25519PrivateKey) -> None:
    path = _log(tmp_path, key)
    other = Ed25519PrivateKey.generate().public_key()
    assert verify([path], other) == {"ok": False, "checked": 0, "first_bad_seq": 0}


def test_append_continues_an_existing_file(tmp_path: Path, key: Ed25519PrivateKey) -> None:
    path = _log(tmp_path, key, n=2)
    AuditLog(path, key).append("verify", "manual", {})
    assert verify([path], key.public_key()) == {"ok": True, "checked": 3, "first_bad_seq": None}


def test_unknown_event_rejected(tmp_path: Path, key: Ed25519PrivateKey) -> None:
    with pytest.raises(ValueError):
        AuditLog(tmp_path / "a.jsonl", key).append("delete", "x", {})


def test_runtime_chains_from_committed_head(tmp_path: Path, key: Ed25519PrivateKey) -> None:
    committed = _log(tmp_path, key, n=3)
    runtime = tmp_path / "runtime" / "audit_runtime.jsonl"
    rlog = runtime_log(committed, runtime, key)
    rlog.append("access", "/presence", {"release_id": "MOS-PRS-20250106-abcdef"})
    rlog.append("ask", "question", {"q_sha256": "0" * 64})
    first = json.loads(runtime.read_text(encoding="utf-8").splitlines()[0])
    seq, digest = head_of(committed)
    assert first["seq"] == seq + 1 and first["prev_hash"] == digest
    assert verify([committed, runtime], key.public_key()) == {
        "ok": True,
        "checked": 5,
        "first_bad_seq": None,
    }
    # a later runtime writer keeps chaining from the runtime file's own head
    runtime_log(committed, runtime, key).append("scenario", "displacement", {})
    assert verify([committed, runtime], key.public_key())["checked"] == 6


def test_stale_runtime_file_is_set_aside(tmp_path: Path, key: Ed25519PrivateKey) -> None:
    committed = _log(tmp_path, key, n=2)
    runtime = tmp_path / "audit_runtime.jsonl"
    runtime_log(committed, runtime, key).append("access", "/x", {})
    AuditLog(committed, key).append("release", "MOS-NEW", {})  # committed log moved on
    runtime_log(committed, runtime, key).append("access", "/y", {})
    assert verify([committed, runtime], key.public_key())["ok"] is True
    assert (tmp_path / "audit_runtime.jsonl.stale").exists()


def test_committed_log_covers_every_release() -> None:
    from cryptography.hazmat.primitives.serialization import load_pem_public_key

    pub = load_pem_public_key(PUBKEY.read_bytes())
    out = verify([COMMITTED], pub)  # type: ignore[arg-type]
    manifests = list((REPO_ROOT / "data" / "releases").glob("*/*.manifest.json"))
    assert out == {"ok": True, "checked": len(manifests), "first_bad_seq": None}
    subjects = {
        json.loads(line)["subject"] for line in COMMITTED.read_text(encoding="utf-8").splitlines()
    }
    assert subjects == {json.loads(p.read_text(encoding="utf-8"))["release_id"] for p in manifests}
