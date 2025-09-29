from typing import List, Dict, Any

class _FallbackAudit:
    def __init__(self):
        self._log: List[Dict[str, Any]] = []
    def append(self, name: str, payload: Dict[str, Any]):
        self._log.append((name, payload))
    def get_logs(self):
        return [payload for _, payload in self._log]

audit_logger = _FallbackAudit()
