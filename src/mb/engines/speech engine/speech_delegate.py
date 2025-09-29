from typing import Any, Dict
from core.utils import get_logger

log = get_logger(__name__)

class SpeechDelegate:
    def __init__(self, bus, cfg):
        self.bus = bus
        self.cfg = cfg

    async def handle(self, task: Dict[str, Any]) -> Dict[str, Any]:
        action = task.get("action")
        if action == "speak":
            text = (task.get("payload") or {}).get("text", "")
            # TODO: call external TTS; for now echo
            return {"ok": True, "audio_url": None, "note": f"delegated speech: {text}"}
        return {"ok": False, "error": "unknown action"}
