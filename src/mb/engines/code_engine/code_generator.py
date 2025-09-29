from typing import Any, Dict
from core.utils import get_logger, write_json

log = get_logger(__name__)

class CodeGenerator:
    def __init__(self, bus, cfg):
        self.bus = bus
        self.cfg = cfg

    async def handle(self, task: Dict[str, Any]) -> Dict[str, Any]:
        if task.get("action") == "scaffold":
            mod = (task.get("payload") or {}).get("module", "hello_mod")
            path = f"factory/prototypes/{mod}.py"
            write_json("metadata/logs/codegen.jsonl", {"module": mod, "status": "scaffolded"})
            with open(path, "w", encoding="utf-8") as f:
                f.write("def run():\n    return 'ok'\n")
            return {"ok": True, "path": path}
        return {"ok": False, "error": "unknown action"}
