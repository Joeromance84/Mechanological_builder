import pytest
import json

def normalize_events(events):
    def _norm(obj):
        if isinstance(obj, list):
            return [_norm(x) for x in obj]
        if isinstance(obj, dict):
            return {k: _norm(v) for k, v in sorted(obj.items()) if k not in ('timestamp', 'session_id', 'hash')}
        return obj
    return _norm(events)

@pytest.mark.skip(reason="pytest-insta TypeError")
@pytest.mark.asyncio
async def test_audit_events_snapshot(gic, snapshot):
    g, events = gic
    await g.periodic_integrity_check(0)
    g.knowledge_graph['node1']['data'] = 'changed'
    await g.periodic_integrity_check(0)
    snapshot(normalize_events(events))

@pytest.mark.asyncio
async def test_shutdown(gic):
    g, _ = gic
    await g.shutdown()
    assert not g.pending_signatures
    assert not g.integrity_hash_history
    assert any(e.get('type') == 'governance_shutdown' for e in g.local_audit_log)

@pytest.mark.asyncio
async def test_persist_audit_hook(gic):
    g, _ = gic
    event = {'type': 'test_event', 'data': 'test'}
    g.persist_audit_hook(event)
    assert any(e.get('type') == 'test_event' for e in g.local_audit_log)
