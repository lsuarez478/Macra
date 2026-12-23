from datetime import UTC, date, datetime

import pytest

from app.core import dates
from app.core.config import Settings


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        (
            "postgresql://u:p%40ss@host/db?sslmode=require&channel_binding=require",
            "postgresql+asyncpg://u:p%40ss@host/db?ssl=require",
        ),
        ("postgres://u:p@host:5432/db", "postgresql+asyncpg://u:p@host:5432/db"),
        ("sqlite+aiosqlite:///./macra.db", "sqlite+aiosqlite:///./macra.db"),
    ],
)
def test_database_url_is_adapted_to_asyncpg(given: str, expected: str):
    assert Settings(database_url=given).database_url == expected


def test_today_uses_the_app_timezone(monkeypatch):
    class FakeDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            # 01:30 UTC del 21 son las 22:30 del 20 en Argentina.
            return datetime(2026, 12, 21, 1, 30, tzinfo=UTC).astimezone(tz)

    monkeypatch.setattr(dates, "datetime", FakeDatetime)
    assert dates.today() == date(2026, 12, 20)
