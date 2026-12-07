"""위치 → 구·동, 서울 밖 처리, 도보·차 경로 API. (server/data/ 표·그래프가 있어야 함)"""
import os
import tempfile

import pytest

os.environ.setdefault("APP_STATE_DIR", tempfile.mkdtemp())
os.environ["APP_DATA_MODE"] = "demo"
os.environ["APP_SEND_PUSH"] = "0"

from app.settings import DATA_DIR  # noqa: E402

HAS = (DATA_DIR / "walk_graph.npz").exists() and (DATA_DIR / "cell_dong.npz").exists()
needs = pytest.mark.skipif(not HAS, reason="build_app_geo.py 결과 없음")
HWAGOK = {"lat": 37.5509, "lon": 126.8497}


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


@needs
def test_locate_seoul_gu_dong(client):
    r = client.post("/v1/locate", json=HWAGOK).json()
    assert r["in_seoul"] and r["gu"] == "강서구" and r["dong"] == "화곡6동" and r["cell"].startswith("w")


@needs
@pytest.mark.parametrize("pt", [{"lat": 37.30, "lon": 127.00}, {"lat": 35.10, "lon": 129.00}])
def test_locate_outside_seoul(client, pt):
    r = client.post("/v1/locate", json=pt).json()
    assert r == {"in_seoul": False, "gu": None, "dong": None, "cell": None}


@needs
def test_nearest_outside_seoul_has_no_straight_distances(client):
    r = client.post("/v1/shelters/nearest", json={"lat": 35.10, "lon": 129.00, "mode": "walk"}).json()
    assert r["out_of_seoul"] is True and r["items"] == []


@needs
def test_walk_route_matches_table_distance(client):
    cell = client.post("/v1/locate", json=HWAGOK).json()["cell"]
    near = client.post("/v1/shelters/nearest", json={**HWAGOK, "mode": "walk"}).json()["items"]
    for it in near[:3]:
        r = client.get("/route/walk", params={"cell": cell, "shelter": it["id"]}).json()
        assert r["available"] and r["distance_m"] == it["distance_m"]
        assert r["minutes"] == max(1, round(it["distance_m"] / 80))
        first, last = r["coords"][0], r["coords"][-1]
        assert abs(last[0] - it["lat"]) < 1e-4 and abs(last[1] - it["lon"]) < 1e-4    # 끝점 = 쉼터
        assert 37.4 < first[0] < 37.7 and 126.7 < first[1] < 127.2                       # [위도, 경도]


@needs
def test_route_bad_args(client):
    assert client.get("/route/walk", params={"cell": "37.55,126.85", "shelter": 1}).status_code == 400
    assert client.get("/route/walk", params={"cell": "w1", "shelter": 999999}).status_code == 404


@needs
def test_car_route_without_key_is_unavailable(client, monkeypatch):
    from app.main import svc
    monkeypatch.setattr(svc.car_router, "key", "")
    cell = client.post("/v1/locate", json=HWAGOK).json()["cell"]
    sid = client.post("/v1/shelters/nearest", json={**HWAGOK, "mode": "car"}).json()["items"][0]["id"]
    r = client.get("/route/car", params={"cell": cell, "shelter": sid}).json()
    assert r["available"] is False and "coords" not in r


def test_car_route_parses_kakao_response(monkeypatch):
    from app.core import routes

    class R:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {"routes": [{"result_code": 0, "summary": {"distance": 1500, "duration": 300},
                                "sections": [{"roads": [{"vertexes": [126.85, 37.55, 126.86, 37.56]}]}]}]}
    seen = {}

    def fake_get(url, **kw):
        seen.update(kw)
        return R()
    monkeypatch.setattr(routes.httpx, "get", fake_get)
    r = routes.CarRouter("k", 366.7).route((185000.0, 549000.0), {"lat": 37.56, "lon": 126.86})
    assert r["coords"] == [[37.55, 126.85], [37.56, 126.86]] and r["distance_m"] == 1500 and r["minutes"] == 4 and r["provisional"]
    assert seen["headers"]["Authorization"] == "KakaoAK k"


def test_stale_fallback_shown_but_not_used_for_alerts():
    import datetime as dt
    from app.adapters.base import OzoneSeries
    from app.core import alerts
    s = OzoneSeries("강서구", "강서구 도시대기측정소", dt.date(2026, 7, 2), {}, provisional=True,
                    fallback=(dt.date(2026, 7, 1), 23, 0.012))
    assert s.latest()[1] is None                 # 오늘 값 없음 → 판정 대상 아님
    rules = {"ozone_ppm": 0.091, "work_hours": [11, 18], "release_until_label": 19, "max_alerts_per_day": 2, "alert_states": ["blind", "compound"]}
    assert alerts.scan("강서구", s.date, s.labels, False, rules) == []


def test_demo_delay_marks_stale_and_keeps_latest(client):
    m = client.post("/v1/demo/seek", json={"time": "15:00", "delay_hours": 4})
    assert m.status_code == 200
    it = client.get("/v1/status", params={"gu": "강서구"}).json()["items"][0]
    assert it["ozone"]["label_hour"] == 11 and it["ozone"]["stale"] is True and it["ozone"]["date"] == "2024-06-14"
    client.post("/v1/demo/seek", json={"time": "15:00"})
    it = client.get("/v1/status", params={"gu": "강서구"}).json()["items"][0]
    assert it["ozone"]["label_hour"] == 15 and it["ozone"]["stale"] is False
    client.post("/v1/demo/stop")


@needs
def test_by_gu_office_basis_sorted_with_minutes(client):
    """서울 밖·위치 없음: 구청 기준 거리 순, 카드마다 거리·시간이 있다(구청 바로 옆 쉼터는 직선거리로 보정)."""
    r = client.get("/v1/shelters/by-gu", params={"gu": "강남구"}).json()
    assert r["origin"]["kind"] == "office" and r["origin"]["name"] == "강남구청"
    d = [x["distance_m"] for x in r["items"] if not x["straight"]]
    assert d == sorted(d) and len(d) >= 40
    assert all(x["minutes"] for x in r["items"] if not x["straight"])
    assert r["items"][0]["distance_m"] < 100        # 구청 건물 안 쉼터


@needs
def test_by_gu_me_basis_matches_nearest_table(client):
    """서울 안: 내 100m 칸 기준 보행 거리가 가까운 쉼터 표와 같다."""
    cell = client.post("/v1/locate", json=HWAGOK).json()["cell"]
    near = client.post("/v1/shelters/nearest", json={**HWAGOK, "mode": "walk"}).json()["items"]
    r = client.get("/v1/shelters/by-gu", params={"gu": "강서구", "cell": cell}).json()
    assert r["origin"]["kind"] == "me"
    by_id = {x["id"]: x["distance_m"] for x in r["items"]}
    for it in near[:3]:
        if it["gu"] == "강서구":
            assert abs(by_id[it["id"]] - it["distance_m"]) <= 1


@needs
def test_by_gu_car_minutes_provisional_and_bad_cell(client):
    r = client.get("/v1/shelters/by-gu", params={"gu": "강남구", "mode": "car"}).json()
    assert r["items"][0]["provisional"] is True and "22km/h" in r["basis"]
    assert client.get("/v1/shelters/by-gu", params={"gu": "강남구", "cell": "37.5,127.0"}).status_code == 400


def test_gu_offices_complete():
    import json
    from app.adapters.base import GU_LIST
    from app.settings import CONFIG_DIR
    items = json.loads((CONFIG_DIR / "gu_offices.json").read_text(encoding="utf-8"))["items"]
    assert sorted(o["gu"] for o in items) == sorted(GU_LIST)
    assert all(37.4 < o["lat"] < 37.7 and 126.7 < o["lon"] < 127.2 for o in items)
