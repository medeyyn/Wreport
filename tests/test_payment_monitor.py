import asyncio

import httpx
import pytest

from app.database import Database
from app.models import BackendUnavailableError, PaymentStatus
from app.payments.monitor import VboxPaymentMonitor
from tests.test_vbox_client import EVENT, client_for


def change(sequence, status="succeeded"):
    return {"sequence": sequence, "event": {**EVENT, "status": status}}


async def test_restart_replay_and_later_status_of_same_payment(tmp_path):
    seen = []
    rows = [change(1, "pending")]

    def handle(request):
        seen.append(request.url.params["after"])
        return httpx.Response(200, json=rows)

    url = f"sqlite+aiosqlite:///{tmp_path / 'demo.db'}"
    client = client_for(handle)

    async def poll_after_restart():
        db = Database(url)
        try:
            await db.init()
            return await VboxPaymentMonitor(client, sessions=db.session).poll_events()
        finally:
            await db.dispose()

    try:
        (first,) = await poll_after_restart()
        assert first.status == PaymentStatus.PENDING
        assert await poll_after_restart() == []
        rows.extend([change(3, "refunded"), change(2), change(2)])
        updates = await poll_after_restart()
        assert [e.status for e in updates] == [PaymentStatus.SUCCEEDED, PaymentStatus.REFUNDED]
        assert all(e.payment_id == first.payment_id for e in updates)
        assert await poll_after_restart() == []
        assert seen == ["0", "1", "1", "3"]
    finally:
        await client.aclose()


async def test_failed_poll_does_not_advance_cursor(db):
    responses = iter(
        [
            httpx.Response(200, json=[change(1)]),
            httpx.Response(503),
            httpx.Response(200, json=[change(2), change(2, "failed")]),
            httpx.Response(200, json=[change(2)]),
        ]
    )
    positions = []

    def handle(request):
        positions.append(request.url.params["after"])
        return next(responses)

    client = client_for(handle)
    monitor = VboxPaymentMonitor(client, sessions=db.session)
    try:
        assert len(await monitor.poll_events()) == 1
        for _ in range(2):
            with pytest.raises(BackendUnavailableError):
                await monitor.poll_events()
        assert len(await monitor.poll_events()) == 1
        assert positions == ["0", "1", "1", "1"]
    finally:
        await client.aclose()


async def test_overlapping_pollers_claim_batch_once(tmp_path):
    barrier = asyncio.Barrier(2)

    async def handle(request):
        await asyncio.wait_for(barrier.wait(), timeout=5)
        return httpx.Response(200, json=[change(1)])

    client = client_for(handle)
    db = Database(f"sqlite+aiosqlite:///{tmp_path / 'race.db'}")
    try:
        await db.init()
        a = VboxPaymentMonitor(client, sessions=db.session)
        b = VboxPaymentMonitor(client, sessions=db.session)
        results = await asyncio.gather(a.poll_events(), b.poll_events())
        assert sorted(map(len, results)) == [0, 1]
    finally:
        await client.aclose()
        await db.dispose()
