"""실서비스 어댑터: 2026-12-06 실제 응답 형식(값만 줄임)으로 해석을 확인한다. 네트워크·키 없이 돈다."""
import datetime as dt

import pytest

from app.adapters import live
from app.adapters.base import KST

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


def test_realtime_ozone_series(fake):
    fake(wrap([
        {"dataTime": "2026-12-06 22:00", "o3Value": "0.030", "o3Flag": None, "mangName": "도시대기"},
        {"dataTime": "2026-12-06 21:00", "o3Value": "-", "o3Flag": "통신장애"},
        {"dataTime": "2026-12-05 23:00", "o3Value": "0.020", "o3Flag": None},
    ]))
    s = live.LiveAirRealtime("k").ozone_today("강서구", NOW)
    assert s.labels == {22: 0.030, 21: None}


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
