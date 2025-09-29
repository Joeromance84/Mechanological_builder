import pytest
import json
from pathlib import Path

@pytest.mark.asyncio
async def test_snapshot_operations(gic, tmp_path):
    g, _ = gic
    snapshot_dir = tmp_path / 'snapshots'
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    g.snapshot_dir = str(snapshot_dir)
    ok = await g.snapshot_restorer(g.knowledge_graph)
    assert ok
    loaded = await g.snapshot_loader()
    assert loaded == g.knowledge_graph
    assert any(e.get('type') == 'snapshot_restored' for e in g.local_audit_log)

@pytest.mark.asyncio
async def test_failed_snapshot_operations(gic, tmp_path):
    g, _ = gic
    non_existent_parent = tmp_path / 'nonexistent_parent' / 'snapshots'
    g.snapshot_dir = str(non_existent_parent)
    with pytest.raises(OSError):
        await g.snapshot_restorer({'node': {'data': 'x'}})
    with pytest.raises(FileNotFoundError):
        await g.snapshot_loader()
    assert any(e.get('type') == 'snapshot_restore_failed' for e in g.local_audit_log)

@pytest.mark.asyncio
async def test_multi_signature(gic):
    g, _ = gic
    action_id = 'test_action'
    signer1 = g.crypto_manager.sign(action_id.encode())
    signer2 = g.crypto_manager.sign((action_id + '_diff').encode())
    result1 = await g.request_multi_signature(action_id, signer1)
    assert not result1
    result2 = await g.request_multi_signature(action_id, signer2)
    assert result2
    assert any(e.get('type') == 'signature_complete' for e in g.local_audit_log)

@pytest.mark.asyncio
async def test_empty_knowledge_graph(gic):
    g, _ = gic
    g.knowledge_graph = {}
    await g.periodic_integrity_check(0)
    assert not g.events
    assert any(e.get('type') == 'integrity_check' for e in g.local_audit_log)
