"""자료 어댑터 인터페이스. 데모(과거 자료 재생)와 실제(data.go.kr) 구현이 같은 모양을 돌려준다."""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Optional, Protocol

KST = dt.timezone(dt.timedelta(hours=9))

GU_LIST = ["강남구", "강동구", "강북구", "강서구", "관악구", "광진구", "구로구", "금천구", "노원구", "도봉구",
           "동대문구", "동작구", "마포구", "서대문구", "서초구", "성동구", "성북구", "송파구", "양천구", "영등포구",
           "용산구", "은평구", "종로구", "중구", "중랑구"]


@dataclass
class OzoneSeries:
    """한 구 도시대기측정소의 오늘 시간값. labels: 측정 라벨(1~24, 구간 끝 표기) → ppm 또는 None(결측)."""
    gu: str
    station: str
    date: dt.date
    labels: dict[int, Optional[float]]
    provisional: bool            # 실시간(미확정) 자료면 True
    # 오늘 값이 하나도 없을 때 화면에만 보여 줄 마지막 측정(날짜, 라벨, ppm). 발령·해제 판정(labels)에는 넣지 않는다.
    fallback: Optional[tuple[dt.date, int, float]] = None

    def latest(self) -> tuple[Optional[int], Optional[float]]:
        for h in sorted(self.labels, reverse=True):
            if self.labels[h] is not None:
                return h, self.labels[h]
        return None, None


@dataclass
class Weather:
    ta: Optional[float]
    rh: Optional[float]
    label: Optional[int]


@dataclass
class HeatWarning:
    active: bool
    method: str                  # '기상청 특보' 또는 '재현값(...)'
    known: bool = True           # 자료를 받지 못했으면 False
    level: Optional[str] = None  # '경보'·'주의보'(실서비스 특보문), 데모 재현값은 '특보'


@dataclass
class OzoneForecast:
    grade: Optional[str]         # 좋음/보통/나쁨/매우나쁨, 예보 없음이면 None
    issued: Optional[str]
    note: str


@dataclass
class HourlyForecast:
    hours: dict[int, tuple[Optional[float], Optional[float]]]   # 시(10~18) → (기온, 습도)
    issued: Optional[str]
    note: str


class Clock(Protocol):
    def now(self) -> dt.datetime: ...


class AirRealtime(Protocol):
    def ozone_today(self, gu: str, now: dt.datetime) -> OzoneSeries: ...
    def ozone_all(self, now: dt.datetime) -> dict[str, OzoneSeries]: ...   # 25개 구 한 번에


class AirForecast(Protocol):
    def ozone_tomorrow(self, now: dt.datetime) -> OzoneForecast: ...


class KmaShortForecast(Protocol):
    def tomorrow_hourly(self, now: dt.datetime) -> HourlyForecast: ...
    def current_weather(self, now: dt.datetime) -> Weather: ...


class KmaWarning(Protocol):
    def heat_warning(self, now: dt.datetime) -> HeatWarning: ...


class SystemClock:
    def now(self) -> dt.datetime:
        return dt.datetime.now(KST)
