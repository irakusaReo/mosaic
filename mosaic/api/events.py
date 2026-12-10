"""Runtime audit events (02 §8): access to downloads and verify calls, chained from the
committed log head into the runtime file. Without a signing key, events are not written and
/health reports audit_signing: false."""

from __future__ import annotations

import logging
import threading
from collections.abc import Mapping
from typing import Any

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from mosaic.api.repository import Repository
from mosaic.audit import load_signing_key, runtime_log
from mosaic.audit.log import AuditLog

log = logging.getLogger("mosaic.api")


class RuntimeAudit:
    def __init__(self, repo: Repository) -> None:
        self.repo = repo
        self._lock = threading.Lock()
        self._writer: AuditLog | None = None  # opened once: it keeps the chain head in memory
        self.key: Ed25519PrivateKey | None
        try:
            self.key = load_signing_key()
        except FileNotFoundError:
            log.warning("no audit signing key: runtime audit events are disabled")
            self.key = None

    @property
    def enabled(self) -> bool:
        return self.key is not None

    def record(self, event: str, subject: str, payload: Mapping[str, Any]) -> None:
        if self.key is None:
            return
        with self._lock:
            if self._writer is None:
                self._writer = runtime_log(
                    self.repo.committed_audit, self.repo.s.runtime_audit_path, self.key
                )
            self._writer.append(event, subject, payload)
