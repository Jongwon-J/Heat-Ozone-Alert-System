"""어댑터·시계·판정 로직을 묶는 서비스 계층. 환경변수 APP_DATA_MODE 하나로 데모/실제 전환."""
from __future__ import annotations

import datetime as dt
import logging
import threading
import time
from typing import Optional

from ..adapters import demo as D
from ..adapters import live as L
from ..adapters.base import GU_LIST, KST, SystemClock
from ..settings import DATA_DIR, STATE_DIR, Settings
from . import alerts, forecast, messages
from .devices import DeviceStore, send_expo
from .shelters import ShelterIndex
from .status import STATE_LABEL, classify, feels_like, ozone_grade_word

log = logging.getLogger("app.service")


class Service:
    def __init__(self, s: Settings):
        self.s = s
        self.rules = s.rules
        if s.is_demo:
            self.bundle = D.DemoBundle(DATA_DIR, s.demo["date"])
            self.clock = D.DemoClock(s.demo)
            self.air = D.DemoAirRealtime(self.bundle)
            self.air_fc = D.DemoAirForecast(self.bundle)
            self.kma = D.DemoKmaShortForecast(self.bundle)
            self.wrn = D.DemoKmaWarning(self.bundle)
        else:
            self.bundle = None
            self.clock = SystemClock()
            self.air = L.LiveAirRealtime(s.airkorea_key)
            self.air_fc = L.LiveAirForecast(s.airkorea_key)
            self.kma = L.LiveKmaShortForecast(s.kma_key)
            self.wrn = L.LiveKmaWarning(s.kma_key)
        self.shelters = ShelterIndex(DATA_DIR, s.travel)
        self.devices = DeviceStore(STATE_DIR)
        self._cache: dict[str, tuple[float, object]] = {}
        self._lock = threading.Lock()

    # ---------- 공통 ----------
    def now(self) -> dt.datetime:
        return self.clock.now()

    @property
    def session(self) -> str:
        return getattr(self.clock, "session", "live")

    def _cached(self, key: str, ttl: float, fn):
        if self.s.is_demo:
            return fn()                         # 데모는 가상 시각이 빨리 흐르므로 캐시하지 않음
        with self._lock:
            hit = self._cache.get(key)
            if hit and time.time() - hit[0] < ttl:
                return hit[1]
        v = fn()
        with self._lock:
            self._cache[key] = (time.time(), v)
        return v

    def meta(self) -> dict:
        demo = None
        if self.s.is_demo:
            demo = {"date": self.s.demo["date"], "running": self.clock.running, "phase": self.clock.phase(),
                    "session": self.clock.session, "seconds_per_hour": self.clock.sph,
                    "label": f"과거 자료 재생 · {self.s.demo['date']}"}
        return {"mode": "demo" if self.s.is_demo else "live", "now": self.now().isoformat(), "demo": demo,
                "travel": self.s.travel, "rules": {k: self.rules[k] for k in ("ozone_ppm", "work_hours", "max_alerts_per_day")},
                "notes": [messages.DEMO_NOTE if self.s.is_demo else messages.PROVISIONAL_NOTE]}

    # ---------- 상태 ----------
    def _gu_state(self, gu: str, now: dt.datetime, warning, weather) -> dict:
        series = self._cached(f"oz:{gu}", 300, lambda: self.air.ozone_today(gu, now))
        label, o3 = series.latest()
        state = classify(o3, warning.active, self.rules["ozone_ppm"])
        evs = alerts.scan(gu, series.date, series.labels, warning.active, self.rules, self.session)
        return {
            "gu": gu, "state": state, "state_label": STATE_LABEL[state],
            "headline": messages.HEADLINE[state], "subline": messages.SUBLINE[state],
            "ozone": {"ppm": o3, "grade": ozone_grade_word(o3), "label_hour": label, "station": series.station},
            "alert_active": alerts.is_active(evs), "alerts_today": sum(e.kind == "issue" for e in evs),
            "provisional": series.provisional,
        }

    def status(self, gu: Optional[str] = None) -> dict:
        now = self.now()
        warning = self._cached("wrn", 600, lambda: self.wrn.heat_warning(now))
        weather = self._cached("wx", 600, lambda: self.kma.current_weather(now))
        at = feels_like(weather.ta, weather.rh)
        gus = [gu] if gu else GU_LIST
        items = [self._gu_state(g, now, warning, weather) for g in gus]
        provisional = any(i["provisional"] for i in items)
        return {
            "as_of": now.isoformat(), "mode": "demo" if self.s.is_demo else "live",
            "demo_label": f"과거 자료 재생 · {self.s.demo['date']}" if self.s.is_demo else None,
            "heat_warning": {"active": warning.active, "method": warning.method, "known": warning.known},
            "weather": {"feels_like_c": at, "temp_c": weather.ta, "humidity": weather.rh, "label_hour": weather.label,
                        "station": "서울(108) 기준" if self.s.is_demo else "서울 격자(60,127) 초단기실황"},
            "provisional": provisional,
            "notice": messages.PROVISIONAL_NOTE if provisional else messages.DEMO_NOTE,
            "items": items,
        }

    # ---------- 전날 알림 ----------
    def tomorrow(self) -> dict:
        now = self.now()
        if self.s.is_demo and now.date() == self.bundle.date:
            # 데모 당일: '내일' 자료는 재생 범위 밖 → 어제 19시 판정(오늘 대상)을 '오늘'로 보여 준다
            prev = now - dt.timedelta(days=1)
            r = forecast.judge(self.air_fc.ozone_tomorrow(prev), self.kma.tomorrow_hourly(prev), self.rules).dict()
            r["message"] = r["message"].replace("내일 ", "오늘 ")
            r.update(for_date=now.date().isoformat(), label="오늘 · 어제 19시 예보", approximate=True,
                     issued={}, notes=list(dict.fromkeys(r["notes"])),
                     source="재현용 근사(당일 확정 관측). 실서비스는 에어코리아·기상청 예보")
            return r
        oz = self._cached("fc_oz", 1800, lambda: self.air_fc.ozone_tomorrow(now))
        wx = self._cached("fc_wx", 1800, lambda: self.kma.tomorrow_hourly(now))
        r = forecast.judge(oz, wx, self.rules).dict()
        r["for_date"] = (now + dt.timedelta(days=1)).date().isoformat()
        r["issued"] = {"ozone": oz.issued, "weather": wx.issued}
        r["approximate"] = self.s.is_demo
        r["label"] = "내일"
        r["notes"] = list(dict.fromkeys(r["notes"]))
        if self.s.is_demo:
            r["source"] = "재현용 근사(다음날 확정 관측). 실서비스는 에어코리아·기상청 예보"
        return r

    def _forecast_due(self, now: dt.datetime) -> bool:
        hh, mm = map(int, self.s.schedule["forecast_alert_time"].split(":"))
        return (now.hour, now.minute) >= (hh, mm)

    # ---------- 이벤트(발령·해제·전날 알림) ----------
    def events(self, gu: str, device_id: Optional[str] = None, nearest: Optional[dict] = None) -> list[dict]:
        now = self.now()
        out: list[dict] = []
        if self.s.is_demo and not self.clock.running:
            return out
        # 전날 알림: 데모는 '전날 19시' 구간, 실서비스는 매일 19시 이후
        is_prev_evening = self.s.is_demo and now.date() == self.bundle.date - dt.timedelta(days=1)
        if (is_prev_evening or not self.s.is_demo) and self._forecast_due(now):
            r = self.tomorrow()
            if r["status"] == "possible":
                t, b = messages.forecast_text(r)
                out.append({"id": f"{self.session}:fc:{r['for_date']}", "kind": "forecast", "gu": gu,
                            "title": t, "body": b, "at": now.isoformat(), "forecast": r})
        warning = self._cached("wrn", 600, lambda: self.wrn.heat_warning(now))
        series = self._cached(f"oz:{gu}", 300, lambda: self.air.ozone_today(gu, now))
        for e in alerts.scan(gu, series.date, series.labels, warning.active, self.rules, self.session):
            t, b = messages.alert_text(e.kind, gu, e.state, nearest if e.kind == "issue" else None)
            out.append(e.dict() | {"title": t, "body": b, "at": f"{e.date}T{e.label:02d}:00",
                                   "nearest": nearest if e.kind == "issue" else None})
        return out

    # ---------- 푸시 발송(백그라운드) ----------
    def dispatch_once(self) -> int:
        sent = 0
        for dev_id, d in list(self.devices.devices.items()):
            if not d.get("token") or not d.get("gu"):
                continue
            near = None
            cell = self.devices.cell(dev_id)
            if cell:
                near = self.nearest_by_cell(cell)
            for ev in self.events(d["gu"], dev_id, near):
                if ev["kind"] == "forecast" and not d.get("forecast", True):
                    continue
                if ev["kind"] in ("issue", "release") and not d.get("alerts", True):
                    continue
                if self.devices.mark_sent(dev_id, ev["id"]) and self.s.send_remote_push:
                    sent += send_expo(d["token"], ev["title"], ev["body"], {"eventId": ev["id"], "kind": ev["kind"], "gu": d["gu"]})
        return sent

    def nearest_by_cell(self, cell: str) -> Optional[dict]:
        t = self.shelters.tables["walk"]
        i = int(cell[1:])
        for dd, j in zip(t.dist[i], t.idx[i]):
            if j >= 0:
                s = self.shelters.shelters[int(j)]
                if s["indoor"] == "실내":
                    return {"name": s["name"], "indoor": "실내", "distance_m": int(dd),
                            "minutes": max(1, round(float(dd) / self.s.travel["walk"]["m_per_min"]))}
        return None
