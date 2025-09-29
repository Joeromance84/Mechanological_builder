import pytest
import pytest_asyncio
from mb.engines.governance_intrusion_containment import GovernanceIntrusionContainment
from datetime import datetime, timezone

@pytest_asyncio.fixture
async def gic():
    kg = {
        'node1': {'data': 123, 'signature': None, 'timestamp': datetime.now(timezone.utc).isoformat()},
        'node2': {'data': 456, 'signature': None, 'timestamp': datetime.now(timezone.utc).isoformat()},
        'node3': {'data': 789, 'signature': None, 'timestamp': datetime.now(timezone.utc).isoformat()},
    }
    g = GovernanceIntrusionContainment(knowledge_graph=kg)
    yield g, g.events
    await g.shutdown()
