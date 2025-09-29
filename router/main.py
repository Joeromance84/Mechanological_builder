from fastapi import FastAPI, Request
import redis.asyncio as redis
import os
import httpx

app = FastAPI()
r = redis.Redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379"), decode_responses=True)

@app.post("/version/register")
async def register(request: Request):
    data = await request.json()
    key = f"{data['engine']}:{data['version']}"
    await r.hset("registry", key, data['endpoint'])
    return {"status": "registered"}

@app.get("/version/list")
async def list_versions():
    return await r.hgetall("registry")

@app.post("/{engine}/{version}/execute")
async def route(engine: str, version: str, request: Request):
    key = f"{engine}:{version}"
    endpoint = await r.hget("registry", key)
    if not endpoint:
        return {"error": "No engine found"}
    async with httpx.AsyncClient() as client:
        resp = await client.post(endpoint.decode() + "/execute", json=await request.json())
    await r.publish("telemetry", f"{{'engine': '{engine}', 'version': '{version}', 'status': 'success'}}")
    return resp.json()
