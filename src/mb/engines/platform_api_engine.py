import os
from typing import Any, Dict
import structlog

os.makedirs("metadata/logs", exist_ok=True)
structlog.configure(
    processors=[structlog.processors.TimeStamper(fmt="iso"), structlog.processors.JSONRenderer()],
    context_class=dict,
    logger_factory=structlog.WriteLoggerFactory(file=open("metadata/logs/platform_api_engine.log", "a", encoding="utf-8")),
)
log = structlog.get_logger()

class PlatformApiEngine:
    """
    Backwards-compatible engine used by endpoints that expect a class with an async execute().
    """
    async def execute(self, task_data: Dict[str, Any]) -> Dict[str, Any]:
        query = ""
        try:
            query = task_data.get("payload", {}).get("query", "")
        except Exception:
            query = str(task_data)
        log.info("platform_api_engine_execute", query=query, task_id=task_data.get("task_id"))
        # Stub response; wire in real model calls as needed.
        return {"response": f"Mock response for query: {query}", "platform": "mock"}

async def platform_delegate(input_data: Any, context: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """
    Orchestrator channel entry point (function callable).
    """
    query = ""
    if isinstance(input_data, dict):
        query = input_data.get("payload", {}).get("query", "") or str(input_data)
    else:
        query = str(input_data)
    log.info("platform_delegate_called", query=query)
    return {"response": f"Mock platform response for: {query}", "platform": "mock"}
