async def test_subscribe_and_unsubscribe(db):
    await db.upsert_subscriber(100, "alice")
    await db.upsert_subscriber(200, None)
    assert sorted(await db.daily_report_chat_ids()) == [100, 200]

    assert await db.unsubscribe(100) is True
    assert await db.unsubscribe(999) is False
    assert await db.daily_report_chat_ids() == [200]
    assert await db.payment_alert_chat_ids() == [200]

    await db.upsert_subscriber(100, "alice")  # re-subscribe
    assert sorted(await db.payment_alert_chat_ids()) == [100, 200]


async def test_creates_sqlite_directory(tmp_path):
    from app.database import Database

    path = tmp_path / "nested" / "dir" / "test.db"
    database = Database(f"sqlite+aiosqlite:///{path}")
    await database.init()
    await database.dispose()
    assert path.exists()
