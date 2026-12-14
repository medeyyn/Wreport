"""Export a reproducible set of mock reports without loading .env or starting Telegram."""

import argparse
import asyncio
import json
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from app.analytics.mock import MockAnalyticsProvider
from app.models import ReportPeriod


async def export(day: date, tz: ZoneInfo, currency: str) -> dict:
    provider = MockAnalyticsProvider(tz=tz, currency=currency)
    now = datetime.combine(day, time(23, 59, 59), tz)
    reports = {}
    for period in ReportPeriod:
        details = await provider.get_details(period, now=now)
        sales = details.current.sales
        reports[period.value] = {
            **details.model_dump(mode="json"),
            "average_check": str(sales.average_check),
            "net_revenue": str(sales.net_revenue),
        }
    return reports


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", type=date.fromisoformat, default=date(2026, 12, 14))
    parser.add_argument("--timezone", type=ZoneInfo, default=ZoneInfo("Asia/Almaty"))
    parser.add_argument("--currency", default="KZT")
    args = parser.parse_args()
    reports = asyncio.run(export(args.date, args.timezone, args.currency))
    print(json.dumps(reports, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
