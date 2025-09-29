import asyncio
from typing import Any, Dict
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

class UIRouter:
    def __init__(self, bus, router, cfg: Dict[str, Any]):
        self.bus = bus
        self.router = router
        self.cfg = cfg
        self.app = FastAPI(title="Mechanological Builder UI", docs_url="/docs")
        self.app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
        self.app.get("/status")(self.status)
        self.app.post("/route")(self.route)
        self.app.websocket("/ws")(self.ws)
        self._server = None

    async def start(self):
        config = uvicorn.Config(self.app, host="0.0.0.0", port=5050, log_level="info")
        self._server = uvicorn.Server(config)
        asyncio.create_task(self._server.serve())

    async def stop(self):
        if self._server:
            self._server.should_exit = True

    async def status(self):
        return {"ok": True}

    async def route(self, payload: Dict[str, Any]):
        return await self.router.route(payload)

    async def ws(self, websocket: WebSocket):
        await websocket.accept()
        try:
            while True:
                msg = await websocket.receive_json()
                resp = await self.router.route(msg)
                await websocket.send_json(resp)
        except WebSocketDisconnect:
            pass
