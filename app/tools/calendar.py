"""道具: 営業日の計算（LLM は日付の計算を間違えやすいので、プログラムで正確に数える）"""
from datetime import date, timedelta

from pydantic import BaseModel, Field

from app.tools.base import ToolContext, ToolSpec

WEEKDAYS = "月火水木金土日"


def is_business_day(d: date) -> bool:
    """営業日か（土日と年末年始の12月29日〜1月3日は休み。練習のため、祝日は扱わない）"""
    new_year = (d.month == 12 and d.day >= 29) or (d.month == 1 and d.day <= 3)
    return d.weekday() < 5 and not new_year


class AddBusinessDaysArgs(BaseModel):
    start: date = Field(description="数え始める日（2026-10-07 の形）")
    days: int = Field(ge=1, le=60, description="進める営業日の数")


def label(d: date) -> str:
    return f"{d.isoformat()}（{WEEKDAYS[d.weekday()]}）"


def add_business_days(start: date, days: int, ctx: ToolContext) -> dict:
    d, count = start, 0
    while count < days:                       # start の翌日から数えて、days 日目の営業日
        d += timedelta(days=1)
        if is_business_day(d):
            count += 1
    dates, x = [], start
    while len(dates) < days:                  # start から数えて days 日分の営業日（start が営業日なら含む）
        if is_business_day(x):
            dates.append(label(x))
        x += timedelta(days=1)
    return {"start": label(start), "days": days,
            "result": d.isoformat(), "weekday": WEEKDAYS[d.weekday()],
            "days_from_start": dates}


ADD_BUSINESS_DAYS = ToolSpec(
    name="add_business_days",
    description=("営業日を数える。土日と年末年始（12月29日〜1月3日）は営業日に数えない。"
                 "result は、start の日から営業日を days 日進めた日付（start の日は数えない。「3営業日後」に使う）。"
                 "days_from_start は、start から数えて days 日分の営業日の一覧（start が営業日なら含む。"
                 "「水曜から3営業日休む」ときの休む日と最終日に使う）。"),
    args=AddBusinessDaysArgs,
    func=add_business_days,
    progress="営業日を計算しています…")
