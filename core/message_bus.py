import asyncio
from typing import Callable, Dict, Any, DefaultDict
from collections import defaultdict
from core.utils import get_logger

log = get_logger(__name__)

class MessageBus:
    def __init__(self, cfg: Dict[str, Any]):
        self.cfg = cfg
        self.subs: DefaultDict[str, list[Callable[[dict], None]]] = defaultdict(list)
        self.q: asyncio.Queue[tuple[str, dict]] = asyncio.Queue()
        self._task: asyncio.Task | None = None

    async def start(self):
        self._task = asyncio.create_task(self._loop())

    async def stop(self):
        if self._task:
            self._task.cancel()
            try: await self._task
            except: pass

    def publish(self, topic: str, msg: dict):
        self.q.put_nowait((topic, msg))

    def subscribe(self, topic: str, cb: Callable[[dict], None]):
        self.subs[topic].append(cb)

    async def _loop(self):
        while True:
            topic, msg = await self.q.get()
            for cb in list(self.subs.get(topic, [])):
                try:
                    cb(msg)
                except Exception as e:
                    log.warning(f"Subscriber error topic={topic}: {e}")
