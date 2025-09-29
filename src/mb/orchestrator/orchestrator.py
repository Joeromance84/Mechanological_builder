from mb.engines.dataset_engine.adapters import reverse_engineering_adapter, simulation_adapter
# src/mb/orchestrator/orchestrator.py
import os, json, asyncio, importlib
from pathlib import Path
from typing import Dict, Any, Optional
import structlog
from datetime import datetime

os.makedirs("metadata/logs", exist_ok=True)
os.makedirs("metadata/modes/evolved", exist_ok=True)

structlog.configure(
    processors=[structlog.processors.TimeStamper(fmt="iso"), structlog.processors.JSONRenderer()],
    context_class=dict,
    logger_factory=structlog.WriteLoggerFactory(file=open("metadata/logs/orchestrator.log", "a", encoding="utf-8")),
)
log = structlog.get_logger()

class PerceptionOrchestrator:
    def __init__(self, manifest_path: str = "config/orchestrator_manifest.json"):
        self.manifest_path = manifest_path
        self.manifest = self._load_manifest()
        self.channels: Dict[str, Dict[str, Any]] = {}
        self.current_mode: Optional[str] = None
        self.active_channels: Dict[str, Dict[str, Any]] = {}
        self.mode_history = []

    def _load_manifest(self) -> Dict[str, Any]:
        with open(self.manifest_path, "r", encoding="utf-8") as f:
            return json.load(f)

    async def load_channel(self, name: str, cfg: Dict[str, Any]):
        try:
            module_path, attr = cfg["entry"].rsplit(".", 1)
            module = importlib.import_module(module_path)
            func = getattr(module, attr)
            self.channels[name] = {
                "func": func,
                "aspects": cfg.get("aspects", []),
                "permissions": cfg.get("permissions", []),
            }
            log.info("channel_loaded", channel=name, entry=cfg["entry"])
        except Exception as e:
            log.error("channel_load_failed", channel=name, error=str(e))
            raise

    async def load_all_channels(self):
        await asyncio.gather(*[self.load_channel(n, c) for n, c in self.manifest["channels"].items()])

    def set_mode(self, mode_name: str):
        modes = self.manifest.get("modes", {})
        if mode_name not in modes:
            log.error("mode_not_found", mode=mode_name)
            raise ValueError(f"Mode {mode_name} not found")
        self.current_mode = mode_name
        weights = modes[mode_name]["weights"]
        self.active_channels = {}
        for ch_aspect, w in weights.items():
            ch, aspect = ch_aspect.split(".", 1)
            ch_cfg = self.channels.get(ch)
            if not ch_cfg:
                continue
            if aspect not in ch_cfg["aspects"] and not aspect.startswith("orchestrator."):
                continue
            self.active_channels[ch_aspect] = {"func": ch_cfg["func"], "weight": float(w), "channel": ch, "aspect": aspect}
        log.info("mode_activated", mode=mode_name, active=list(self.active_channels.keys()))

    async def _exec_channel(self, func, input_data: Any, context: Dict[str, Any]) -> Any:
        try:
            if asyncio.iscoroutinefunction(func):
                return await func(input_data, context)
            return func(input_data, context)
        except Exception as e:
            log.error("channel_execution_error", error=str(e))
            raise

    async def orchestrate(self, input_data: Any, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if not self.current_mode or not self.active_channels:
            return {"error": "No active mode/channels"}
        context = context or {}
        tasks = {}
        for key, cfg in self.active_channels.items():
            tasks[key] = asyncio.create_task(self._exec_channel(cfg["func"], input_data, context))
        results: Dict[str, Any] = {}
        done = await asyncio.gather(*tasks.values(), return_exceptions=True)
        for (key, _), res in zip(tasks.items(), done):
            if isinstance(res, Exception):
                results[key] = {"error": str(res), "weight": self.active_channels[key]["weight"]}
            else:
                results[key] = {"output": res, "weight": self.active_channels[key]["weight"]}
        blended = self._blend(results)
        self.mode_history.append({"mode": self.current_mode, "ts": datetime.utcnow().isoformat()})
        if self.manifest.get("rules", {}).get("evolution", {}).get("enabled"):
            await self.evolve_mode(self.current_mode)
        return {"mode": self.current_mode, "blended": blended, "by_channel": results}

    def _blend(self, results: Dict[str, Any]) -> Dict[str, Any]:
        total = sum(v["weight"] for v in results.values() if "error" not in v)
        out = {}
        if total <= 0:
            return out
        for key, v in results.items():
            if "error" in v:
                continue
            w = v["weight"] / total
            out[key] = {"contribution": round(w * 100, 2), "value": v["output"]}
        return out

    async def evolve_mode(self, mode_name: str):
        # simple mutation stub
        import random
        rules = self.manifest.get("rules", {}).get("evolution", {})
        rate = float(rules.get("mutation_rate", 0.05))
        modes = self.manifest["modes"]
        base = modes[mode_name]
        new_weights = dict(base["weights"])
        for k in new_weights.keys():
            if random.random() < rate:
                new_weights[k] = max(0.0, min(1.0, new_weights[k] + random.uniform(-0.1, 0.1)))
        s = sum(new_weights.values())
        if s > 0:
            for k in new_weights.keys():
                new_weights[k] = new_weights[k] / s
        new_name = f"{mode_name}_evolved_{datetime.utcnow().isoformat().replace(':','-')}"
        modes[new_name] = {"description": f"Evolved from {mode_name}", "weights": new_weights}
        Path(self.manifest["rules"]["evolution"]["archive_path"]).mkdir(parents=True, exist_ok=True)
        with open(os.path.join(self.manifest["rules"]["evolution"]["archive_path"], f"{new_name}.json"), "w", encoding="utf-8") as f:
            json.dump(modes[new_name], f, indent=2, ensure_ascii=False)
        log.info("mode_evolved", base=mode_name, new=new_name)

