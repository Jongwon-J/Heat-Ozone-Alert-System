"""어댑터·시계·판정 로직을 묶는 서비스 계층. 환경변수 APP_DATA_MODE 하나로 데모/실제 전환."""
from __future__ import annotations

import datetime as dt
import logging
import threading
import time
from typing import Optional

from ..adapters import demo as D
from ..adapters import live as L
from ..adapters.base import GU_LIST, SystemClock
from ..settings import DATA_DIR, STATE_DIR, Settings
from . import alerts, forecast, messages
from .devices import DeviceStore, send_expo
from .shelters import ShelterIndex
from .routes import CarRouter, WalkRouter

from .status import STATE_LABEL, classify, feels_like, ozone_grade_word

log = logging.getLogger("app.service")


class Service:
    def __init__(self, s: Settings):
        self.s = s
        self.rules = s.rules
        if s.is_demo:
            dates = s.demo.get("dates") or [{"date": s.demo["date"], "title": ""}]
            self.demo_dates = [d["date"] for d in dates]
            self.demo_titles = {d["date"]: d.get("title", "") for d in dates}
            self.clock = D.DemoClock(s.demo)
            self.use_demo_date(s.demo["date"])
        else:
            self.bundle = None
            self.clock = SystemClock()
            self.air = L.LiveAirRealtime(s.airkorea_key)
            self.air_fc = L.LiveAirForecast(s.airkorea_key)
            self.kma = L.LiveKmaShortForecast(s.kma_key)
            self.wrn = L.LiveKmaWarning(s.kma_key)
        self.shelters = ShelterIndex(DATA_DIR, s.travel)
        self.walk_router = WalkRouter(DATA_DIR / "walk_graph.npz", s.travel["walk"]["m_per_min"])
        self.car_router = CarRouter(s.kakao_rest_key, s.travel["car"].get("m_per_min"))
        self.devices = DeviceStore(STATE_DIR)
        self._cache: dict[str, tuple[float, object]] = {}
        self._last_warning = None            # 실서비스: 특보 조회 실패 시 마지막 값(최대 3시간)
        self._whist: dict = {}               # 실서비스: 날짜 → {시: (특보 여부, 종류)}. 발령 판정을 시각별 특보로(메모리만)
        self._lock = threading.Lock()
        self._fetch_locks: dict[str, threading.Lock] = {}   # 같은 키를 동시에 두 번 부르지 않게

    # ---------- 데모 날짜 ----------
    def use_demo_date(self, date: str) -> None:
        if date not in self.demo_dates:
            raise ValueError(date)
        self.bundle = D.DemoBundle(DATA_DIR, date)
        self.clock.date = self.bundle.date
        self.air = D.DemoAirRealtime(self.bundle)
        self.air_fc = D.DemoAirForecast(self.bundle)
        self.kma = D.DemoKmaShortForecast(self.bundle)
        self.wrn = D.DemoKmaWarning(self.bundle)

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
            flock = self._fetch_locks.setdefault(key, threading.Lock())
        with flock:
            with self._lock:                    # 기다리는 동안 다른 요청이 채웠으면 그 값을 쓴다
                hit = self._cache.get(key)
                if hit and time.time() - hit[0] < ttl:
                    return hit[1]
            v = fn()
            with self._lock:
                self._cache[key] = (time.time(), v)
            return v

    def _series(self, gu: str, now: dt.datetime):
        """25개 구 오존을 한 번에 받아 5분 저장. 지도·홈(내 구)·알림 판정이 모두 같은 저장값을 쓴다."""
        return self._cached("oz:all", 300, lambda: self.air.ozone_all(now))[gu]

    def _warning(self, now: dt.datetime):
        w = self._cached("wrn", 600, lambda: self.wrn.heat_warning(now))
        if w.known:
            self._last_warning = (time.time(), w)
            if not self.s.is_demo:
                day = self._whist.setdefault(now.date(), {})
                day.setdefault(now.hour, (w.active, w.level))
                for old in [k for k in self._whist if k < now.date()]:
                    del self._whist[old]
            return w
        if self._last_warning and time.time() - self._last_warning[0] < 3 * 3600:
            lw = self._last_warning[1]
            return type(w)(lw.active, f"{lw.method}(마지막 확인값)", known=True)
        return w

    def meta(self) -> dict:
        demo = None
        if self.s.is_demo:
            d = str(self.bundle.date)
            demo = {"date": d, "running": self.clock.running, "phase": self.clock.phase(),
                    "session": self.clock.session, "seconds_per_hour": self.clock.sph,
                    "label": f"과거 자료 재생 · {d}",
                    "dates": [{"date": x, "title": self.demo_titles.get(x, "")} for x in self.demo_dates]}
        return {"mode": "demo" if self.s.is_demo else "live", "now": self.now().isoformat(), "demo": demo,
                "travel": self.s.travel, "rules": {k: self.rules[k] for k in ("ozone_ppm", "work_hours", "max_alerts_per_day")},
                "notes": [messages.DEMO_NOTE if self.s.is_demo else messages.PROVISIONAL_NOTE]}

    # ---------- 시각별 특보·체감온도(발령 판정·문구용) ----------
    def _warn_timeline(self, date: dt.date, now: dt.datetime):
        """라벨(시) → (특보 여부, 종류). 데모는 묶음의 시각별 특보, 실서비스는 이 서버가 본 시각별 기록
        (기록 전 시각은 처음 본 값, 기록이 없으면 지금 값)."""
        cur = self._warning(now)
        if self.s.is_demo:
            return lambda h: (lambda w: (w.active, w.level))(self.wrn.at_hour(date, h))
        hist = self._whist.get(date, {})

        def at(h: int):
            ks = [k for k in hist if k <= h]
            if ks:
                return hist[max(ks)]
            return hist[min(hist)] if hist else (cur.active, cur.level)
        return at

    def _feels_at(self, label: int, now: dt.datetime) -> Optional[float]:
        if self.s.is_demo:
            w = self.bundle.b["weather"].get(str(label)) or {}
            return feels_like(w.get("ta"), w.get("rh"))
        wx = self._cached("wx", 600, lambda: self.kma.current_weather(now))
        return feels_like(wx.ta, wx.rh)

    # ---------- 상태 ----------
    def _gu_state(self, gu: str, now: dt.datetime, warning) -> dict:
        series = self._series(gu, now)
        label, o3 = series.latest()
        m_date = series.date
        if o3 is None and series.fallback:         # 오늘 값이 없으면(밤 등) 마지막 측정을 보여 준다
            m_date, label, o3 = series.fallback
        stale = False
        if o3 is not None and label is not None:
            measured = dt.datetime.combine(m_date, dt.time()) + dt.timedelta(hours=label)
            stale = (now.replace(tzinfo=None) - measured) > dt.timedelta(hours=self.rules.get("stale_hours", 2))
        # 색·상태 이름은 최근 측정값 기준(오래된 값이면 화면에 '오래된 값' 표시). 발령·해제 판정은 아래 scan(오늘 값만) 그대로
        state = classify(o3, warning.active, self.rules["ozone_ppm"])
        wt = self._warn_timeline(series.date, now)
        evs = alerts.scan(gu, series.date, series.labels, lambda h: wt(h)[0], self.rules, self.session)
        subline = messages.SUBLINE[state]
        if not warning.known and state == "blind":
            subline = messages.SUBLINE_WARNING_UNKNOWN       # 특보를 모르면 '특보 없음'이라고 단정하지 않는다
        return {
            "gu": gu, "state": state, "state_label": STATE_LABEL[state],
            "headline": messages.HEADLINE[state], "subline": subline,
            "ozone": {"ppm": o3, "grade": ozone_grade_word(o3), "label_hour": label, "station": series.station,
                      "date": str(m_date) if o3 is not None else None, "stale": stale},
            "alert_active": alerts.is_active(evs), "alerts_today": sum(e.kind == "issue" for e in evs),
            "provisional": series.provisional,
        }

    def status(self, gu: Optional[str] = None) -> dict:
        now = self.now()
        warning = self._warning(now)
        weather = self._cached("wx", 600, lambda: self.kma.current_weather(now))
        at = feels_like(weather.ta, weather.rh)
        gus = [gu] if gu else GU_LIST
        items = [self._gu_state(g, now, warning) for g in gus]
        return {
            "as_of": now.isoformat(), "mode": "demo" if self.s.is_demo else "live",
            "demo_label": f"과거 자료 재생 · {self.bundle.date}" if self.s.is_demo else None,
            "heat_warning": {"active": warning.active, "method": warning.method, "known": warning.known, "level": warning.level},
            "weather": {"feels_like_c": at, "temp_c": weather.ta, "humidity": weather.rh, "label_hour": weather.label,
                        "station": "서울(108) 기준" if self.s.is_demo else "서울 격자(60,127) 초단기실황"},
            "provisional": not self.s.is_demo,
            "notice": messages.DEMO_NOTE if self.s.is_demo else messages.PROVISIONAL_NOTE,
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
            r.update(for_date=now.date().isoformat(), label="오늘 예보 · 어제 저녁 7시 발표", approximate=True,
                     issued={}, notes=list(dict.fromkeys(r["notes"])),
                     source="재현용 근사(당일 확정 관측). 실서비스는 에어코리아·기상청 예보")
            return r
        oz = self._cached("fc_oz", 1800, lambda: self.air_fc.ozone_tomorrow(now))
        wx = self._cached("fc_wx", 1800, lambda: self.kma.tomorrow_hourly(now))
        r = forecast.judge(oz, wx, self.rules).dict()
        r["for_date"] = (now + dt.timedelta(days=1)).date().isoformat()
        r["issued"] = {"ozone": oz.issued, "weather": wx.issued}
        r["approximate"] = self.s.is_demo
        r["label"] = "내일 예보"
        r["notes"] = list(dict.fromkeys(r["notes"]))
        if self.s.is_demo:
            r["source"] = "재현용 근사(다음날 확정 관측). 실서비스는 에어코리아·기상청 예보"
        return r

    def _forecast_due(self, now: dt.datetime) -> bool:
        hh, mm = map(int, self.s.schedule["forecast_alert_time"].split(":"))
        return (now.hour, now.minute) >= (hh, mm)

    # ---------- 이벤트(발령·해제·마감·전날 알림) ----------
    def events(self, gu: str, nearest: Optional[dict] = None, forecast_gu: Optional[str] = None) -> list[dict]:
        now = self.now()
        out: list[dict] = []
        if self.s.is_demo and not self.clock.running:
            return out
        is_prev_evening = self.s.is_demo and now.date() == self.bundle.date - dt.timedelta(days=1)
        if (is_prev_evening or not self.s.is_demo) and self._forecast_due(now):
            r = self.tomorrow()
            if r["status"] == "possible":
                t, b = messages.forecast_text(r, forecast_gu or gu, tuple(self.rules["work_hours"]))
                out.append({"id": f"{self.session}:fc:{r['for_date']}", "kind": "forecast", "gu": forecast_gu or gu,
                            "title": t, "body": b, "at": now.isoformat(), "forecast": r})
        warning = self._warning(now)
        series = self._series(gu, now)
        now_label = now.hour if now.date() == series.date else None
        wt = self._warn_timeline(series.date, now)
        for e in alerts.scan(gu, series.date, series.labels, lambda h: wt(h)[0], self.rules, self.session, now_label):
            lvl = wt(e.label)[1] or wt(e.label - 1)[1] or warning.level      # 해제 시각엔 특보가 없으니 직전 종류
            t, b = messages.alert_text(e.kind, gu, e.state, nearest if e.kind == "issue" else None, ppm=e.o3,
                                       warning_known=warning.known, warning_level=lvl, label=e.label,
                                       grade=ozone_grade_word(e.o3), prev=e.prev, feels=self._feels_at(e.label, now))
            out.append(e.dict() | {"title": t, "body": b, "at": f"{e.date}T{e.label:02d}:00",
                                   "nearest": nearest if e.kind == "issue" else None})
        return out

    def filter_for_device(self, device_id: str, items: list[dict]) -> list[dict]:
        """앱이 직접 띄우는 알림(데모·Expo Go)에도 기기 기준 하루 2회를 적용.
        이미 이 기기에 준 이벤트는 그대로 두고, 새 발령은 한도 안에서만 기록·전달한다. 등록 안 된 기기는 거르지 않는다."""
        if device_id not in self.devices.devices:
            return items
        # 데모는 같은 가상 날짜를 여러 번 재생하므로 재생(세션)마다 따로 센다(리허설 뒤 발표에서 알림이 빠지지 않게)
        today = f"{self.session}:{self.now().date()}" if self.s.is_demo else self.now().date().isoformat()
        cap = self.rules["max_alerts_per_day"]
        out = []
        for ev in items:
            if ev["id"] in self.devices.devices[device_id]["sent"]:
                out.append(ev)
            elif self.devices.should_send(device_id, ev, today, cap):
                self.devices.mark_sent(device_id, ev, today)
                out.append(ev)
        return out

    # ---------- 푸시 발송(백그라운드, 실서비스만) ----------
    def dispatch_once(self) -> int:
        """데모에서는 원격 푸시를 보내지 않는다."""
        if self.s.is_demo or not self.s.send_remote_push:
            return 0
        sent = 0
        now = self.now()
        today = now.date().isoformat()
        cap = self.rules["max_alerts_per_day"]
        for dev_id, d in list(self.devices.devices.items()):
            if not d.get("token") or not d.get("gu"):
                continue
            near = None
            cell = self.devices.cell(dev_id)
            if cell:
                near = self.shelters.first_indoor(int(cell[1:]), "car" if d.get("mode") == "car" else "walk", now)
            for ev in self.events(d["gu"], near, d.get("forecast_gu")):
                if ev["kind"] == "forecast" and not d.get("forecast", True):
                    continue
                if ev["kind"] != "forecast" and not d.get("alerts", True):
                    continue
                if not self.devices.should_send(dev_id, ev, today, cap):
                    continue
                res = send_expo(d["token"], ev["title"], ev["body"], {"eventId": ev["id"], "kind": ev["kind"], "gu": d["gu"]})
                if res == "ok":
                    self.devices.mark_sent(dev_id, ev, today)
                    sent += 1
                elif res == "unregistered":
                    self.devices.drop_token(dev_id)
                    break
                # 'retry'면 기록하지 않음 → 다음 주기에 다시 시도
        return sent
