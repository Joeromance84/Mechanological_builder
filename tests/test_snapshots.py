import pytest

def normalize_events(events):
    """Normalize events for testing."""
    if isinstance(events, list):
        return [{"type": e.get("type", "unknown")} for e in events if isinstance(e, dict)]
    return []

@pytest.mark.asyncio
async def test_basic_normalization():
    """Test event normalization function."""
    events = [{"type": "test", "timestamp": "123"}, {"type": "audit"}]
    normalized = normalize_events(events)
    assert len(normalized) == 2
    assert all("type" in event for event in normalized)

@pytest.mark.asyncio
async def test_empty_events():
    """Test handling of empty events."""
    result = normalize_events([])
    assert result == []