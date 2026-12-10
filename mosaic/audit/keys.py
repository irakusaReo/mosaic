"""Audit signing keys (02 §8). The private key never enters git or the logs.

Private key: base64 of the 32 raw Ed25519 bytes, from MOSAIC_AUDIT_SIGNING_KEY or .keys/.
Public key: PEM (SubjectPublicKeyInfo), committed as data/releases/audit_pubkey.pem.
"""

from __future__ import annotations

import base64
import os
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

from mosaic.config import REPO_ROOT

KEY_ENV = "MOSAIC_AUDIT_SIGNING_KEY"
PRIVATE_KEY_PATH = REPO_ROOT / ".keys" / "audit_ed25519"
PUBLIC_KEY_PATH = REPO_ROOT / "data" / "releases" / "audit_pubkey.pem"
COMMITTED_LOG = REPO_ROOT / "data" / "releases" / "audit.log.jsonl"
RUNTIME_LOG = REPO_ROOT / "data" / "runtime" / "audit_runtime.jsonl"


class KeyExistsError(FileExistsError):
    """Refusing to replace a key that has already signed the committed log."""


def keygen(
    private_path: Path = PRIVATE_KEY_PATH, public_path: Path = PUBLIC_KEY_PATH, force: bool = False
) -> Path:
    """Write a new key pair (private key mode 600); return the public key path. The private key
    is never returned or printed here: `mosaic audit export-key --base64` prints it on request."""
    if private_path.exists() and not force:
        raise KeyExistsError(f"{private_path} exists; use --force to rotate (then re-sign the log)")
    key = Ed25519PrivateKey.generate()
    b64 = base64.b64encode(key.private_bytes_raw()).decode("ascii")
    private_path.parent.mkdir(parents=True, exist_ok=True)
    # created 600 from the start, so the key is never readable by others even briefly
    fd = os.open(private_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="ascii") as fh:
        fh.write(b64 + "\n")
    private_path.chmod(0o600)
    public_path.parent.mkdir(parents=True, exist_ok=True)
    public_path.write_bytes(
        key.public_key().public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        )
    )
    return public_path


def export_key(private_path: Path = PRIVATE_KEY_PATH) -> str:
    """The base64 private key, for the operator to paste into Render's environment."""
    if not private_path.exists():
        raise FileNotFoundError(f"no audit key at {private_path}: run `mosaic audit keygen`")
    return private_path.read_text(encoding="ascii").strip()


def load_signing_key(private_path: Path = PRIVATE_KEY_PATH) -> Ed25519PrivateKey:
    b64 = os.environ.get(KEY_ENV) or (
        private_path.read_text(encoding="ascii").strip() if private_path.exists() else ""
    )
    if not b64:
        raise FileNotFoundError(f"no audit key: set {KEY_ENV} or run `mosaic audit keygen`")
    return Ed25519PrivateKey.from_private_bytes(base64.b64decode(b64, validate=True))


def load_public_key(public_path: Path = PUBLIC_KEY_PATH) -> Ed25519PublicKey:
    key = serialization.load_pem_public_key(public_path.read_bytes())
    if not isinstance(key, Ed25519PublicKey):
        raise TypeError(f"{public_path} is not an Ed25519 public key")
    return key
