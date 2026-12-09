"""FastAPI 앱. 실행: server/.venv/bin/uvicorn app.main:app --app-dir server --host 0.0.0.0 --port 8000 --no-access-log

위치 보호
- 좌표는 POST 본문으로만 받는다(URL·접근 로그에 남지 않음). uvicorn 접근 로그는 끄고(--no-access-log),
  혹시 켜져 있어도 PrivacyFilter가 lat/lon이 들어간 로그 줄을 지운다.
- 좌표는 칸 번호로 바꾼 뒤 버리고 어디에도 저장하지 않는다.
"""
from __future__ import annotations

import asyncio
import logging
import os
import re
from contextlib import asynccontextmanager
from typing import Literal, Optional

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .adapters.base import GU_LIST
from .core.service import Service
from .settings import _load as _load_cfg, settings

COORD_RE = re.compile(r"(lat|lon|lng|latitude|longitude)\W", re.I)


class PrivacyFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        try:
            msg = record.getMessage()
        except Exception:
            return True
        if COORD_RE.search(msg) or re.search(r"3[3-8]\.\d{4,}.*12[4-9]\.\d{4,}", msg):
            record.msg, record.args = "[위치 정보가 포함된 로그 줄을 지웠습니다]", ()
        return True


logging.basicConfig(level=logging.INFO)
# 로거에 붙인 필터는 하위 로거 기록에 적용되지 않으므로 '핸들러'에 붙인다
for name in ("", "uvicorn", "uvicorn.access", "uvicorn.error"):
    for h in logging.getLogger(name).handlers:
        h.addFilter(PrivacyFilter())
    logging.getLogger(name).addFilter(PrivacyFilter())
logging.getLogger("uvicorn.access").disabled = True
# httpx는 요청 URL(서비스 키 포함)을 INFO로 남기므로 경고 이상만
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

DEMO_KEY = os.environ.get("APP_DEMO_KEY", "")

svc = Service(settings)


async def _dispatch_loop():
    tick = settings.schedule["demo_tick_seconds"] if settings.is_demo else settings.schedule["realtime_poll_seconds"]
    while True:
        try:
            await asyncio.to_thread(svc.dispatch_once)
        except Exception as e:  # 발송 실패가 서버를 멈추지 않게
            logging.getLogger("app").warning("발송 루프 오류: %s", type(e).__name__)
        await asyncio.sleep(tick)


@asynccontextmanager
async def lifespan(_: FastAPI):
    task = asyncio.create_task(_dispatch_loop())
    yield
    task.cancel()


app = FastAPI(title="이동노동자 오존·폭염 알림 API", version="0.1", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def _check_gu(gu: Optional[str]) -> None:
    if gu is not None and gu not in GU_LIST:
        raise HTTPException(400, f"알 수 없는 구: {gu}")


@app.get("/v1/health")
def health():
    return {"ok": True, "mode": "demo" if settings.is_demo else "live"}


@app.get("/v1/meta")
def meta():
    return svc.meta()


@app.get("/v1/status")
def status(gu: Optional[str] = Query(None)):
    _check_gu(gu)
    return svc.status(gu)


@app.get("/v1/forecast/tomorrow")
def tomorrow():
    return svc.tomorrow()


class NearestReq(BaseModel):
    lat: float = Field(ge=33, le=39)
    lon: float = Field(ge=124, le=132)
    mode: Literal["walk", "car"] = "walk"
    indoor_only: bool = False
    kinds: Optional[list[str]] = None


@app.post("/v1/shelters/nearest")
def nearest(req: NearestReq):
    return svc.shelters.nearest(req.lat, req.lon, req.mode, req.indoor_only, req.kinds, now=svc.now())


GU_OFFICES = {o["gu"]: o for o in _load_cfg("gu_offices.json")["items"]}


@app.get("/v1/shelters/by-gu")
def by_gu(gu: str, mode: Literal["walk", "car"] = "walk", cell: Optional[str] = None):
    """구 쉼터 목록. 거리 기준점: cell(내 100m 칸, 서울 안일 때)이 있으면 내 위치, 없으면 그 구 구청.
    좌표는 받지 않는다(칸 번호만). 거리는 보행망 거리, 차 시간은 서울 평균 속도로 나눈 대략값."""
    _check_gu(gu)
    if cell is not None and not re.fullmatch(r"w\d{1,6}", cell):
        raise HTTPException(400, "칸 번호 형식이 아니에요")
    office = GU_OFFICES.get(gu)
    if cell:
        ci, origin = int(cell[1:]), {"kind": "me", "name": "내 위치"}
    else:
        oc = svc.shelters.cell_id(office["lat"], office["lon"]) if office else None
        ci = int(oc[1:]) if oc else None
        origin = {"kind": "office", "name": office["name"], "address": office["address"],
                  "lat": office["lat"], "lon": office["lon"]} if office else None
    dists = svc.walk_router.distances(ci) if ci is not None else None
    oxy = svc.shelters.cell_xy(ci) if ci is not None else None
    exact = svc.shelters.to_xy(office["lat"], office["lon"]) if (office and not cell) else None
    items = svc.shelters.by_gu_from(gu, dists, mode, now=svc.now(), origin_xy=exact or oxy, exact_xy=exact) if dists is not None \
        else svc.shelters.by_gu(gu, now=svc.now())
    return {"gu": gu, "mode": mode, "origin": origin if dists is not None else None, "items": items,
            "basis": "보행 길 거리" + (" · 차 시간은 서울 평균 속도(22km/h)로 잰 대략값" if mode == "car" else ""),
            "note": "위치를 켜면 내 위치 기준 거리로 보여 드려요"}


@app.get("/v1/shelters/all")
def all_shelters():
    """앱이 오프라인용으로 저장해 두는 쉼터 전체(1,045곳, 위치 없음·공개 시설 정보만)."""
    return {"items": [svc.shelters._public(s) for s in svc.shelters.shelters]}


class LocateReq(BaseModel):
    lat: float = Field(ge=33, le=39)
    lon: float = Field(ge=124, le=132)


@app.post("/v1/locate")
def locate(req: LocateReq):
    """현재 위치 → 서울 안인지·구·동·칸 번호(100m). 좌표는 본문으로만 받고 저장·로그하지 않는다."""
    return svc.shelters.locate(req.lat, req.lon)


def _route_args(cell: str, shelter: int) -> tuple[int, int, dict]:
    if not re.fullmatch(r"w\d{1,6}", cell):
        raise HTTPException(400, "칸 번호 형식이 아니에요")
    si = svc.shelters.index_of.get(shelter)
    if si is None:
        raise HTTPException(404, "없는 쉼터예요")
    return int(cell[1:]), si, svc.shelters.shelters[si]


@app.get("/v1/route/walk")
@app.get("/route/walk")
def route_walk(cell: str, shelter: int):
    """칸(100m) → 쉼터 도보 경로(보행망 최단경로). 계산이 안 되면 available=false(앱은 점선 직선 + '실제 경로 아님')."""
    ci, si, s = _route_args(cell, shelter)
    r = svc.walk_router.route(ci, si)
    return {"available": r is not None, "shelter": {"id": s["id"], "lat": s["lat"], "lon": s["lon"]}, **(r or {})}


@app.get("/v1/route/car")
@app.get("/route/car")
def route_car(cell: str, shelter: int):
    """칸 중심 → 쉼터 차 경로(카카오모빌리티). 키가 없거나 실패하면 available=false(앱은 '카카오맵에서 보기'만)."""
    ci, si, s = _route_args(cell, shelter)
    xy = svc.shelters.cell_xy(ci)
    r = svc.car_router.route(xy, s) if xy else None
    return {"available": r is not None, "shelter": {"id": s["id"], "lat": s["lat"], "lon": s["lon"]}, **(r or {})}


class EventsReq(BaseModel):
    gu: str
    forecast_gu: Optional[str] = None
    device_id: Optional[str] = None
    mode: Literal["walk", "car"] = "walk"
    lat: Optional[float] = Field(None, ge=33, le=39)
    lon: Optional[float] = Field(None, ge=124, le=132)


@app.post("/v1/events")
def events(req: EventsReq):
    _check_gu(req.gu)
    _check_gu(req.forecast_gu)
    near = None
    if req.lat is not None and req.lon is not None:
        cell = svc.shelters.cell_id(req.lat, req.lon)
        near = svc.shelters.first_indoor(int(cell[1:]), req.mode, svc.now()) if cell else None
    items = svc.events(req.gu, near, req.forecast_gu)
    if req.device_id:
        items = svc.filter_for_device(req.device_id, items)
    return {"session": svc.session, "now": svc.now().isoformat(), "items": items}


class DeviceReq(BaseModel):
    device_id: str = Field(min_length=8, max_length=64)
    push_token: Optional[str] = None
    gu: str
    forecast_gu: Optional[str] = None
    alerts: bool = True
    forecast: bool = True
    mode: Literal["walk", "car"] = "walk"
    share_location: bool = False
    lat: Optional[float] = Field(None, ge=33, le=39)
    lon: Optional[float] = Field(None, ge=124, le=132)


@app.post("/v1/devices")
def register(req: DeviceReq):
    _check_gu(req.gu)
    _check_gu(req.forecast_gu)
    cell = svc.shelters.cell_id(req.lat, req.lon) if (req.share_location and req.lat is not None and req.lon is not None) else None
    svc.devices.upsert(req.device_id, req.push_token, req.gu, req.alerts, req.forecast, cell, req.mode, req.forecast_gu)
    return {"ok": True, "location_cell_kept": bool(cell)}


def _demo_guard(key: Optional[str]) -> None:
    """데모 제어: 실서비스에서는 막고, APP_DEMO_KEY가 있으면 같은 값을 X-Demo-Key 헤더로 받아야 한다."""
    if not settings.is_demo:
        raise HTTPException(409, "실서비스 모드에서는 데모를 쓸 수 없어요(APP_DATA_MODE=demo로 실행)")
    if DEMO_KEY and key != DEMO_KEY:
        raise HTTPException(403, "데모 제어 키가 맞지 않아요")


class DemoReq(BaseModel):
    seconds_per_hour: Optional[float] = Field(None, ge=5, le=120)
    date: Optional[str] = None
    time: Optional[str] = Field(None, pattern=r"^(09|1[0-9]):[0-5][0-9]$")   # 당일 이 시각부터(전날 저녁 건너뜀)


@app.post("/v1/demo/start")
def demo_start(req: DemoReq = DemoReq(), x_demo_key: Optional[str] = Header(None)):
    _demo_guard(x_demo_key)
    if req.date:
        try:
            svc.use_demo_date(req.date)
        except ValueError:
            raise HTTPException(400, f"데모 날짜가 아니에요: {req.date}")
    from .adapters.demo import DemoBundle
    DemoBundle.delay_hours = 0
    svc.clock.start_play(req.seconds_per_hour, req.time)
    return svc.meta()


class SeekReq(BaseModel):
    time: str = Field(pattern=r"^(09|1[0-9]):[0-5][0-9]$")
    date: Optional[str] = None
    delay_hours: int = Field(0, ge=0, le=6)    # 데모 전용: 측정 지연 재현(화면의 '오래된 값' 확인용)


@app.post("/v1/demo/seek")
def demo_seek(req: SeekReq, x_demo_key: Optional[str] = Header(None)):
    _demo_guard(x_demo_key)
    if req.date:
        try:
            svc.use_demo_date(req.date)
        except ValueError:
            raise HTTPException(400, f"데모 날짜가 아니에요: {req.date}")
    from .adapters.demo import DemoBundle
    DemoBundle.delay_hours = req.delay_hours
    svc.clock.seek(req.time)
    return svc.meta()


@app.post("/v1/demo/stop")
def demo_stop(x_demo_key: Optional[str] = Header(None)):
    if settings.is_demo:
        _demo_guard(x_demo_key)
        svc.clock.stop()
    return svc.meta()


@app.post("/v1/demo/pause")
def demo_pause(x_demo_key: Optional[str] = Header(None)):
    _demo_guard(x_demo_key)
    svc.clock.pause()
    return svc.meta()


@app.post("/v1/demo/resume")
def demo_resume(x_demo_key: Optional[str] = Header(None)):
    _demo_guard(x_demo_key)
    svc.clock.resume()
    return svc.meta()


@app.post("/v1/demo/step")
def demo_step(x_demo_key: Optional[str] = Header(None)):
    """다음 정시로(발표 중 '다음 시각')."""
    _demo_guard(x_demo_key)
    svc.clock.step()
    return svc.meta()


def _near_from(lat: Optional[float], lon: Optional[float], mode: str):
    if lat is None or lon is None:
        return None
    cell = svc.shelters.cell_id(lat, lon)
    return svc.shelters.first_indoor(int(cell[1:]), mode, svc.now()) if cell else None


@app.post("/v1/demo/schedule")
def demo_schedule(req: EventsReq):
    """데모에서 앞으로 올 알림과 실제 몇 초 뒤인지(폰이 로컬 알림으로 미리 예약 → 백그라운드에서도 뜸)."""
    _check_gu(req.gu)
    if not settings.is_demo:
        return {"session": "live", "items": []}
    cell = svc.shelters.cell_id(req.lat, req.lon) if (req.lat is not None and req.lon is not None) else None
    items = svc.demo_schedule(req.gu, int(cell[1:]) if cell else None, req.mode)
    return {"session": svc.session, "paused": svc.clock.paused, "items": items}


class PreviewReq(BaseModel):
    kind: Literal["ozone", "heat", "blind", "compound", "release", "forecast"]
    mode: Literal["walk", "car"] = "walk"


@app.post("/v1/notify/preview")
def notify_preview(req: PreviewReq):
    """알림 미리보기(숨은 메뉴): 데모 A·B 날짜의 실제 측정값으로 만든 예시 알림 한 건."""
    try:
        return svc.preview(req.kind, req.mode)
    except FileNotFoundError:
        raise HTTPException(404, "데모 자료가 없어요(server/scripts/build_demo_bundle.py)")


@app.get("/v1/demo")
def demo_state():
    return svc.meta()
