import os
import asyncio
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Dict, Any, Optional, List
from dotenv import load_dotenv

# Load environment variables from .env if present
load_dotenv()

# Local imports
from mb.runtime.app_manager import AppManager
from mb.engines.code_engine.code_organizer import organize_and_run

# FastAPI app
app = FastAPI(title="Mechanological Builder", version="0.1.0")

# Add CORS middleware to allow the frontend to communicate with the backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5500", "http://localhost:5500", "http://127.0.0.1", "http://localhost", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Managers
app_manager = AppManager()

# Models
class OrganizeSpec(BaseModel):
    project_name: str
    goal: str
    files: List[Dict[str, Any]] = []
    entry: Optional[str] = None
    complete: bool = True

@app.on_event("startup")
async def startup_event():
    # Start the app supervisor loop so crashed apps auto-restart with backoff
    await app_manager.start_supervisor()

@app.get("/")
async def root():
    return {"service": "Mechanological Builder", "status": "ok"}

@app.get("/health")
async def health():
    return {"status": "healthy"}

@app.get("/panel", response_class=HTMLResponse)
def panel():
    return """
    <html><body>
    <h2>Mechanological Builder Control Panel</h2>
    <ul>
    <li><a href="/docs">API Docs</a></li>
    <li>Apps: /apk/install (file), /apk/start/{name}, /apk/stop/{name}, /apk/status</li>
    <li>Code: POST /code/organize-run</li>
    </ul>
    </body></html>
    """

# APK-like app endpoints
@app.post("/apk/install")
async def apk_install(file: UploadFile = File(...)):
    os.makedirs("uploads", exist_ok=True)
    pkg_path = os.path.join("uploads", file.filename)
    with open(pkg_path, "wb") as f:
        f.write(await file.read())
    try:
        return app_manager.install(pkg_path)
    except Exception as e:
        raise HTTPException(400, f"Install failed: {e}")

@app.post("/apk/start/{name}")
async def apk_start(name: str):
    try:
        return app_manager.start(name)
    except Exception as e:
        raise HTTPException(400, f"Start failed: {e}")

@app.post("/apk/stop/{name}")
async def apk_stop(name: str):
    try:
        return app_manager.stop(name)
    except Exception as e:
        raise HTTPException(400, f"Stop failed: {e}")

@app.get("/apk/status")
async def apk_status():
    return app_manager.status()

@app.get("/apk/status/{name}")
async def apk_status_one(name: str):
    return app_manager.status(name)

@app.delete("/apk/uninstall/{name}")
async def apk_uninstall(name: str):
    try:
        return app_manager.uninstall(name)
    except Exception as e:
        raise HTTPException(400, f"Uninstall failed: {e}")

# Code organize/complete/run
@app.post("/code/organize-run")
async def code_organize_run(spec: OrganizeSpec):
    try:
        res = await organize_and_run(spec.dict())
        return res
    except Exception as e:
        raise HTTPException(400, f"organize-run failed: {e}")
