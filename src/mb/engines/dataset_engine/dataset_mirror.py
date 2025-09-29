# src/mb/engines/dataset_engine/dataset_mirror.py
import datetime, json, os
from typing import Optional, Dict, Any
import structlog
import redis.asyncio as redis

os.makedirs("metadata/datasets", exist_ok=True)
os.makedirs("metadata/logs", exist_ok=True)

structlog.configure(
    processors=[structlog.processors.TimeStamper(fmt="iso"), structlog.processors.JSONRenderer()],
    context_class=dict,
    logger_factory=structlog.WriteLoggerFactory(file=open("metadata/logs/dataset_mirror.log", "a", encoding="utf-8")),
)
log = structlog.get_logger()
redis_client = redis.Redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379"), decode_responses=True)

async def mirror_stream(stream_name: str, input_text: str, output_text: str, meta: Optional[Dict[str, Any]] = None) -> str:
    ts = datetime.datetime.utcnow().isoformat()
    rec = {"timestamp": ts, "stream": stream_name, "input": input_text, "output": output_text, "meta": meta or {}}
    key = f"dataset:{stream_name}:{ts}"
    await redis_client.set(key, json.dumps(rec))
    with open(f"metadata/datasets/{stream_name}.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")
    log.info("mirrored", stream=stream_name, key=key)
    return key
