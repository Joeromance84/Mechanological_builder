import asyncio
from core.delegation_router import DelegationRouter
from core.autonomy_tracker import AutonomyTracker
from core.message_bus import MessageBus
from core.utils import get_logger, load_env
from ui_engine.ui_router import UIRouter

log = get_logger(__name__)

async def main():
    cfg = load_env()
    bus = MessageBus(cfg)
    router = DelegationRouter(bus, cfg)
    tracker = AutonomyTracker(bus, cfg)
    ui = UIRouter(bus, router, cfg)

    await bus.start()
    await ui.start()           # starts FastAPI + WS for dashboard/controls
    await router.start()       # register engines/endpoints
    await tracker.start()      # metrics loop

    log.info("Mechanological Builder started")
    try:
        while True:
            await asyncio.sleep(1)
    finally:
        await tracker.stop()
        await router.stop()
        await ui.stop()
        await bus.stop()

if __name__ == "__main__":
    asyncio.run(main())
