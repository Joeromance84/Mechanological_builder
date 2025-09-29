from mb.engines.dataset_engine.adapters import reverse_engineering_adapter, simulation_adapter
# src/mb/orchestrator/api.py
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Any, Dict, Optional
from .orchestrator import PerceptionOrchestrator

router = APIRouter(prefix="/orchestrator", tags=["orchestrator"])
orchestrator = PerceptionOrchestrator()

class ModeSwitchRequest(BaseModel):
    mode_name: str

class OrchestrateRequest(BaseModel):
    input_data: Any
    context: Optional[Dict[str, Any]] = None
    mode_name: Optional[str] = None

@router.on_event("startup")
async def startup():
    await orchestrator.load_all_channels()
    # Default to creative_mode if present
    try:
        orchestrator.set_mode("creative_mode")
    except Exception:
        pass

@router.post("/mode")
async def switch_mode(body: ModeSwitchRequest):
    try:
        orchestrator.set_mode(body.mode_name)
        return {"status": "ok", "mode": body.mode_name}
    except Exception as e:
        raise HTTPException(400, f"Mode switch failed: {e}")

@router.post("/orchestrate")
async def orchestrate(body: OrchestrateRequest):
    try:
        if body.mode_name:
            orchestrator.set_mode(body.mode_name)
        res = await orchestrator.orchestrate(body.input_data, body.context)
        return {"status": "ok", "result": res}
    except Exception as e:
        raise HTTPException(400, f"Orchestration failed: {e}")

@router.get("/status")
async def status():
    return {
        "current_mode": orchestrator.current_mode,
        "modes": list(orchestrator.manifest.get("modes", {}).keys()),
        "channels": list(orchestrator.manifest.get("channels", {}).keys()),
        "recent": orchestrator.mode_history[-10:],
    }

