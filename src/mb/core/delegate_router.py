# in src/mb/core/delegation_router.py
class DelegationRouter:
    def __init__(self, bus, cfg):
        self.bus = bus
        self.cfg = cfg
        self.engines = {}
        self.enabled = {"speech": True, "codegen": True}

    async def start(self):
        from speech_engine.speech_delegate import SpeechDelegate
        from code_engine.code_generator import CodeGenerator
        self.engines["speech"] = SpeechDelegate(self.bus, self.cfg)
        self.engines["codegen"] = CodeGenerator(self.bus, self.cfg)

    def set_engine(self, name: str, enabled: bool):
        self.enabled[name] = enabled

    async def route(self, task: dict) -> dict:
        name = task.get("engine")
        if not self.enabled.get(name, True):
            return {"ok": False, "error": f"engine {name} disabled"}
        eng = self.engines.get(name)
        if not eng: return {"ok": False, "error": "unknown engine"}
        return await eng.handle(task)
