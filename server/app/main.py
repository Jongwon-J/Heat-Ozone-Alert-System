"""FastAPI 앱. 실행: server/.venv/bin/uvicorn app.main:app --app-dir server --host 0.0.0.0 --port 8000 --no-access-log

위치 보호
- 좌표는 POST 본문으로만 받는다(URL·접근 로그에 남지 않음). uvicorn 접근 로그는 끄고(--no-access-log),
  혹시 켜져 있어도 PrivacyFilter가 lat/lon이 들어간 로그 줄을 지운다.
- 좌표는 칸 번호로 바꾼 뒤 버리고 어디에도 저장하지 않는다.
"""
from __future__ import annotations

import asyncio
import logging
import re
from contextlib import asynccontextmanager
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .adapters.base import GU_LIST
from .core.service import Service
from .settings import settings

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


for name in ("uvicorn", "uvicorn.access", "uvicorn.error", "app", ""):
    logging.getLogger(name).addFilter(PrivacyFilter())
logging.getLogger("uvicorn.access").disabled = True
# httpx는 요청 URL(서비스 키 포함)을 INFO로 남기므로 경고 이상만
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.basicConfig(level=logging.INFO)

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
    mode: Literal["walk", "moto", "car"] = "walk"
    indoor_only: bool = False
    kinds: Optional[list[str]] = None


@app.post("/v1/shelters/nearest")
def nearest(req: NearestReq):
    return svc.shelters.nearest(req.lat, req.lon, req.mode, req.indoor_only, req.kinds)


@app.get("/v1/shelters/by-gu")
def by_gu(gu: str):
    _check_gu(gu)
    return {"gu": gu, "items": svc.shelters.by_gu(gu), "note": "위치를 켜면 가까운 순으로 보여 드려요"}


class EventsReq(BaseModel):
    gu: str
    device_id: Optional[str] = None
    lat: Optional[float] = Field(None, ge=33, le=39)
    lon: Optional[float] = Field(None, ge=124, le=132)


@app.post("/v1/events")
def events(req: EventsReq):
    _check_gu(req.gu)
    near = None
    if req.lat is not None and req.lon is not None:
        cell = svc.shelters.cell_id(req.lat, req.lon)
        near = svc.nearest_by_cell(cell) if cell else None
    return {"session": svc.session, "now": svc.now().isoformat(), "items": svc.events(req.gu, req.device_id, near)}


class DeviceReq(BaseModel):
    device_id: str = Field(min_length=8, max_length=64)
    push_token: Optional[str] = None
    gu: str
    alerts: bool = True
    forecast: bool = True
    share_location: bool = False
    lat: Optional[float] = Field(None, ge=33, le=39)
    lon: Optional[float] = Field(None, ge=124, le=132)


@app.post("/v1/devices")
def register(req: DeviceReq):
    _check_gu(req.gu)
    cell = svc.shelters.cell_id(req.lat, req.lon) if (req.share_location and req.lat is not None and req.lon is not None) else None
    svc.devices.upsert(req.device_id, req.push_token, req.gu, req.alerts, req.forecast, cell)
    return {"ok": True, "location_cell_kept": bool(cell)}


class DemoReq(BaseModel):
    seconds_per_hour: Optional[float] = Field(None, ge=5, le=120)


@app.post("/v1/demo/start")
def demo_start(req: DemoReq = DemoReq()):
    if not settings.is_demo:
        raise HTTPException(409, "실서비스 모드에서는 데모를 켤 수 없어요(APP_DATA_MODE=demo로 실행)")
    svc.clock.start_play(req.seconds_per_hour)
    return svc.meta()


class SeekReq(BaseModel):
    time: str = Field(pattern=r"^(0[9]|1[0-8]):[0-5][0-9]$")


@app.post("/v1/demo/seek")
def demo_seek(req: SeekReq):
    if not settings.is_demo:
        raise HTTPException(409, "실서비스 모드에서는 쓸 수 없어요")
    svc.clock.seek(req.time)
    return svc.meta()


@app.post("/v1/demo/stop")
def demo_stop():
    if settings.is_demo:
        svc.clock.stop()
    return svc.meta()


@app.get("/v1/demo")
def demo_state():
    return svc.meta()
