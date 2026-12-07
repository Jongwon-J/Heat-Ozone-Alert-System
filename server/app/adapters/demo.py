"""데모 어댑터: server/data/demo/<날짜>.json(확정자료)을 가상 시각에 맞춰 재생한다."""
from __future__ import annotations

import datetime as dt
import json
import threading
import time
import uuid
from pathlib import Path
from typing import Optional

from .base import GU_LIST, KST, HeatWarning, HourlyForecast, OzoneForecast, OzoneSeries, Weather


class DemoClock:
    """가상 시각. 시작 직후 hold 초 동안은 '전날 19:00', 그 뒤 당일 start_time부터 1시간 = real_seconds_per_hour 초로 흐른다.
    일시정지(pause)·다시 재생(resume)·다음 정시로(step) 지원(발표 중 조작)."""

    def __init__(self, cfg: dict):
        self.date = dt.date.fromisoformat(cfg["date"])
        self.start = dt.time.fromisoformat(cfg["start_time"])
        self.end = dt.time.fromisoformat(cfg["end_time"])
        self.sph = float(cfg["real_seconds_per_hour"])
        self.hold = float(cfg["prev_evening_hold_seconds"])
        self._t0: Optional[float] = None
        self._paused: Optional[float] = None      # 멈춘 동안의 경과(초). None이면 흐르는 중
        self._lock = threading.Lock()
        self.session = "idle"
        self._mono = time.monotonic

    @property
    def running(self) -> bool:
        return self._t0 is not None

    @property
    def paused(self) -> bool:
        return self.running and self._paused is not None

    def _elapsed(self) -> float:
        if self._paused is not None:
            return self._paused
        return self._mono() - self._t0

    def _set_elapsed(self, e: float) -> None:
        if self._paused is not None:
            self._paused = e
        else:
            self._t0 = self._mono() - e

    def start_play(self, seconds_per_hour: Optional[float] = None, at: Optional[str] = None) -> None:
        """재생 시작. at('HH:MM')을 주면 전날 저녁을 건너뛰고 당일 그 시각부터(발표 데모)."""
        with self._lock:
            if seconds_per_hour:
                self.sph = float(seconds_per_hour)
            self._t0 = self._mono()
            self._paused = None
            self.session = uuid.uuid4().hex[:8]
            if at:
                self._set_elapsed(self.hold + self._hours_to(at) * self.sph)

    def _hours_to(self, hhmm: str) -> float:
        target = dt.datetime.combine(self.date, dt.time.fromisoformat(hhmm), KST)
        start = dt.datetime.combine(self.date, self.start, KST)
        return max(0.0, (target - start).total_seconds() / 3600)

    def seek(self, hhmm: str) -> None:
        """재생 중 가상 시각을 당일 hh:mm으로 옮긴다(발표 중 건너뛰기). 재생 중이 아니면 먼저 시작한다."""
        hours = self._hours_to(hhmm)
        with self._lock:
            if self._t0 is None:
                self.session = uuid.uuid4().hex[:8]
                self._t0 = self._mono()
            self._set_elapsed(self.hold + hours * self.sph)

    def pause(self) -> None:
        with self._lock:
            if self._t0 is not None and self._paused is None:
                self._paused = self._mono() - self._t0

    def resume(self) -> None:
        with self._lock:
            if self._t0 is not None and self._paused is not None:
                self._t0 = self._mono() - self._paused
                self._paused = None

    def step(self) -> None:
        """다음 정시로(전날 저녁이면 당일 시작 시각으로). 끝 시각을 넘지 않는다."""
        with self._lock:
            if self._t0 is None:
                return
            e = self._elapsed()
            if e < self.hold:
                self._set_elapsed(self.hold)
                return
            now = self._now_from(e)
            nxt = (now + dt.timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
            end = dt.datetime.combine(self.date, self.end, KST)
            nxt = min(nxt, end)
            start = dt.datetime.combine(self.date, self.start, KST)
            self._set_elapsed(self.hold + (nxt - start).total_seconds() / 3600 * self.sph + 0.01)

    def stop(self) -> None:
        with self._lock:
            self._t0 = None
            self._paused = None
            self.session = "idle"

    def phase(self) -> str:
        if not self.running:
            return "idle"
        if self._elapsed() < self.hold:
            return "prev_evening"
        return "ended" if self.now() >= dt.datetime.combine(self.date, self.end, KST) else "playing"

    def _now_from(self, e: float) -> dt.datetime:
        start = dt.datetime.combine(self.date, self.start, KST)
        if e < self.hold:
            return dt.datetime.combine(self.date - dt.timedelta(days=1), dt.time(19, 0), KST)
        t = start + dt.timedelta(hours=(e - self.hold) / self.sph)
        return min(t, dt.datetime.combine(self.date, self.end, KST))

    def now(self) -> dt.datetime:
        if not self.running:
            return dt.datetime.combine(self.date, self.start, KST)
        return self._now_from(self._elapsed())

    def seconds_until(self, t: dt.datetime) -> Optional[float]:
        """가상 시각 t까지 실제 몇 초 남았는지(멈춰 있으면 None). 지난 시각이면 음수."""
        if not self.running or self._paused is not None:
            return None
        e = self._elapsed()
        prev19 = dt.datetime.combine(self.date - dt.timedelta(days=1), dt.time(19, 0), KST)
        if t <= prev19:
            return -e
        start = dt.datetime.combine(self.date, self.start, KST)
        target_e = self.hold + max(0.0, (t - start).total_seconds() / 3600) * self.sph
        return target_e - e


class DemoBundle:
    def __init__(self, data_dir: Path, date: str):
        p = data_dir / "demo" / f"{date}.json"
        with open(p, encoding="utf-8") as f:
            self.b = json.load(f)
        self.date = dt.date.fromisoformat(self.b["date"])

    delay_hours = 0   # 데모 전용: 측정값이 N시간 늦게 들어오는 상황 재현(0 = 평소)

    @staticmethod
    def available_label(now: dt.datetime) -> int:
        """라벨 h = (h-1)~h시 평균. h시 정각에 공개된 것으로 본다(데모 측정 지연을 켜면 그만큼 늦게)."""
        return now.hour - DemoBundle.delay_hours


class DemoAirRealtime:
    def __init__(self, bundle: DemoBundle):
        self.bundle = bundle

    def ozone_today(self, gu: str, now: dt.datetime) -> OzoneSeries:
        d = self.bundle.b["ozone"].get(gu)
        if d is None or now.date() != self.bundle.date:
            return OzoneSeries(gu, d["station"] if d else f"{gu} 도시대기측정소", now.date(), {}, provisional=False)
        upto = DemoBundle.available_label(now)
        labels = {int(h): v for h, v in d["o3"].items() if int(h) <= upto}
        return OzoneSeries(gu, d["station"], self.bundle.date, labels, provisional=False)

    def ozone_all(self, now: dt.datetime) -> dict[str, OzoneSeries]:
        return {gu: self.ozone_today(gu, now) for gu in GU_LIST}


class DemoAirForecast:
    def __init__(self, bundle: DemoBundle):
        self.bundle = bundle

    def ozone_tomorrow(self, now: dt.datetime) -> OzoneForecast:
        f = self.bundle.b["forecast_for_date"]
        if now.date() == self.bundle.date - dt.timedelta(days=1):
            return OzoneForecast(f["ozone_grade"], f"{self.bundle.b['prev_date']} 19:00(재현)", f["method"])
        return OzoneForecast(None, None, "데모 날짜의 다음날 자료는 재생 범위 밖")


class DemoKmaShortForecast:
    def __init__(self, bundle: DemoBundle):
        self.bundle = bundle

    def tomorrow_hourly(self, now: dt.datetime) -> HourlyForecast:
        f = self.bundle.b["forecast_for_date"]
        if now.date() != self.bundle.date - dt.timedelta(days=1):
            return HourlyForecast({}, None, "재생 범위 밖")
        w = self.bundle.b["weather"]
        hours = {h: (w[str(h)]["ta"], w[str(h)]["rh"]) for h in range(10, 19) if str(h) in w}
        return HourlyForecast(hours, f"{self.bundle.b['prev_date']} 17:00 발표분(재현)", f["method"])

    def current_weather(self, now: dt.datetime) -> Weather:
        if now.date() != self.bundle.date:
            return Weather(None, None, None)
        w = self.bundle.b["weather"]
        for h in range(now.hour, 0, -1):
            x = w.get(str(h))
            if x and x["ta"] is not None:
                return Weather(x["ta"], x["rh"], h)
        return Weather(None, None, None)


class DemoKmaWarning:
    """특보 재생. 묶음의 heat_warning.timeline이 있으면 시각별(예: 0시부터 '주의보', 16시부터 '경보'), 없으면 하루 내내 같은 값."""

    def __init__(self, bundle: DemoBundle):
        self.bundle = bundle

    def at_hour(self, d: dt.date, hour: int) -> HeatWarning:
        hw = self.bundle.b["heat_warning"]
        if d != self.bundle.date:
            v = bool(hw["prev"])
            return HeatWarning(v, hw["method"], level=(hw.get("prev_level") or "특보") if v else None)
        tl = hw.get("timeline")
        if tl:
            level = None
            for e in sorted(tl, key=lambda e: e["from"]):
                if e["from"] <= hour:
                    level = e["level"]
            return HeatWarning(level is not None, hw["method"], level=level)
        v = bool(hw["value"])
        return HeatWarning(v, hw["method"], level="특보" if v else None)

    def heat_warning(self, now: dt.datetime) -> HeatWarning:
        return self.at_hour(now.date(), now.hour)
