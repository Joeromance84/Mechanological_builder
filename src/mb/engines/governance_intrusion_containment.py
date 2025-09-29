import json
import time
import hashlib
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

class _FallbackCrypto:
    def sign(self, b: bytes) -> str:
        return hashlib.sha256(b).hexdigest()
    def verify(self, b: bytes, sig: str) -> bool:
        return hashlib.sha256(b).hexdigest() == sig
crypto_manager = _FallbackCrypto()

class _FallbackAudit:
    def __init__(self):
        self._log = []
    def append(self, name: str, payload: Dict[str, Any]):
        self._log.append((name, payload))
    def get_logs(self) -> List[Dict[str, Any]]:
        return [payload for _, payload in self._log]
audit_logger = _FallbackAudit()

class GovernanceIntrusionContainment:
    """
    Governance engine for integrity checks and intrusion detection.
    Provides:
      - events: in-memory list of latest check events (for tests/inspection)
      - periodic_integrity_check: computes and logs verification results
      - file-backed snapshot load/restore with strict directory validation
    """
    def __init__(self, knowledge_graph: Optional[Dict[str, Any]] = None, snapshot_dir: str = "metadata/snapshots"):
        self.knowledge_graph = knowledge_graph or {}
        self.events: List[Dict[str, Any]] = []
        self.snapshot_dir = snapshot_dir
        self.containment_engaged = False
        self.pending_signatures: Dict[str, set] = {}
        self.integrity_hash_history: List[str] = []
        self.persist_audit_hook = lambda event: self.events.append(event)
        self.crypto_manager = crypto_manager
        self.local_audit_log = self.events
        
        self._validate_snapshot_dir_parent()
        
        if self.knowledge_graph:
            self._sign_initial_graph()

    def _validate_snapshot_dir_parent(self) -> None:
        """Validate that the parent of snapshot_dir exists and is a directory."""
        parent = Path(self.snapshot_dir).parent
        if not parent.exists():
            error_event = {
                "type": "system_initialization_error",
                "error": f"Parent directory {parent} does not exist",
                "directory": str(self.snapshot_dir),
                "timestamp": time.time()
            }
            self.events.append(error_event)
            raise OSError(f"Cannot initialize: Parent directory {parent} does not exist")
        if not parent.is_dir():
            error_event = {
                "type": "system_initialization_error",
                "error": f"Parent path {parent} is not a directory",
                "directory": str(self.snapshot_dir),
                "timestamp": time.time()
            }
            self.events.append(error_event)
            raise OSError(f"Cannot initialize: Parent path {parent} is not a directory")

    def _sign_initial_graph(self):
        """Sign initial knowledge graph state (per node) and log it."""
        for node, data in self.knowledge_graph.items():
            data_str = json.dumps(data.get("data"), sort_keys=True).encode()
            data["signature"] = self.crypto_manager.sign(data_str)
            audit_logger.append(f"governance_init_{node}", {
                "node": node,
                "data": data.get("data"),
                "signature": data.get("signature"),
                "timestamp": data.get("timestamp") or datetime.now(timezone.utc).isoformat(),
            })

    def compute_integrity_hash(self) -> str:
        """Compute hash of the current knowledge graph state."""
        s = json.dumps(self.knowledge_graph, sort_keys=True, default=str)
        return hashlib.sha3_256(s.encode()).hexdigest()

    async def periodic_integrity_check(self, interval_secs: float = 0.0) -> List[Dict[str, Any]]:
        """
        Perform one integrity check pass, populate self.events, and log results.
        Tests use interval_secs=0 (single-shot).
        """
        self.events = []
        current_hash = self.compute_integrity_hash()
        last_hash = self.integrity_hash_history[-1] if self.integrity_hash_history else None

        for node, data in self.knowledge_graph.items():
            data_str = json.dumps(data.get("data"), sort_keys=True).encode()
            is_valid = self.crypto_manager.verify(data_str, data.get("signature"))
            event = {
                "type": "governance_check",
                "node": node,
                "timestamp": time.time(),
                "valid": is_valid,
                "data": data.get("data"),
                "signature": data.get("signature"),
                "hash": current_hash,
                "session_id": f"check_{int(time.time() * 1_000_000)}"
            }
            self.persist_audit_hook(event)
            audit_logger.append(f"governance_check_{node}", event)
            if not is_valid:
                self.containment_engaged = True
                anomaly = {
                    "type": "governance_anomaly",
                    "node": node,
                    "hash": current_hash,
                    "error": "Signature verification failed",
                    "severity": "CRITICAL"
                }
                self.persist_audit_hook(anomaly)
                audit_logger.append(f"governance_anomaly_{node}", anomaly)

        if not self.knowledge_graph:
            audit_logger.append("integrity_check", {"hash": current_hash})
        elif last_hash is None:
            self.integrity_hash_history.append(current_hash)
            audit_logger.append("integrity_check:init", {"hash": current_hash})
        elif current_hash != last_hash:
            self.containment_engaged = True
            self.integrity_hash_history.append(current_hash)
            audit_logger.append("containment_engaged", {"hash": current_hash})
        else:
            audit_logger.append("integrity_check:ok", {"hash": current_hash})

        return self.events

    async def request_multi_signature(self, action_id: str, signer: str) -> bool:
        """Dummy multi-sig example using verify; requires two distinct valid signers."""
        is_valid = self.crypto_manager.verify(action_id.encode(), signer)
        if not is_valid:
            rej = {"type": "signature_rejected", "action_id": action_id, "signer": signer}
            self.persist_audit_hook(rej)
            audit_logger.append("signature_rejected", rej)
            return False
        s = self.pending_signatures.setdefault(action_id, set())
        s.add(signer)
        rec = {"type": "signature_recorded", "action_id": action_id, "signer": signer}
        self.persist_audit_hook(rec)
        audit_logger.append("signature_recorded", rec)
        if len(s) >= 2:
            done = {"type": "signature_complete", "action_id": action_id}
            self.persist_audit_hook(done)
            audit_logger.append("signature_complete", done)
            return True
        return False

    async def snapshot_loader(self) -> Dict[str, Any]:
        """Load the latest snapshot from snapshot_dir."""
        self._validate_snapshot_dir_parent()
        snapshot_files = sorted(Path(self.snapshot_dir).glob("snapshot_*.json"))
        if not snapshot_files:
            err = {"type": "snapshot_load_failed", "error": "No snapshots found"}
            self.persist_audit_hook(err)
            audit_logger.append("snapshot_load_failed", err)
            raise FileNotFoundError("No snapshots found")
        latest = snapshot_files[-1]
        with open(latest, "r", encoding="utf-8") as f:
            snapshot = json.load(f)
        info = {"type": "snapshot_loaded", "file": str(latest)}
        self.persist_audit_hook(info)
        audit_logger.append("snapshot_loaded", info)
        return snapshot

    async def snapshot_restorer(self, snapshot: Dict[str, Any]) -> bool:
        """Persist a snapshot file and set it as current knowledge graph."""
        self._validate_snapshot_dir_parent()
        snapshot_file = Path(self.snapshot_dir) / f"snapshot_{int(time.time())}.json"
        try:
            with NamedTemporaryFile("w", encoding="utf-8", dir=self.snapshot_dir, delete=False) as tmp_file:
                json.dump(snapshot, tmp_file, sort_keys=True)
            tmp_path = tmp_file.name
            Path(tmp_path).rename(snapshot_file)
            self.knowledge_graph = snapshot
            self._sign_initial_graph()
            info = {
                "type": "snapshot_restored",
                "file": str(snapshot_file),
                "node_count": len(snapshot),
                "size_bytes": snapshot_file.stat().st_size,
                "timestamp": time.time()
            }
            self.persist_audit_hook(info)
            audit_logger.append("snapshot_restored", info)
            return True
        except OSError as e:
            err = {
                "type": "snapshot_restore_failed",
                "error": str(e),
                "file": str(snapshot_file),
                "timestamp": time.time()
            }
            self.persist_audit_hook(err)
            audit_logger.append("snapshot_restore_failed", err)
            raise

    async def shutdown(self):
        """Clean up resources."""
        self.pending_signatures.clear()
        self.integrity_hash_history.clear()
        event = {"type": "governance_shutdown", "timestamp": time.time()}
        self.persist_audit_hook(event)
        audit_logger.append("governance_shutdown", event)

