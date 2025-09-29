from dotenv import load_dotenv
import os
load_dotenv()
# src/mb/main.py
from mb.engines.dataset_engine.adapters import reverse_engineering_adapter, simulation_adapter
import json
import os
import asyncio
from contextlib import asynccontextmanager
from typing import Dict, Any, Optional, List

import structlog
from fastapi import FastAPI, UploadFile, File, WebSocket, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from mb.runtime.app_manager import AppManager
from mb.engines.platform_api_engine import PlatformApiEngine
from mb.packager import build_bundle
from mb.engines.dataset_engine import (
    mirror_stream,
    redis_client as dataset_redis_client,
    reverse_engineer_datasets,
    export_to_training_format,
    simulate,
)

# 1) Directories and logging
os.makedirs("static", exist_ok=True)
os.makedirs("metadata/logs", exist_ok=True)
os.makedirs("metadata/datasets", exist_ok=True)
os.makedirs("metadata/simulation", exist_ok=True)

structlog.configure(
    processors=[structlog.processors.TimeStamper(fmt="iso"), structlog.processors.JSONRenderer()],
    context_class=dict,
    logger_factory=structlog.WriteLoggerFactory(file=open("metadata/logs/main.log", "a", encoding="utf-8")),
)
log = structlog.get_logger()

# 2) Load manifest
with open("manifest.json", "r", encoding="utf-8") as f:
    MANIFEST = json.load(f)

# 3) App Manager BEFORE lifespan
app_manager = AppManager()

# 4) Lifespan: start supervisor, close redis on shutdown
@asynccontextmanager
async def lifespan(app: FastAPI):
    await app_manager.start_supervisor()
    log.info({"event": "server_started", "version": MANIFEST.get("version", "unknown")})
    try:
        yield
    finally:
        try:
            statuses = app_manager.status()
            for name, st in statuses.items():
                if isinstance(st, dict) and st.get("status", {}).get("running"):
                    app_manager.stop(name)
        except Exception as e:
            log.error({"event": "shutdown_status_error", "error": str(e)})
        try:
            await dataset_redis_client.close()
        except Exception as e:
            log.error({"event": "redis_close_error", "error": str(e)})
        log.info({"event": "server_shutdown"})

# 5) FastAPI app
app = FastAPI(title=MANIFEST["name"], version=MANIFEST["version"], lifespan=lifespan)

# 6) CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1",
        "http://localhost",
        "http://127.0.0.1:5500",
        "http://localhost:5500",
        "*",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 7) Static
app.mount("/static", StaticFiles(directory="static", html=True), name="static")

# 8) Models
class TaskRequest(BaseModel):
    task_type: str
    payload: Dict[str, Any]
    intent: Optional[str] = None

class PackageRequest(BaseModel):
    src_dir: str
    out_dir: str = "apps"
    bundle_name: Optional[str] = None
    install: bool = True

class MirrorRequest(BaseModel):
    stream_name: str
    input_text: str
    output_text: str
    meta: Optional[Dict[str, Any]] = None

class ReverseEngineerRequest(BaseModel):
    dataset_dir: str = "metadata/datasets"
    output_path: str = "metadata/datasets/training_data.json"

class SimulateRequest(BaseModel):
    samples_path: str = "metadata/datasets/training_data.json"
    max_samples: int = 10

# 9) WebSocket for live dataset interactions (optional UI)
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            # broadcast cached interactions (keys created in /tasks or mirror)
            keys = await dataset_redis_client.keys("interaction:*")
            for key in keys:
                data = await dataset_redis_client.get(key)
                if data:
                    await websocket.send_text(data)
            await asyncio.sleep(5)
    except Exception as e:
        log.error({"event": "websocket_error", "error": str(e)})
    finally:
        await websocket.close()

# 10) Health
@app.get("/health")
async def health_check():
    return {"status": "healthy", "version": MANIFEST.get("version")}

# 11) App management endpoints
@app.post("/apk/install")
async def install_app(file: UploadFile = File(...)):
    try:
        pkg_path = f"temp_{file.filename}"
        with open(pkg_path, "wb") as f:
            f.write(await file.read())
        result = app_manager.install(pkg_path)
        os.remove(pkg_path)
        log.info({"event": "app_installed", "app": result.get("installed")})
        return result
    except Exception as e:
        log.error({"event": "install_failed", "error": str(e)})
        raise HTTPException(400, f"Install failed: {e}")

@app.delete("/apk/uninstall/{name}")
async def uninstall_app(name: str):
    try:
        result = app_manager.uninstall(name)
        log.info({"event": "app_uninstalled", "app": name})
        return result
    except Exception as e:
        log.error({"event": "uninstall_failed", "app": name, "error": str(e)})
        raise HTTPException(400, f"Uninstall failed: {e}")

@app.post("/apk/start/{name}")
async def start_app(name: str):
    try:
        result = app_manager.start(name)
        log.info({"event": "app_started", "app": name})
        return result
    except Exception as e:
        log.error({"event": "start_failed", "app": name, "error": str(e)})
        raise HTTPException(400, f"Start failed: {e}")

@app.post("/apk/stop/{name}")
async def stop_app(name: str):
    try:
        result = app_manager.stop(name)
        log.info({"event": "app_stopped", "app": name})
        return result
    except Exception as e:
        log.error({"event": "stop_failed", "app": name, "error": str(e)})
        raise HTTPException(400, f"Stop failed: {e}")

@app.get("/apk/status/{name}")
async def status_app(name: str):
    try:
        result = app_manager.status(name)
        log.info({"event": "status_checked", "app": name})
        return result
    except Exception as e:
        log.error({"event": "status_failed", "app": name, "error": str(e)})
        raise HTTPException(400, f"Status failed: {e}")

@app.get("/apk/list")
async def list_apps():
    try:
        result = app_manager.list()
        log.info({"event": "apps_listed"})
        return result
    except Exception as e:
        log.error({"event": "list_failed", "error": str(e)})
        raise HTTPException(400, f"List failed: {e}")

# 12) Tasks (example task path to show interaction capture)
@app.post("/tasks")
async def submit_task(task: TaskRequest):
    task_id = f"task_{await dataset_redis_client.incr('task_counter')}"
    task_data = {
        "task_id": task_id,
        "type": task.task_type,
        "payload": task.payload,
        "intent": task.intent
    }
    try:
        if task.task_type == "platform_api":
            engine = PlatformApiEngine()
            result = await engine.execute(task_data)
            await dataset_redis_client.set(
                f"interaction:{task_id}",
                json.dumps({"task_id": task_id, "status": "completed", "result": result})
            )
            log.info({"event": "task_executed", "task_id": task_id, "engine": "platform_api"})
            return {"task_id": task_id, "status": "completed", "result": result}
        else:
            log.error({"event": "unsupported_task_type", "task_id": task_id, "task_type": task.task_type})
            raise HTTPException(400, f"Unsupported task type: {task.task_type}")
    except Exception as e:
        log.error({"event": "task_failed", "task_id": task_id, "error": str(e)})
        raise HTTPException(500, f"Task failed: {e}")

# 13) Packager
@app.post("/apk/package")
async def apk_package(req: PackageRequest):
    try:
        bundle_path = build_bundle(req.src_dir, req.out_dir, req.bundle_name)
        result = {"bundle_path": bundle_path}
        if req.install:
            result["install"] = app_manager.install(bundle_path)
        log.info({"event": "package_created", "bundle_path": bundle_path, "install": req.install})
        return result
    except Exception as e:
        log.error({"event": "package_failed", "error": str(e)})
        raise HTTPException(400, f"Packaging failed: {e}")

# 14) Dataset Engine
@app.post("/datasets/mirror")
async def datasets_mirror(req: MirrorRequest):
    try:
        key = await mirror_stream(req.stream_name, req.input_text, req.output_text, req.meta)
        return {"status": "mirrored", "key": key}
    except Exception as e:
        raise HTTPException(400, f"Mirror failed: {e}")

@app.post("/datasets/reverse")
async def datasets_reverse(req: ReverseEngineerRequest):
    try:
        samples = reverse_engineer_datasets(req.dataset_dir)
        out_path = export_to_training_format(samples, req.output_path)
        return {"status": "reverse_engineered", "samples_count": len(samples), "output_path": out_path}
    except Exception as e:
        raise HTTPException(400, f"Reverse engineering failed: {e}")

@app.post("/datasets/simulate")
async def datasets_simulate(req: SimulateRequest, background: BackgroundTasks):
    try:
        background.add_task(simulate, req.samples_path, req.max_samples)
        return {"status": "simulation_started", "samples_path": req.samples_path, "max_samples": req.max_samples}
    except Exception as e:
        raise HTTPException(400, f"Simulation failed: {e}")

@app.get("/datasets/stats")
async def datasets_stats():
    try:
        dataset_dir = "metadata/datasets"
        os.makedirs(dataset_dir, exist_ok=True)
        files = []
        total_samples = 0
        for file_name in os.listdir(dataset_dir):
            if not file_name.endswith(".jsonl"):
                continue
            file_path = os.path.join(dataset_dir, file_name)
            with open(file_path, "r", encoding="utf-8") as f:
                count = sum(1 for _ in f)
            total_samples += count
            files.append({"file": file_name, "samples": count})
        return {"total_files": len(files), "total_samples": total_samples, "files": files}
    except Exception as e:
        raise HTTPException(400, f"Stats retrieval failed: {e}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

from mb.orchestrator.api import router as orchestrator_router

app.include_router(orchestrator_router)


