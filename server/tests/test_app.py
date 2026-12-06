"""앱 서버 테스트: 상태 4가지, 발령 제한, 해제, 전날 알림 조건, 가까운 쉼터, 위치 로그 미기록.
실행: cd server && .venv/bin/pytest -q   (가까운 쉼터·API 테스트는 server/data/ 표가 있어야 함)
"""
import datetime as dt
import json
import logging
import os
import tempfile

import pytest

os.environ.setdefault("APP_STATE_DIR", tempfile.mkdtemp())
os.environ["APP_DATA_MODE"] = "demo"
os.environ["APP_SEND_PUSH"] = "0"

from app.adapters.base import HourlyForecast, OzoneForecast  # noqa: E402
from app.core import alerts, forecast  # noqa: E402
from app.core.status import classify, ozone_grade_word  # noqa: E402
from app.settings import DATA_DIR, settings  # noqa: E402

RULES = settings.rules
D = dt.date(2024, 6, 14)
HAS_DATA = (DATA_DIR / "nearest_walk.npz").exists() and (DATA_DIR / "demo" / "2024-06-14.json").exists()


# ---------- 상태 4가지 ----------
@pytest.mark.parametrize("o3,warn,expect", [
    (0.050, False, "safe"), (0.050, True, "heat"), (0.091, False, "blind"), (0.120, True, "compound"),
    (0.0909, False, "safe"), (None, False, "unknown"), (0.09099999999, False, "blind"),
])
def test_classify(o3, warn, expect):
    assert classify(o3, warn, 0.091) == expect


def test_grade_words():
    assert [ozone_grade_word(v) for v in (0.02, 0.09, 0.091, 0.151)] == ["좋음", "보통", "나쁨", "매우나쁨"]


# ---------- 발령·해제 ----------
def seq(**kv):
    return {int(k[1:]): v for k, v in kv.items()}


def test_issue_and_release_once():
    ev = alerts.scan("강서구", D, seq(h10=0.05, h13=0.10, h14=0.11, h15=0.10, h17=0.08, h18=0.07), False, RULES)
    assert [(e.kind, e.label) for e in ev] == [("issue", 13), ("release", 17)]


def test_no_issue_outside_work_hours():
    ev = alerts.scan("강서구", D, seq(h8=0.12, h9=0.12, h19=0.12, h20=0.12), False, RULES)
    assert ev == []


def test_daily_cap_two():
    labels = seq(h10=0.1, h11=0.05, h12=0.1, h13=0.05, h14=0.1, h15=0.05, h16=0.1)
    ev = alerts.scan("강서구", D, labels, False, RULES)
    assert sum(e.kind == "issue" for e in ev) == 2
    assert [e.kind for e in ev] == ["issue", "release", "issue", "release"]   # 세 번째 구간은 알림 없음


def test_missing_value_holds_release():
    ev = alerts.scan("강서구", D, seq(h13=0.1, h14=None, h15=0.05), False, RULES)
    assert [(e.kind, e.label) for e in ev] == [("issue", 13), ("release", 15)]


def test_release_after_work_hours_not_missed():
    ev = alerts.scan("강서구", D, seq(h17=0.1, h18=0.1, h19=0.1, h20=0.06), False, RULES)
    assert [(e.kind, e.label) for e in ev] == [("issue", 17), ("release", 20)]


def test_ids_stable_no_duplicate():
    a = alerts.scan("강서구", D, seq(h13=0.1, h14=0.1), False, RULES)
    b = alerts.scan("강서구", D, seq(h13=0.1, h14=0.1, h15=0.12), False, RULES)
    assert [e.id for e in a] == [e.id for e in b] and len(b) == 1


def test_compound_also_issues():
    ev = alerts.scan("강서구", D, seq(h13=0.1), True, RULES)
    assert ev[0].state == "compound"


# ---------- 전날 알림 ----------
def wx(ta, rh=50):
    return HourlyForecast({h: (ta, rh) for h in range(10, 19)}, "t", "")


@pytest.mark.parametrize("grade,ta,expect", [
    ("나쁨", 28, "possible"), ("매우나쁨", 28, "possible"), ("나쁨", 36, "not_expected"),
    ("보통", 28, "not_expected"), (None, 28, "no_forecast"),
])
def test_forecast_rule(grade, ta, expect):
    r = forecast.judge(OzoneForecast(grade, "t", ""), wx(ta), RULES)
    assert r.status == expect
    if expect == "possible":
        assert r.message == "내일 오존 사각지대 가능(서울 권역)" and "에어코리아" in r.source


def test_forecast_weather_missing():
    r = forecast.judge(OzoneForecast("나쁨", "t", ""), HourlyForecast({}, None, ""), RULES)
    assert r.status == "weather_missing"


# ---------- 가까운 쉼터·API ----------
needs_data = pytest.mark.skipif(not HAS_DATA, reason="server/data 표 없음(build_shelter_table.py 먼저)")


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


@needs_data
def test_nearest_city_hall(client):
    r = client.post("/v1/shelters/nearest", json={"lat": 37.5663, "lon": 126.9779, "mode": "walk"}).json()
    d = [i["distance_m"] for i in r["items"]]
    assert len(d) == 5 and d == sorted(d) and d[0] < 1500
    assert r["items"][0]["minutes"] == max(1, round(d[0] / 80))


@needs_data
def test_nearest_modes(client):
    car = client.post("/v1/shelters/nearest", json={"lat": 37.5663, "lon": 126.9779, "mode": "car"}).json()
    moto = client.post("/v1/shelters/nearest", json={"lat": 37.5663, "lon": 126.9779, "mode": "moto"}).json()
    assert car["items"][0]["provisional"] is True and car["items"][0]["minutes"] is not None
    assert all(i["minutes"] is None for i in moto["items"])          # 출처 없는 속도는 시간 표시 안 함


@needs_data
def test_indoor_filter(client):
    r = client.post("/v1/shelters/nearest", json={"lat": 37.5663, "lon": 126.9779, "mode": "walk", "indoor_only": True}).json()
    assert r["items"] and all(i["indoor"] == "실내" for i in r["items"])


@needs_data
def test_status_all_gu(client):
    r = client.get("/v1/status").json()
    assert len(r["items"]) == 25 and r["notice"] and r["demo_label"] == "과거 자료 재생 · 2024-06-14"


@needs_data
def test_coordinates_not_logged(client, caplog, tmp_path):
    caplog.set_level(logging.DEBUG)
    client.post("/v1/shelters/nearest", json={"lat": 37.561234, "lon": 126.981234, "mode": "walk"})
    client.post("/v1/devices", json={"device_id": "testdevice01", "gu": "중구", "share_location": True,
                                     "lat": 37.561234, "lon": 126.981234})
    assert "37.561234" not in caplog.text and "126.981234" not in caplog.text
    from app.main import svc
    saved = svc.devices.path.read_text(encoding="utf-8")
    assert "37.56" not in saved and "w" not in json.loads(saved)["testdevice01"].get("cell", "")


@needs_data
def test_privacy_filter_scrubs():
    from app.main import PrivacyFilter
    rec = logging.LogRecord("x", logging.INFO, "", 0, "GET /x?lat=37.5 lon=127.0", (), None)
    PrivacyFilter().filter(rec)
    assert "37.5" not in rec.getMessage()


@needs_data
def test_demo_flow(client):
    from app.main import svc
    svc.clock.start_play()
    svc.clock._t0 -= svc.clock.hold + svc.clock.sph * 4.5      # 09:30 + 4.5h = 14:00
    ev = client.post("/v1/events", json={"gu": "강서구"}).json()["items"]
    assert [e["kind"] for e in ev] == ["issue"]
    svc.clock._t0 -= svc.clock.sph * 3.2                        # 17:12
    ev = client.post("/v1/events", json={"gu": "강서구"}).json()["items"]
    assert [e["kind"] for e in ev] == ["issue", "release"]
    svc.clock.stop()


@needs_data
def test_demo_seek(client):
    r = client.post("/v1/demo/seek", json={"time": "14:00"}).json()
    assert r["demo"]["running"] and r["now"].startswith("2024-06-14T14:00")
    assert client.post("/v1/demo/seek", json={"time": "23:00"}).status_code == 422
    client.post("/v1/demo/stop")
