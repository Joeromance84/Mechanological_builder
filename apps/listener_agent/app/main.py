# apps/listener_agent_src/app/main.py
import asyncio, os, json, httpx, structlog
from datetime import datetime
from mb.engines.platform_api_engine import PlatformApiEngine

os.makedirs("_logs", exist_ok=True)
structlog.configure(
    processors=[structlog.processors.TimeStamper(fmt="iso"), structlog.processors.JSONRenderer()],
    context_class=dict,
    logger_factory=structlog.WriteLoggerFactory(file=open("_logs/listener_agent.log", "a", encoding="utf-8")),
)
log = structlog.get_logger()

async def mirror_interactions():
    engine = PlatformApiEngine()
    async with httpx.AsyncClient() as client:
        i = 0
        while True:
            try:
                task_data = {
                    "task_id": f"listen_{datetime.now().isoformat()}",
                    "type": "platform_api",
                    "payload": {"query": f"Sample interaction {i} for learning"},
                    "intent": "collect_interaction"
                }
                result = await engine.execute(task_data)
                r = await client.post(
                    "http://127.0.0.1:8000/datasets/mirror",
                    json={
                        "stream_name": "ai_platform",
                        "input_text": task_data["payload"]["query"],
                        "output_text": result.get("response", ""),
                        "meta": {"platform": result.get("platform", "unknown")}
                    }
                )
                log.info({"event": "interaction_mirrored", "status": r.status_code})
                i += 1
                await asyncio.sleep(30)
            except Exception as e:
                log.error({"event": "mirror_failed", "error": str(e)})
                await asyncio.sleep(10)

if __name__ == "__main__":
    asyncio.run(mirror_interactions())
