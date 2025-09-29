from typing import Any, Dict
from core.utils import get_logger

log = get_logger(__name__)

class DelegationRouter:
    def __init__(self, bus: Any, cfg: Dict[str, Any]):
        self.bus = bus
        self.cfg = cfg
        self.engines: Dict[str, Any] = {}
        self.enabled: Dict[str, bool] = {}  # Engine activation status
    
    async def start(self):
        # Register and enable engines at startup; more can be added dynamically
        from speech_engine.speech_delegate import SpeechDelegate
        from code_engine.code_generator import CodeGenerator
        self.engines["speech"] = SpeechDelegate(self.bus, self.cfg)
        self.engines["codegen"] = CodeGenerator(self.bus, self.cfg)
        self.enabled["speech"] = True
        self.enabled["codegen"] = True
    
    async def stop(self):
        pass

    def set_engine(self, name: str, enabled: bool):
        """Enable or disable an engine by name."""
        self.enabled[name] = enabled
        log.info(f"Engine {name} set to {'enabled' if enabled else 'disabled'}")

    async def route(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        Route a task to the appropriate engine if enabled.
        Example task: {"engine":"codegen","action":"scaffold","payload":{"module":"hello_mod"}}
        """
        name = task.get("engine")
        if not self.enabled.get(name, True):
            log.warning(f"Engine {name} disabled for task: {task}")
            return {"ok": False, "error": f"engine {name} disabled"}
        eng = self.engines.get(name)
        if not eng:
            log.error(f"Unknown engine {name} for task: {task}")
            return {"ok": False, "error": f"unknown engine {name}"}
        return await eng.handle(task)
