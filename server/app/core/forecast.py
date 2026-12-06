"""전날 알림 (설계안 3절): 공식 예보만 쓴다. 자체 예측 모델은 Gate 2 불통과로 쓰지 않는다."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Optional

from ..adapters.base import HourlyForecast, OzoneForecast
from .status import feels_like


@dataclass
class TomorrowResult:
    status: str                    # possible | not_expected | no_forecast | weather_missing
    ozone_grade: Optional[str]
    at_max: Optional[float]
    message: str
    source: str
    notes: list[str]

    def dict(self) -> dict:
        return asdict(self)


SOURCE = "에어코리아 대기질 예보 · 기상청 단기예보"


def judge(oz: OzoneForecast, wx: HourlyForecast, rules: dict) -> TomorrowResult:
    notes = [n for n in (oz.note, wx.note) if n]
    ats = [feels_like(t, h) for t, h in wx.hours.values()]
    ats = [a for a in ats if a is not None]
    at_max = max(ats) if ats else None
    if oz.grade is None:
        return TomorrowResult("no_forecast", None, at_max, "오존 예보 기간이 아니에요", SOURCE, notes)
    bad = oz.grade in rules["forecast_ozone_grades"]
    if not bad:
        return TomorrowResult("not_expected", oz.grade, at_max, f"내일 서울 오존 예보는 '{oz.grade}'이에요", SOURCE, notes)
    if at_max is None:
        return TomorrowResult("weather_missing", oz.grade, None,
                              f"내일 서울 오존 '{oz.grade}' 예보예요. 기온 예보를 받지 못했어요", SOURCE, notes)
    if at_max < rules["forecast_at_threshold_c"]:
        return TomorrowResult("possible", oz.grade, at_max, "내일 오존 사각지대 가능(서울 권역)", SOURCE, notes)
    # 오존 나쁨 + 체감 33℃ 이상: '사각지대'(특보 없는 오존)가 아니라 폭염 특보와 겹칠 가능성. 19시 알림은 명세대로 보내지 않고
    # 화면에는 경고로 보여 준다(2차 리뷰 A8·C2, 결정대기 27번)
    return TomorrowResult("heat_possible", oz.grade, at_max,
                          f"내일 오존 '{oz.grade}'에 폭염 특보도 가능해요(체감 {at_max:.0f}℃)", SOURCE, notes)
