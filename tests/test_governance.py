import pytest

@pytest.mark.asyncio
async def test_snapshot_operations(gic, tmp_path):
    g, _ = gic
    g.snapshot_dir = str(tmp_path / 'snapshots')
    ok = await g.snapshot_restorer(g.knowledge_graph)
    assert ok
    loaded = await g.snapshot_loader()
    assert loaded == g.knowledge_graph
    assert any(e.get('type') == 'snapshot_restored' for e in g.local_audit_log)

@pytest.mark.asyncio
async def test_failed_operations(gic, tmp_path):
    g, _ = gic
    invalid_path = tmp_path / 'invalid' / 'deeply'
    g.snapshot_dir = str(invalid_path)
    ok = await g.snapshot_restorer({'data': 123})
    assert ok
    assert invalid_path.exists()
    loaded = await g.snapshot_loader()
    assert loaded == {'data': 123}

@pytest.mark.asyncio
async def test_multi_signature(gic):
    g, _ = gic
    signer1 = g.crypto_manager.sign(b'some_action')
    signer2 = g.crypto_manager.sign(b'some_other_action')
    res1 = await g.request_multi_signature('some_action', signer1)
    assert not res1
    res2 = await g.request_multi_signature('some_action', signer2)
    assert res2
    assert any(e.get('type') == 'signature_complete' for e in g.local_audit_log)
