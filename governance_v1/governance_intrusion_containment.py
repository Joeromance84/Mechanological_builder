from fastapi import FastAPI, Request
import redis.asyncio as redis
import os

app = FastAPI()
gic = GovernanceIntrusionContainment()  # From your codebase

@app.on_event("startup")
async def startup():
    r = redis.Redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379"), decode_responses=True)
    await r.hset("registry", "governance:1.0", "http://governance_v1:8000")

@app.post("/execute")
async def execute(request: Request):
    data = await request.json()
    # Example: persist_audit_hook
    return await gic.persist_audit_hook(data)
