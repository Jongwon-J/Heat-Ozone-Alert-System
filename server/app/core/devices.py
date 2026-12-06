"""기기 등록·발송 기록·Expo 원격 푸시.

- 디스크(server/state/devices.json)에는 푸시 토큰·구·알림 설정·보낸 이벤트 id만 둔다. 위치(칸 번호 포함)는 쓰지 않는다.
- 위치 공유를 켠 기기의 칸 번호는 메모리에만, CELL_TTL_S 뒤 자동 삭제(결정대기 10번).
"""
from __future__ import annotations

import json
import logging
import threading
import time
from pathlib import Path
from typing import Optional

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
               cell: Optional[str]) -> None:
        with self.lock:
            d = self.devices.setdefault(device_id, {"sent": []})
            d.update({"token": token, "gu": gu, "alerts": alerts, "forecast": forecast})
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

    def mark_sent(self, device_id: str, event_id: str) -> bool:
        """처음 보내는 이벤트면 True. 기록은 최근 200개만 남긴다."""
        with self.lock:
            d = self.devices.get(device_id)
            if d is None or event_id in d["sent"]:
                return False
            d["sent"] = (d["sent"] + [event_id])[-200:]
            self._save()
            return True


def send_expo(token: str, title: str, body: str, data: dict) -> bool:
    if not token or not token.startswith(("ExponentPushToken[", "ExpoPushToken[")):
        return False
    try:
        r = httpx.post(EXPO_PUSH_URL, json={"to": token, "title": title, "body": body, "data": data,
                                            "sound": "default", "priority": "high", "channelId": "alerts"},
                       timeout=8.0)
        return r.status_code == 200
    except Exception as e:
        log.warning("Expo 푸시 실패: %s", type(e).__name__)
        return False
