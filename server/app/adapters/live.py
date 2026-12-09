"""실제 어댑터(공공데이터포털 data.go.kr). APP_DATA_MODE=live 와 .env 키가 있을 때만 쓰인다.

요청 형식은 docs/app/API_연동.md 참고. 2026-12-06 실제 응답으로 네 서비스 형식을 확인했다(폭염 특보 문장은 겨울이라 폭염 줄 실례 없음).
실패하면 예외를 밖으로 던지지 않고 '자료 없음'을 돌려준다(앱은 마지막 값 + 갱신 시각 표시).
"""
from __future__ import annotations

import datetime as dt
import logging
import re
import threading
from typing import Optional

import httpx

from .base import GU_LIST, KST, HeatWarning, HourlyForecast, OzoneForecast, OzoneSeries, Weather

log = logging.getLogger("app.live")

AIR = "https://apis.data.go.kr/B552584/ArpltnInforInqireSvc"
VILAGE = "https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0"
WRN = "https://apis.data.go.kr/1360000/WthrWrnInfoService"
SEOUL_NX, SEOUL_NY = 60, 127          # 기상청 격자: 서울특별시(중구 일대) — 동네예보 격자 엑셀 기준
TIMEOUT = httpx.Timeout(8.0)


def _get(url: str, params: dict) -> Optional[dict]:
    try:
        r = httpx.get(url, params=params, timeout=TIMEOUT)
        r.raise_for_status()
        return r.json()
    except Exception as e:  # 키·네트워크·형식 오류 — 키 값이 섞이지 않게 URL은 남기지 않는다
        log.warning("공공 API 호출 실패: %s (%s)", url.rsplit("/", 1)[-1], type(e).__name__)
        return None


def _items(js: Optional[dict]) -> list[dict]:
    try:
        items = js["response"]["body"]["items"]
        if isinstance(items, dict):
            items = items.get("item", [])
        return items or []
    except (TypeError, KeyError):
        return []


def _f(v) -> Optional[float]:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _parse_time(v) -> Optional[tuple[dt.date, int]]:
    """'2026-12-06 22:00' → (날짜, 라벨 22). 자정은 '2026-12-06 24:00'(그날 라벨 24)으로 온다."""
    m = re.match(r"(\d{4}-\d{2}-\d{2}) (\d{2}):00", str(v or ""))
    return (dt.date.fromisoformat(m.group(1)), int(m.group(2))) if m else None


def _o3(it: dict) -> Optional[float]:
    return None if it.get("o3Flag") else _f(it.get("o3Value"))


class LiveAirRealtime:
    """서울 25개 구 오존을 '시도별 실시간'(sidoName=서울) 한 번으로 받는다.

    - 응답에는 도로변 측정소(한강대로·공항대로 등)도 섞여 있다 → 구 이름과 같은 도시대기 측정소 25곳만 쓴다.
    - 시도별 조회는 측정소마다 최신 1시간값만 준다 → 오늘 값을 서버 메모리에 시간별로 쌓는다(발령·해제 판정에 필요).
    - 응답에 빠진 구는 그 구만 측정소별 조회(DAILY)로 보충한다. 서버를 낮에 켜서 앞 시간이 비어 있을 때도
      그 구만 하루 한 번 측정소별 조회로 채운다. 그래도 값이 없으면 '측정값 없음'.
    """

    STATIONS = {gu: gu for gu in GU_LIST}     # 구 → 도시대기 측정소 이름(2026-12-06 응답: 25곳 모두 구 이름과 같음)

    def __init__(self, key: str):
        self.key = key
        self._lock = threading.Lock()
        self._day: Optional[dt.date] = None
        self._labels: dict[str, dict[int, Optional[float]]] = {}
        self._backfilled: set[str] = set()
        self._last_seen: dict[str, tuple[dt.date, int, float]] = {}   # 구 → 마지막 측정(전날 포함, 화면 표시용)
        self.last_calls: dict[str, int] = {}   # 마지막 갱신에서 부른 횟수(확인·테스트용)

    def _station_daily(self, gu: str) -> Optional[list[dict]]:
        js = _get(f"{AIR}/getMsrstnAcctoRltmMesureDnsty", {
            "serviceKey": self.key, "returnType": "json", "numOfRows": 30, "pageNo": 1,
            "stationName": self.STATIONS[gu], "dataTerm": "DAILY", "ver": "1.3"})
        return None if js is None else _items(js)

    def _merge(self, gu: str, it: dict, today: dt.date, keep: bool = False) -> bool:
        """keep=True(앞 시간 채우기)면 이미 받은 시간은 덮어쓰지 않는다."""
        t = _parse_time(it.get("dataTime"))
        if not t:
            return False
        v = _o3(it)
        if v is not None and (gu not in self._last_seen or t[:2] >= self._last_seen[gu][:2]):
            self._last_seen[gu] = (t[0], t[1], v)
        if t[0] != today:
            return False
        got = self._labels.setdefault(gu, {})
        if not (keep and t[1] in got):
            got[t[1]] = _o3(it)
        return True

    def _has_gap(self, gu: str) -> bool:
        got = self._labels.get(gu, {})
        return bool(got) and any(h not in got for h in range(1, max(got) + 1))

    def ozone_all(self, now: dt.datetime) -> dict[str, OzoneSeries]:
        today = now.date()
        with self._lock:
            if self._day != today:                     # 날이 바뀌면 새로 쌓는다
                self._day, self._labels, self._backfilled = today, {}, set()
            calls = {"sido": 1, "station": 0}
            js = _get(f"{AIR}/getCtprvnRltmMesureDnsty", {
                "serviceKey": self.key, "returnType": "json", "numOfRows": 100, "pageNo": 1,
                "sidoName": "서울", "ver": "1.3"})
            by_station = {v: k for k, v in self.STATIONS.items()}
            seen: set[str] = set()
            for it in _items(js):
                gu = by_station.get(str(it.get("stationName", "")))
                if gu is None or it.get("mangName") not in (None, "도시대기"):
                    continue                               # 도로변·교외 측정소 제외
                seen.add(gu)                               # 자정 직후엔 전날 24시 값이 온다: 응답에 있으면 '빠진 구'가 아님
                self._merge(gu, it, today)
            for gu in GU_LIST:
                missing = gu not in seen
                gap = gu not in self._backfilled and (missing or self._has_gap(gu))
                if missing or gap:
                    items = self._station_daily(gu)
                    calls["station"] += 1
                    if items is not None:
                        self._backfilled.add(gu)
                        for it in items:
                            self._merge(gu, it, today, keep=True)
            self.last_calls = calls
            return {gu: OzoneSeries(gu, f"{self.STATIONS[gu]} 도시대기측정소", today,
                                    dict(self._labels.get(gu, {})), provisional=True, fallback=self._last_seen.get(gu)) for gu in GU_LIST}

    def ozone_today(self, gu: str, now: dt.datetime) -> OzoneSeries:
        return self.ozone_all(now)[gu]


class LiveAirForecast:
    def __init__(self, key: str):
        self.key = key

    def ozone_tomorrow(self, now: dt.datetime) -> OzoneForecast:
        tomorrow = (now + dt.timedelta(days=1)).date().isoformat()
        js = _get(f"{AIR}/getMinuDustFrcstDspth", {
            "serviceKey": self.key, "returnType": "json", "numOfRows": 100, "pageNo": 1,
            # 실제 응답 확인: 'InformCode'(대문자)는 무시되고 PM10·PM25 예보가 섞여 온다 → 소문자 + 코드 다시 거름
            "searchDate": now.date().isoformat(), "informCode": "O3"})
        best = None
        for it in _items(js):
            if it.get("informCode") != "O3" or it.get("informData") != tomorrow:
                continue
            m = re.search(r"서울\s*:\s*(좋음|보통|나쁨|매우나쁨)", str(it.get("informGrade", "")))
            if m and (best is None or str(it.get("dataTime")) > str(best[1])):
                best = (m.group(1), it.get("dataTime"))
        if best is None:
            return OzoneForecast(None, None, "오존 예보 없음")
        return OzoneForecast(best[0], str(best[1]), "에어코리아 대기질 예보")


def _base(now: dt.datetime, slots: list[int], lag_min: int) -> tuple[str, str]:
    t = now - dt.timedelta(minutes=lag_min)
    cand = [h for h in slots if h <= t.hour]
    if not cand:
        t -= dt.timedelta(days=1)
        cand = [max(slots)]
    return t.strftime("%Y%m%d"), f"{max(cand):02d}00"


class LiveKmaShortForecast:
    def __init__(self, key: str):
        self.key = key

    def tomorrow_hourly(self, now: dt.datetime) -> HourlyForecast:
        bd, bt = _base(now, [2, 5, 8, 11, 14, 17, 20, 23], 10)
        js = _get(f"{VILAGE}/getVilageFcst", {
            "serviceKey": self.key, "pageNo": 1, "numOfRows": 1500, "dataType": "JSON",  # 실제 totalCount 약 1,016
            "base_date": bd, "base_time": bt, "nx": SEOUL_NX, "ny": SEOUL_NY})
        tomorrow = (now + dt.timedelta(days=1)).strftime("%Y%m%d")
        ta: dict[int, float] = {}
        rh: dict[int, float] = {}
        for it in _items(js):
            if it.get("fcstDate") != tomorrow:
                continue
            h = int(str(it.get("fcstTime", "0000"))[:2])
            if it.get("category") == "TMP":
                ta[h] = _f(it.get("fcstValue"))
            elif it.get("category") == "REH":
                rh[h] = _f(it.get("fcstValue"))
        hours = {h: (ta.get(h), rh.get(h)) for h in range(10, 19) if h in ta}
        return HourlyForecast(hours, f"{bd} {bt} 발표", "기상청 단기예보")

    def current_weather(self, now: dt.datetime) -> Weather:
        bd, bt = _base(now, list(range(24)), 40)
        js = _get(f"{VILAGE}/getUltraSrtNcst", {
            "serviceKey": self.key, "pageNo": 1, "numOfRows": 20, "dataType": "JSON",
            "base_date": bd, "base_time": bt, "nx": SEOUL_NX, "ny": SEOUL_NY})
        v = {it.get("category"): _f(it.get("obsrValue")) for it in _items(js)}
        return Weather(v.get("T1H"), v.get("REH"), int(bt[:2]) if v else None)


class LiveKmaWarning:
    def __init__(self, key: str):
        self.key = key

    def heat_warning(self, now: dt.datetime) -> HeatWarning:
        js = _get(f"{WRN}/getPwnStatus", {"serviceKey": self.key, "pageNo": 1, "numOfRows": 10, "dataType": "JSON"})
        items = _items(js)
        if js is None:
            return HeatWarning(False, "기상청 특보(받지 못함)", known=False)
        # t6 = 발효 중인 특보, 줄마다 "o 풍랑주의보 : 동해전해상, ..." (\r\n 구분, 2026-12-06 실제 응답). t7 = 예비특보라 안 씀
        lines = [ln.strip() for it in items for ln in str(it.get("t6", "")).splitlines()]
        kinds = {m.group(1) for ln in lines if (m := re.match(r"o\s*폭염(주의보|경보)\s*:", ln)) and "서울" in ln.split(":", 1)[1]}
        level = "경보" if "경보" in kinds else "주의보" if kinds else None
        return HeatWarning(bool(kinds), "기상청 특보", level=level)
