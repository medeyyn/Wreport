import json
from decimal import Decimal

from app.analytics.demo import main
from app.models import ReportPeriod


def test_offline_export(monkeypatch, capsys):
    monkeypatch.delenv("BOT_TOKEN", raising=False)
    monkeypatch.setenv("USE_MOCK_DATA", "false")
    monkeypatch.setattr("sys.argv", ["demo", "--date", "2026-12-14"])
    main()
    data = json.loads(capsys.readouterr().out)
    assert set(data) == {period.value for period in ReportPeriod}
    assert data["today"]["report"]["currency"] == "KZT"
    assert data["today"]["previous"] == data["yesterday"]["current"]
    assert data["week"]["daily"] == data["month"]["daily"][-7:]
    assert data["today"]["reviews"]
    for report in data.values():
        current = report["current"]
        assert Decimal(report["net_revenue"]) - Decimal(current["cost_of_goods"]) == Decimal(
            current["gross_profit"]
        )
