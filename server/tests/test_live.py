"""실서비스 어댑터: 2026-12-06 실제 응답 형식(값만 줄임)으로 해석을 확인한다. 네트워크·키 없이 돈다."""
import datetime as dt

import pytest

from app.adapters import live
from app.adapters.base import GU_LIST, KST

NOW = dt.datetime(2026, 12, 6, 22, 31, tzinfo=KST)


def wrap(items, code="00"):
    return {"response": {"header": {"resultCode": code, "resultMsg": "NORMAL_CODE"},
                         "body": {"totalCount": len(items), "items": items, "pageNo": 1, "numOfRows": 100}}}


@pytest.fixture
def fake(monkeypatch):
    calls = []

    def install(js):
        def _get(url, params):
            calls.append((url.rsplit("/", 1)[-1], params))
            return js
        monkeypatch.setattr(live, "_get", _get)
        return calls
    return install


class FakeAir:
    """시도별·측정소별 응답을 나눠 돌려주는 가짜 _get. 부른 횟수를 센다."""

    def __init__(self, sido_items, station_items=None):
        self.sido_items, self.station_items = sido_items, station_items or {}
        self.calls = []

    def __call__(self, url, params):
        op = url.rsplit("/", 1)[-1]
        self.calls.append((op, params.get("stationName") or params.get("sidoName")))
        if op == "getCtprvnRltmMesureDnsty":
            return wrap(self.sido_items)
        if op == "getMsrstnAcctoRltmMesureDnsty":
            return wrap(self.station_items.get(params["stationName"], []))
        return wrap([])                                   # 예보·특보 등 이 테스트와 무관한 호출


def sido(hh, values, road=True):
    """2026-12-06 실제 응답처럼 구 측정소 + 도로변 측정소를 섞어 만든다."""
    out = [{"stationName": gu, "mangName": "도시대기", "sidoName": "서울", "dataTime": f"2026-12-06 {hh:02d}:00",
            "o3Value": f"{v:.3f}", "o3Flag": None} for gu, v in values.items()]
    if road:
        out += [{"stationName": "공항대로", "mangName": "도로변대기", "dataTime": f"2026-12-06 {hh:02d}:00", "o3Value": "0.200", "o3Flag": None},
                {"stationName": "한강대로", "mangName": "도로변대기", "dataTime": f"2026-12-06 {hh:02d}:00", "o3Value": "0.200", "o3Flag": None}]
    return out


def full_day(hh_to, v=0.030):
    return {gu: [{"dataTime": f"2026-12-06 {h:02d}:00", "o3Value": f"{v:.3f}", "o3Flag": None} for h in range(hh_to, 0, -1)]
            for gu in GU_LIST}


def test_sido_once_excludes_roadside_and_backfills_history_once(monkeypatch):
    vals = {gu: 0.030 for gu in GU_LIST}
    fa = FakeAir(sido(22, vals), full_day(22, 0.020))
    monkeypatch.setattr(live, "_get", fa)
    a = live.LiveAirRealtime("k")
    out = a.ozone_all(NOW)
    assert len(out) == 25 and set(out) == set(GU_LIST)
    assert out["강서구"].labels[22] == 0.030                 # 도로변 '공항대로' 0.200은 섞이지 않음
    assert out["강서구"].labels[21] == 0.020                 # 앞 시간은 측정소별 조회로 한 번 채움
    assert a.last_calls == {"sido": 1, "station": 25}       # 서버 첫 실행(낮)만 구마다 한 번
    # 다음 갱신: 시도별 한 번뿐
    fa.sido_items = sido(23, {gu: 0.040 for gu in GU_LIST})
    out = a.ozone_all(NOW.replace(hour=23, minute=20))
    assert a.last_calls == {"sido": 1, "station": 0}
    assert out["강서구"].latest() == (23, 0.040) and out["강서구"].labels[21] == 0.020


def test_hours_accumulate_from_midnight_without_station_calls(monkeypatch):
    fa = FakeAir(sido(1, {gu: 0.010 for gu in GU_LIST}))
    monkeypatch.setattr(live, "_get", fa)
    a = live.LiveAirRealtime("k")
    a.ozone_all(NOW.replace(hour=1, minute=20))
    fa.sido_items = sido(2, {gu: 0.012 for gu in GU_LIST})
    out = a.ozone_all(NOW.replace(hour=2, minute=20))
    assert out["중구"].labels == {1: 0.010, 2: 0.012}
    assert all(op == "getCtprvnRltmMesureDnsty" for op, _ in fa.calls)


def test_just_after_midnight_no_station_calls(monkeypatch):
    # 00:13 실제: 시도별 응답은 '2026-12-06 24:00'(전날 라벨 24) → 오늘 값은 없지만 측정소별 25번을 부르면 안 됨
    fa = FakeAir(sido(24, {gu: 0.030 for gu in GU_LIST}))
    monkeypatch.setattr(live, "_get", fa)
    a = live.LiveAirRealtime("k")
    out = a.ozone_all(dt.datetime(2026, 12, 7, 0, 13, tzinfo=KST))
    assert a.last_calls == {"sido": 1, "station": 0}
    assert out["강서구"].latest() == (None, None)


def test_missing_gu_backfilled_by_station_then_unknown(monkeypatch):
    vals = {gu: 0.030 for gu in GU_LIST if gu not in ("강서구", "중랑구")}
    station = {"강서구": [{"dataTime": "2026-12-06 22:00", "o3Value": "0.031", "o3Flag": None}],
               "중랑구": []}                               # 중랑구는 측정소별 조회도 비어 있음
    fa = FakeAir(sido(22, vals, road=False), station)
    monkeypatch.setattr(live, "_get", fa)
    a = live.LiveAirRealtime("k")
    a._backfilled = set(GU_LIST)                          # (앞 시간 채우기는 끝난 상태로 가정)
    a._day = NOW.date()
    out = a.ozone_all(NOW)
    assert out["강서구"].latest() == (22, 0.031)
    assert out["중랑구"].latest() == (None, None)
    assert sorted(st for op, st in fa.calls if op == "getMsrstnAcctoRltmMesureDnsty") == ["강서구", "중랑구"]


def test_flagged_value_is_missing(monkeypatch):
    items = sido(22, {gu: 0.030 for gu in GU_LIST}, road=False)
    items[0].update(o3Value="-", o3Flag="통신장애")
    monkeypatch.setattr(live, "_get", FakeAir(items, full_day(22)))
    out = live.LiveAirRealtime("k").ozone_all(NOW)
    assert out[items[0]["stationName"]].labels[22] is None


def test_sido_failure_falls_back_to_station(monkeypatch):
    calls = []

    def _get(url, params):
        op = url.rsplit("/", 1)[-1]
        calls.append(op)
        if op == "getCtprvnRltmMesureDnsty":
            return None                                   # 시도별 조회 실패
        return wrap([{"dataTime": "2026-12-06 22:00", "o3Value": "0.025", "o3Flag": None}])
    monkeypatch.setattr(live, "_get", _get)
    out = live.LiveAirRealtime("k").ozone_all(NOW)
    assert out["강남구"].latest() == (22, 0.025) and calls.count("getMsrstnAcctoRltmMesureDnsty") == 25


def test_service_status_and_home_share_one_cache(monkeypatch):
    from app.core import service as S
    from app.settings import Settings
    fa = FakeAir(sido(22, {gu: 0.030 for gu in GU_LIST}), full_day(22))
    monkeypatch.setattr(live, "_get", fa)
    monkeypatch.setenv("APP_DATA_MODE", "live")
    svc = S.Service(Settings())
    svc.clock = type("C", (), {"now": staticmethod(lambda: NOW)})()
    svc.wrn = type("W", (), {"heat_warning": staticmethod(lambda now: live.HeatWarning(False, "x"))})()
    svc.kma = type("K", (), {"current_weather": staticmethod(lambda now: live.Weather(12.0, 67.0, 21)),
                             "tomorrow_hourly": staticmethod(lambda now: live.HourlyForecast({}, None, "x"))})()
    svc.status()                                          # 지도(25개 구)
    svc.status("강서구")                                   # 홈(내 구)
    svc.events("강서구")                                   # 알림 판정
    assert [op for op, _ in fa.calls].count("getCtprvnRltmMesureDnsty") == 1
    assert svc.status("중구")["items"][0]["ozone"]["ppm"] == 0.030


def test_missing_measurement_label():
    from app.core.status import STATE_LABEL
    assert STATE_LABEL["unknown"] == "측정값 없음"


def test_ozone_forecast_lowercase_param_and_code_filter(fake):
    # 대문자 파라미터를 쓰면 실제로 PM10 예보가 섞여 온다 → 코드가 O3가 아니면 오존으로 읽지 않아야 함
    calls = fake(wrap([
        {"informCode": "PM10", "informData": "2026-12-07", "dataTime": "2026-12-06 17시 발표", "informGrade": "서울 : 나쁨,제주 : 좋음"},
    ]))
    f = live.LiveAirForecast("k").ozone_tomorrow(NOW)
    assert f.grade is None
    assert calls[0][1]["informCode"] == "O3" and "InformCode" not in calls[0][1]


def test_ozone_forecast_picks_latest_seoul(fake):
    fake(wrap([
        {"informCode": "O3", "informData": "2026-12-07", "dataTime": "2026-12-06 11시 발표", "informGrade": "서울 : 보통,인천 : 보통"},
        {"informCode": "O3", "informData": "2026-12-07", "dataTime": "2026-12-06 17시 발표", "informGrade": "서울 : 나쁨,인천 : 보통"},
    ]))
    f = live.LiveAirForecast("k").ozone_tomorrow(NOW)
    assert f.grade == "나쁨"


def test_ozone_forecast_empty_in_winter(fake):
    fake(wrap([]))  # 2026-12-06 실제: informCode=O3 → 0건
    assert live.LiveAirForecast("k").ozone_tomorrow(NOW).grade is None


def test_kma_short_and_ncst(fake):
    fake(wrap([
        {"category": "TMP", "fcstDate": "20261207", "fcstTime": "1400", "fcstValue": "12"},
        {"category": "REH", "fcstDate": "20261207", "fcstTime": "1400", "fcstValue": "55"},
        {"category": "TMP", "fcstDate": "20261206", "fcstTime": "2300", "fcstValue": "9"},
    ]))
    h = live.LiveKmaShortForecast("k").tomorrow_hourly(NOW)
    assert h.hours == {14: (12.0, 55.0)}
    fake(wrap([{"category": "T1H", "obsrValue": "12"}, {"category": "REH", "obsrValue": "67"}, {"category": "PTY", "obsrValue": "0"}]))
    w = live.LiveKmaShortForecast("k").current_weather(NOW)
    assert (w.ta, w.rh) == (12.0, 67.0)


@pytest.mark.parametrize("t6,active", [
    ("o 강풍주의보 : 울릉도.독도\r\no 풍랑주의보 : 동해전해상, 남해동부앞바다(부산앞바다)", False),  # 2026-12-06 실제
    ("o 폭염주의보 : 서울(서울동남권, 서울동북권), 경기도(광명)\r\no 건조주의보 : 강원도", True),
    ("o 폭염경보 : 경기도(가평)\r\no 건조주의보 : 서울(서울서남권)", False),  # 서울은 다른 특보
    ("o 없음", False),
])
def test_heat_warning_lines(fake, t6, active):
    fake(wrap([{"t6": t6, "t7": "o 없음", "other": "o 없음", "tmFc": 202612061500}]))
    w = live.LiveKmaWarning("k").heat_warning(NOW)
    assert w.active is active and w.known


def test_heat_warning_unreachable(fake):
    fake(None)
    assert live.LiveKmaWarning("k").heat_warning(NOW).known is False
