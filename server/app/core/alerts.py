"""발령·해제 판정 (설계안 1.1절).

오늘 시간값 전체를 처음부터 다시 훑어 이벤트를 만든다(순수 함수). 그래서
- 서버가 재시작돼도, 같은 값이 여러 번 들어와도 같은 이벤트 목록이 나온다(중복 발령 방지).
- 이벤트 id = 세션·구·날짜·라벨·종류 → 푸시 발송 기록과 앱의 '본 알림' 목록이 이 id로 중복을 거른다.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import asdict, dataclass
from typing import Optional

from .status import ozone_high


@dataclass
class AlertEvent:
    id: str
    kind: str            # issue | release | close(측정 마감: 해제 확인 못 함)
    gu: str
    date: str
    label: int           # 측정 라벨(시)
    state: str           # 발령 시 상태(blind/compound), 해제 시 'safe' 또는 'heat'
    o3: Optional[float]
    count_today: int     # 오늘 몇 번째 발령인지(해제는 직전 발령 번호)

    def dict(self) -> dict:
        return asdict(self)


def scan(gu: str, date: dt.date, labels: dict[int, Optional[float]], warning: bool, rules: dict,
         session: str = "live", now_label: Optional[int] = None) -> list[AlertEvent]:
    """now_label: 지금 공개된 마지막 라벨(시). release_until_label을 지났는데 발령 중이면 '마감' 이벤트를 만든다
    (결측이 이어져 해제를 확인하지 못한 경우에도 발령이 조용히 남지 않게)."""
    th = rules["ozone_ppm"]
    w0, w1 = rules["work_hours"]
    until = rules["release_until_label"]
    cap = rules["max_alerts_per_day"]
    alert_states = set(rules["alert_states"])
    active, n = False, 0
    out: list[AlertEvent] = []
    for h in sorted(labels):
        if h > until:
            break
        v = labels[h]
        hi = ozone_high(v, th)
        if hi is None:                         # 결측: 상태 유지(해제 보류)
            continue
        state = ("compound" if hi else "heat") if warning else ("blind" if hi else "safe")
        if not active and hi and w0 <= h <= w1 and state in alert_states:
            if n < cap:
                n += 1
                active = True
                out.append(AlertEvent(f"{session}:{gu}:{date}:{h}:issue", "issue", gu, str(date), h, state, v, n))
            # 3번째 이후 고농도 구간은 알림 없이 화면 상태만 바뀜
        elif active and not hi:
            active = False
            out.append(AlertEvent(f"{session}:{gu}:{date}:{h}:release", "release", gu, str(date), h, state, v, n))
    if active and now_label is not None and now_label > until:
        out.append(AlertEvent(f"{session}:{gu}:{date}:{until}:close", "close", gu, str(date), until, "unknown", None, n))
    return out


def is_active(events: list[AlertEvent]) -> bool:
    return bool(events) and events[-1].kind == "issue"
