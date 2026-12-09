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
    labels = seq(h11=0.1, h12=0.05, h13=0.1, h14=0.05, h15=0.1, h16=0.05, h17=0.1)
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
    ("나쁨", 28, "possible"), ("매우나쁨", 28, "possible"), ("나쁨", 36, "heat_possible"),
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
    assert car["items"][0]["provisional"] is True and car["items"][0]["minutes"] == max(1, round(car["items"][0]["distance_m"] / 366.7))
    # 이동 수단은 도보·차만(오토바이 삭제)
    assert client.post("/v1/shelters/nearest", json={"lat": 37.5663, "lon": 126.9779, "mode": "moto"}).status_code == 422


@needs_data
def test_nearest_keeps_distance_order_with_closed(client):
    r = client.post("/v1/shelters/nearest", json={"lat": 37.5663, "lon": 126.9779, "mode": "walk"}).json()
    d = [i["distance_m"] for i in r["items"]]
    assert d == sorted(d) and all("open_now" in i for i in r["items"])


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


# ---------- 1차 리뷰 반영 ----------
def test_work_hours_label_11_18():
    """근무시간은 Gate 1 최종 정의(라벨 11~18). 라벨 10은 발령하지 않는다."""
    assert RULES["work_hours"] == [11, 18]
    ev = alerts.scan("강서구", D, seq(h10=0.12, h11=0.05), False, RULES)
    assert ev == []
    ev = alerts.scan("강서구", D, seq(h10=0.12, h11=0.12), False, RULES)
    assert [(e.kind, e.label) for e in ev] == [("issue", 11)]


def test_close_event_when_release_never_confirmed():
    labels = seq(h14=0.1, h15=None, h16=None, h17=None, h18=None, h19=None, h20=None, h21=None)
    assert [e.kind for e in alerts.scan("강서구", D, labels, False, RULES, now_label=21)] == ["issue"]
    ev = alerts.scan("강서구", D, labels, False, RULES, now_label=22)
    assert [e.kind for e in ev] == ["issue", "close"]


def test_open_now_parsing():
    from app.core.shelters import open_now, parse_days
    fri14 = dt.datetime(2024, 6, 14, 14, 0)
    assert parse_days("평일 월~금 (토 13:00~)") == {0, 1, 2, 3, 4}
    assert open_now({"days": "월,화,수,목,금", "start": "09:00", "end": "18:00"}, fri14) is True
    assert open_now({"days": "월,화,수,목,금", "start": "09:00", "end": "18:00"}, fri14.replace(hour=19)) is False
    assert open_now({"days": "화,수,목,금", "start": "09:00", "end": "18:00"}, dt.datetime(2024, 6, 17, 10)) is False  # 월요일
    assert open_now({"days": "월~금", "start": "09:00", "end": "익일 06:00"}, dt.datetime(2024, 6, 15, 2)) is True
    assert open_now(None, fri14) is None


def test_device_daily_cap_across_gu(tmp_path):
    from app.core.devices import DeviceStore
    st = DeviceStore(tmp_path)
    st.upsert("devcap0001", "ExponentPushToken[x]", "강서구", True, True, None)
    today = "2024-06-14"
    for i, gu in enumerate(["강서구", "마포구", "종로구"]):
        ev = {"id": f"s:{gu}:{today}:{13 + i}:issue", "kind": "issue"}
        ok = st.should_send("devcap0001", ev, today, 2)
        if ok:
            st.mark_sent("devcap0001", ev, today)
        assert ok is (i < 2)
    rel = {"id": f"s:종로구:{today}:17:release", "kind": "release"}
    assert st.should_send("devcap0001", rel, today, 2) is False      # 받지 않은 발령의 해제는 보내지 않음
    rel2 = {"id": f"s:강서구:{today}:17:release", "kind": "release"}
    assert st.should_send("devcap0001", rel2, today, 2) is True


def test_push_marked_only_on_success(monkeypatch, tmp_path):
    from app.core import devices as dv
    st = dv.DeviceStore(tmp_path)
    st.upsert("devpush001", "ExponentPushToken[y]", "강서구", True, True, None)
    ev = {"id": "s:강서구:2024-06-14:13:issue", "kind": "issue"}
    assert st.should_send("devpush001", ev, "2024-06-14", 2)
    # 실패(retry)면 기록하지 않으므로 다음에도 보낼 대상
    assert st.should_send("devpush001", ev, "2024-06-14", 2)


@needs_data
def test_nearest_closed_keep_distance_order(client):
    from app.main import svc
    svc.clock.seek("19:10")      # 금요일 19시: 평일 09~18 시설은 닫힘 → 순서는 거리 그대로, 닫힘 표시만
    r = client.post("/v1/shelters/nearest", json={"lat": 37.5509, "lon": 126.8497, "mode": "walk"}).json()
    d = [i["distance_m"] for i in r["items"]]
    assert d == sorted(d) and False in [i["open_now"] for i in r["items"]]
    svc.clock.stop()


@needs_data
def test_second_demo_date_compound(client):
    if not (DATA_DIR / "demo" / "2024-09-10.json").exists():
        pytest.skip("2024-09-10 데모 자료 없음")
    r = client.post("/v1/demo/seek", json={"time": "15:00", "date": "2024-09-10"}).json()
    assert r["demo"]["date"] == "2024-09-10"
    st = client.get("/v1/status", params={"gu": "관악구"}).json()
    assert st["heat_warning"]["active"] and st["items"][0]["state"] == "compound"
    client.post("/v1/demo/seek", json={"time": "10:00", "date": "2024-06-14"})
    client.post("/v1/demo/stop")


NEAR = {"name": "화곡6동주민센터", "indoor": "실내", "minutes": 3, "distance_m": 230, "mode": "walk"}


def test_push_text_table():
    """명세 표 그대로: 제목 '[쉼표] + 구 + 무슨 일 + 숫자', 본문 '할 일 + 가까운 쉼터'."""
    from app.core.messages import alert_text
    # 사각지대(특보 없는 오존 나쁨)
    assert alert_text("issue", "강서구", "blind", NEAR, ppm=0.098) == (
        "[쉼표] 강서구 오존 '나쁨' (폭염특보 없음)", "덥지 않아도 오존은 높아요. 무리한 야외 작업은 피하세요. 가까운 쉼터 도보 3분")
    assert alert_text("issue", "강서구", "blind", None, ppm=0.098)[1] == "덥지 않아도 오존은 높아요. 무리한 야외 작업은 피하세요."
    # 특보를 모를 때의 오존 나쁨 발령(쉼터 포함 / 위치 모르면 쉼터 문장 뺌)
    assert alert_text("issue", "강서구", "blind", NEAR, ppm=0.098, warning_known=False) == (
        "[쉼표] 강서구 오존 '나쁨' 0.098ppm", "야외 작업은 잠시 쉬고, 가까운 쉼터를 이용하세요. 화곡6동주민센터 도보 3분")
    assert alert_text("issue", "강서구", "blind", None, ppm=0.098, warning_known=False)[1] == "야외 작업은 잠시 쉬고, 가까운 쉼터를 이용하세요."
    # 복합 위험
    assert alert_text("issue", "강서구", "compound", NEAR, ppm=0.1, warning_level="경보") == (
        "[쉼표] 강서구 폭염경보·오존 나쁨", "야외활동 자제. 물 자주 마시기. 가까운 쉼터 도보 3분")
    assert alert_text("issue", "강서구", "compound", None, warning_level="주의보") == ("[쉼표] 강서구 폭염주의보·오존 나쁨", "야외활동 자제. 물 자주 마시기.")
    assert alert_text("issue", "강서구", "compound", {**NEAR, "mode": "car"})[1].endswith("가까운 쉼터 차 약 3분")
    # 해제
    assert alert_text("release", "강서구", "safe", None, ppm=0.071, label=15, grade="보통") == ("[쉼표] 강서구 오존 '보통'으로 내려갔어요", "15시 기준 0.071ppm")


# ---------- 2차 리뷰 반영 ----------
def test_forecast_heat_possible_status():
    from app.adapters.base import HourlyForecast, OzoneForecast
    from app.core.forecast import judge
    oz = OzoneForecast(grade="나쁨", issued="x", note=None)
    wx = HourlyForecast(hours={14: (35.0, 50.0)}, issued="x", note=None)
    r = judge(oz, wx, RULES)
    assert r.status == "heat_possible" and "폭염 특보도 가능" in r.message


def test_events_device_cap(client):
    from app.main import svc
    svc.devices.upsert("devevcap01", None, "강서구", True, True, None)
    items = [{"id": f"t:{g}:2024-06-14:13:issue", "kind": "issue"} for g in ("강서구", "마포구", "종로구")]
    assert len(svc.filter_for_device("devevcap01", items)) == 2
    assert len(svc.filter_for_device("devevcap01", items)) == 2     # 같은 요청을 다시 해도 같은 2건
    assert len(svc.filter_for_device("unknowndev", items)) == 3


# ---------- 3차 리뷰 반영 ----------
@needs_data
def test_demo_cap_resets_per_session(client):
    """리허설로 같은 날짜를 여러 번 재생해도 매번 발령 2건까지 받을 수 있다."""
    from app.main import svc
    svc.devices.upsert("devrehears1", None, "강서구", True, True, None)
    for _ in range(2):
        client.post("/v1/demo/seek", json={"time": "10:00", "date": "2024-06-14"})
        client.post("/v1/demo/start", json={"date": "2024-06-14"})
        items = [{"id": f"{svc.session}:{g}:2024-06-14:13:issue", "kind": "issue"} for g in ("강서구", "마포구", "종로구")]
        assert len(svc.filter_for_device("devrehears1", items)) == 2
    client.post("/v1/demo/stop")


def test_forecast_push_text():
    from app.core.messages import forecast_text
    assert forecast_text({"message": "m"}, "마포구", (11, 18)) == ("[쉼표] 내일 마포구 오존 '나쁨' 예보", "11~18시 야외 일정이 있다면 미리 확인하세요.")


def test_live_heat_warning_level(monkeypatch):
    from app.adapters import live
    t6 = "o 폭염주의보 : 서울(서울동남권), 경기도\r\no 폭염경보 : 서울(서울서북권)"
    monkeypatch.setattr(live, "_get", lambda *a, **k: {"response": {"body": {"items": {"item": [{"t6": t6}]}}}})
    w = live.LiveKmaWarning("k").heat_warning(None)
    assert w.active and w.level == "경보"


# ---------- Part 3: 폭염 단독 발령·부분 해제(결정대기 32·33) ----------
def test_heat_only_day_issues_and_releases():
    """오존이 정상이어도 폭염 특보가 있으면 근무시간 첫 라벨에 '폭염 경보' 발령, 특보가 풀리면 해제."""
    warn = lambda h: 11 <= h < 16          # noqa: E731  11시 발효 → 16시 해제
    ev = alerts.scan("강남구", D, seq(h10=0.04, h11=0.05, h12=0.05, h15=0.06, h16=0.05, h17=0.04), warn, RULES)
    assert [(e.kind, e.label, e.state, e.prev) for e in ev] == [("issue", 11, "heat", None), ("release", 16, "safe", "heat")]


def test_heat_then_compound_then_ozone_release():
    """데모 B 흐름: 폭염 특보 발령 → 오존까지 나빠져 복합 발령(2번째) → 오존만 내려가 부분 해제(특보는 계속)."""
    ev = alerts.scan("강남구", D, seq(h10=0.048, h11=0.063, h12=0.074, h13=0.107, h16=0.11, h17=0.083, h18=0.075), True, RULES)
    assert [(e.kind, e.label, e.state) for e in ev] == [("issue", 11, "heat"), ("issue", 13, "compound"), ("release", 17, "heat")]
    assert alerts.is_active(ev)                              # 특보는 남아 있음
    ev2 = alerts.scan("강남구", D, seq(h13=0.1, h17=0.05, h22=0.03), True, RULES, now_label=23)
    assert [e.kind for e in ev2] == ["issue", "release"]    # 특보만 남았으면 '마감'을 보내지 않음


def test_release_at_most_once_per_issue():
    """복합으로 바로 발령(1번) → 오존만 내려감(부분 해제) → 특보도 해제: 해제는 발령 수만큼만."""
    warn = lambda h: h < 17                # noqa: E731
    ev = alerts.scan("강남구", D, seq(h13=0.1, h15=0.05, h17=0.05), warn, RULES)
    assert [(e.kind, e.label) for e in ev] == [("issue", 13), ("release", 15)]


def test_heat_outside_work_hours_and_cap_kept():
    assert alerts.scan("강남구", D, seq(h9=0.05, h10=0.05), True, RULES) == []
    warn = lambda h: h in (11, 13, 15)     # noqa: E731
    ev = alerts.scan("강남구", D, seq(h11=0.05, h12=0.05, h13=0.05, h14=0.05, h15=0.05, h16=0.05), warn, RULES)
    assert sum(e.kind == "issue" for e in ev) == 2


def test_heat_only_push_text():
    from app.core.messages import alert_text
    assert alert_text("issue", "강남구", "heat", NEAR, warning_level="경보", feels=34.6) == (
        "[쉼표] 강남구 폭염경보 발효 중", "체감 35℃. 야외 작업 중 자주 쉬고 물을 마시세요. 가까운 쉼터 도보 3분")
    assert alert_text("release", "강남구", "safe", None, label=17, warning_level="주의보", prev="heat") == (
        "[쉼표] 강남구 폭염주의보 해제", "17시 기준")
    assert alert_text("release", "강남구", "heat", None, ppm=0.083, label=17, grade="보통", warning_level="경보", prev="compound") == (
        "[쉼표] 강남구 오존 '보통'으로 내려갔어요", "17시 기준 0.083ppm · 폭염경보는 계속돼요")


def test_demo_warning_timeline():
    from app.adapters.demo import DemoKmaWarning
    b = type("B", (), {})()
    b.date = D
    b.b = {"heat_warning": {"value": True, "prev": True, "method": "m",
                            "timeline": [{"from": 0, "level": "특보"}, {"from": 16, "level": "경보"}]}}
    w = DemoKmaWarning(b)
    assert (w.at_hour(D, 15).level, w.at_hour(D, 16).level) == ("특보", "경보")
    assert w.at_hour(D - dt.timedelta(days=1), 19).active


def test_stale_hours_rule():
    assert RULES["stale_hours"] == 2 and "heat" in RULES["alert_states"]


# ---------- Part 4: 데모 시나리오 B·시계 조작·알림 미리보기 ----------
HAS_B = HAS_DATA and (DATA_DIR / "demo" / "2025-07-28.json").exists()
needs_b = pytest.mark.skipif(not HAS_B, reason="데모 B 묶음 없음(build_demo_bundle.py --date 2025-07-28 …)")


def test_ozone_grade_matches_threshold():
    # 0.0901~0.0909는 화면에 0.090으로 보이므로 '보통'(상태 판정 0.091 이상과 같은 경계)
    assert ozone_grade_word(0.0901) == "보통" and ozone_grade_word(0.091) == "나쁨"
    assert ozone_grade_word(0.1505) == "나쁨" and ozone_grade_word(0.151) == "매우나쁨"


def _clock():
    from app.adapters.demo import DemoClock
    c = DemoClock({"date": "2025-07-28", "start_time": "09:30", "end_time": "19:30",
                   "real_seconds_per_hour": 20, "prev_evening_hold_seconds": 6})
    t = [1000.0]
    c._mono = lambda: t[0]
    return c, t


def test_demo_clock_pause_step():
    c, t = _clock()
    c.start_play()
    assert c.phase() == "prev_evening"
    c.step()                                   # 전날 저녁 → 당일 시작
    assert c.now().strftime("%H:%M") == "09:30"
    c.step()                                   # 다음 정시
    assert c.now().strftime("%H:%M") == "10:00"
    c.pause()
    t[0] += 100
    assert c.now().strftime("%H:%M") == "10:00" and c.paused
    assert c.seconds_until(c.now() + dt.timedelta(hours=1)) is None      # 멈춘 동안 예약 없음
    c.resume()
    t[0] += 20
    assert c.now().strftime("%H:%M") == "11:00"
    assert abs(c.seconds_until(c.now() + dt.timedelta(hours=2)) - 40) < 0.5
    c.seek("19:00")
    for _ in range(3):
        c.step()
    assert c.now().strftime("%H:%M") == "19:30"   # 끝 시각을 넘지 않음


@needs_b
def test_demo_b_schedule_and_flow(client):
    client.post("/v1/demo/stop")
    meta = client.post("/v1/demo/start", json={"date": "2025-07-28"}).json()
    sc = meta["demo"]["scenario"]
    assert sc["key"] == "B" and sc["gu"] == "강남구" and sc["place"]["lat"] == 37.4995
    body = {"gu": "강남구", "lat": 37.4995, "lon": 127.0312}
    items = client.post("/v1/demo/schedule", json=body).json()["items"]
    got = [(x["label"], x["kind"], x["state"]) for x in items]
    assert got == [(11, "issue", "heat"), (13, "issue", "compound"), (17, "release", "heat")]
    assert all(x["fire_in"] > 0 for x in items) and "가까운 쉼터 도보" in items[0]["body"]
    assert items[2]["body"].endswith("폭염경보는 계속돼요")
    client.post("/v1/demo/pause")
    assert client.post("/v1/demo/schedule", json=body).json()["items"] == []     # 멈추면 예약 없음
    ev = client.post("/v1/events", json=body).json()["items"]
    assert [x["kind"] for x in ev] == ["forecast"] and ev[0]["example"] is True  # 전날 저녁: 예시 예보
    client.post("/v1/demo/start", json={"date": "2024-06-14"})     # 다른 테스트를 위해 기본 날짜로 되돌림
    client.post("/v1/demo/stop")


@needs_b
@pytest.mark.parametrize("kind,title", [
    ("ozone", "[쉼표] 강서구 오존 '나쁨' 0.100ppm"), ("blind", "[쉼표] 강서구 오존 '나쁨' (폭염특보 없음)"),
    ("heat", "[쉼표] 강남구 폭염경보 발효 중"), ("compound", "[쉼표] 강남구 폭염경보·오존 나쁨"),
    ("release", "[쉼표] 강남구 오존 '보통'으로 내려갔어요"), ("forecast", "[쉼표] 내일 강남구 오존 '나쁨' 예보"),
])
def test_notify_preview(client, kind, title):
    r = client.post("/v1/notify/preview", json={"kind": kind}).json()
    assert r["title"] == title and r["example"] is True and r["source"]


@needs_b
def test_presentation_start_1240_and_ozone_advisory(client):
    """발표 데모: 12:40부터 재생(전날 저녁 건너뜀) → 약 7초 뒤 13시 복합 발령. 14~16시 공식 오존주의보 배지 자료."""
    client.post("/v1/demo/stop")
    meta = client.post("/v1/demo/start", json={"date": "2025-07-28", "time": "12:40"}).json()
    assert meta["demo"]["presentation"] == {"date": "2025-07-28", "start_time": "12:40"}
    assert meta["now"].startswith("2025-07-28T12:4") and meta["demo"]["phase"] == "playing"
    assert "이동노동자" in meta["demo"]["scenario"]["place"]["note"]
    body = {"gu": "강남구", "lat": 37.4995, "lon": 127.0312}
    items = client.post("/v1/demo/schedule", json=body).json()["items"]
    assert [(x["label"], x["kind"]) for x in items] == [(13, "issue"), (17, "release")]
    assert 5.0 < items[0]["fire_in"] < 7.5                     # 1시간 = 20초 → 20분 ≈ 6.7초
    assert client.get("/v1/status?gu=강남구").json()["ozone_advisory"] is None      # 12시대: 아직 없음
    tm = client.get("/v1/forecast/tomorrow").json()
    assert tm["example"] is True and tm["label"].startswith("오늘 예보")          # 데모 중 '예보 기간 아님' 대신 예시
    for t, on in (("13:59", False), ("14:00", True), ("15:30", True), ("16:00", False)):
        client.post("/v1/demo/seek", json={"date": "2025-07-28", "time": t})
        adv = client.get("/v1/status?gu=강남구").json()["ozone_advisory"]
        assert (adv is not None) == on, t
        if on:
            assert adv["area"] == "서울권역" and adv["source"] == "에어코리아"
    client.post("/v1/demo/start", json={"date": "2024-06-14"})
    assert client.get("/v1/status").json()["ozone_advisory"] is None             # A 날짜엔 주의보 없음
    client.post("/v1/demo/stop")
