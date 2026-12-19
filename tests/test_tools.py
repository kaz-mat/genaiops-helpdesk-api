from datetime import date

from app.tools.calendar import add_business_days


def test_add_business_days():
    assert add_business_days(date(2026, 10, 7), 3, ctx=None)["result"] == "2026-10-12"   # 水曜 → 土日を飛ばして月曜
    assert add_business_days(date(2026, 12, 28), 1, ctx=None)["result"] == "2027-01-04"  # 年末年始を飛ばす
