"""기기 등록·발송 기록·Expo 원격 푸시.

- 디스크(server/state/devices.json)에는 푸시 토큰·구·알림 설정·이동 수단·보낸 이벤트 id·날짜별 발령 수만 둔다.
  위치(칸 번호 포함)는 쓰지 않는다.
- 위치 공유를 켠 기기의 칸 번호는 메모리에만, CELL_TTL_S 뒤 자동 삭제(결정대기 10번).
- 하루 발령 2회는 '기기 기준'으로도 센다.
- 발송에 성공했을 때만 '보냄'으로 기록한다.
"""
from __future__ import annotations

import json
import logging
import threading
import time
from pathlib import Path
from typing import Literal, Optional

import httpx

log = logging.getLogger("app.push")
EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"
CELL_TTL_S = 3 * 3600


class DeviceStore:
    def __init__(self, state_dir: Path):
        self.path = state_dir / "devices.json"
        self.lock = threading.Lock()
        self.devices: dict[str, dict] = {}
        self.cells: dict[str, tuple[str, float]] = {}       # 메모리 전용: device → (칸 번호, 기록 시각)
        if self.path.exists():
            try:
                self.devices = json.loads(self.path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                self.devices = {}

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.devices, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.path)

    def upsert(self, device_id: str, token: Optional[str], gu: str, alerts: bool, forecast: bool,
               cell: Optional[str], mode: str = "walk", forecast_gu: Optional[str] = None) -> None:
        with self.lock:
            d = self.devices.setdefault(device_id, {"sent": [], "issues": {}})
            d.setdefault("issues", {})
            # gu: 실시간 경보용(현재 위치 구), forecast_gu: 전날 19시 예보 알림용(주로 일하는 구, 없으면 gu)
            d.update({"token": token, "gu": gu, "alerts": alerts, "forecast": forecast, "mode": mode, "forecast_gu": forecast_gu or gu})
            if cell:
                self.cells[device_id] = (cell, time.time())
            else:
                self.cells.pop(device_id, None)
            self._save()

    def cell(self, device_id: str) -> Optional[str]:
        c = self.cells.get(device_id)
        if c and time.time() - c[1] < CELL_TTL_S:
            return c[0]
        self.cells.pop(device_id, None)
        return None

    def should_send(self, device_id: str, ev: dict, today: str, cap: int) -> bool:
        d = self.devices.get(device_id)
        if d is None or ev["id"] in d["sent"]:
            return False
        if ev["kind"] == "issue":
            return d.get("issues", {}).get(today, 0) < cap
        if ev["kind"] in ("release", "close"):
            # 이 기기가 실제로 받은 발령에 대한 해제만 보낸다
            prefix = ev["id"].rsplit(":", 2)[0]          # 세션:구:날짜
            return any(s.startswith(prefix) and s.endswith(":issue") for s in d["sent"])
        return True

    def mark_sent(self, device_id: str, ev: dict, today: str) -> None:
        with self.lock:
            d = self.devices.get(device_id)
            if d is None:
                return
            d["sent"] = (d["sent"] + [ev["id"]])[-200:]
            if ev["kind"] == "issue":
                d["issues"] = {today: d.get("issues", {}).get(today, 0) + 1}   # 오늘(또는 이번 데모 재생) 것만 남김
            self._save()

    def drop_token(self, device_id: str) -> None:
        with self.lock:
            if device_id in self.devices:
                self.devices[device_id]["token"] = None
                self._save()


def send_expo(token: str, title: str, body: str, data: dict) -> Literal["ok", "retry", "unregistered", "skip"]:
    """Expo 푸시 전송. 응답 본문의 data.status까지 확인한다."""
    if not token or not token.startswith(("ExponentPushToken[", "ExpoPushToken[")):
        return "skip"
    try:
        r = httpx.post(EXPO_PUSH_URL, json={"to": token, "title": title, "body": body, "data": data,
                                            "sound": "default", "priority": "high", "channelId": "alerts"},
                       timeout=8.0)
        if r.status_code != 200:
            return "retry"
        t = r.json().get("data", {})
        t = t[0] if isinstance(t, list) and t else t
        if t.get("status") == "ok":
            return "ok"
        if (t.get("details") or {}).get("error") == "DeviceNotRegistered":
            return "unregistered"
        return "retry"
    except Exception as e:
        log.warning("Expo 푸시 실패: %s", type(e).__name__)
        return "retry"
