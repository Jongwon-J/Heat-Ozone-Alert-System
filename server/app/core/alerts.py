"""발령·해제 판정 (설계안 1.1절, 2026-12-07 Part 3 개정: 폭염 특보 단독도 발령).

오늘 시간값 전체를 처음부터 다시 훑어 이벤트를 만든다(순수 함수). 그래서
- 서버가 재시작돼도, 같은 값이 여러 번 들어와도 같은 이벤트 목록이 나온다(중복 발령 방지).
- 이벤트 id = 세션·구·날짜·라벨·종류 → 푸시 발송 기록과 앱의 '본 알림' 목록이 이 id로 중복을 거른다.

규칙(rules.json)
- 발령 상태: alert_states(heat·blind·compound). 근무시간(work_hours, 라벨 11~18) 안에서만, 하루 max_alerts_per_day(2)번까지.
- 안전 → 위험 상태: 발령. 폭염 특보 → 복합(오존이 더 나빠짐), 오존 나쁨 → 복합(특보가 더해짐)도 새 발령(횟수 안에서).
- 복합 → 폭염 특보(오존이 내려감)·복합 → 오존 나쁨(특보 해제)은 '부분 해제', 위험 → 안전은 해제.
- 해제는 발령마다 1번까지(해제 수 ≤ 발령 수). 결측이면 상태 유지(해제 보류).
- 21시 라벨이 지나도 오존 발령이 남아 있으면 '마감'(측정이 끊겨 해제를 확인 못 함). 폭염 특보만 남은 것은 특보가 이어지는 것이라 마감을 보내지 않는다.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import asdict, dataclass
from typing import Callable, Optional, Union

from .status import classify

WarnAt = Callable[[int], bool]


@dataclass
class AlertEvent:
    id: str
    kind: str            # issue | release | close(측정 마감: 해제 확인 못 함)
    gu: str
    date: str
    label: int           # 측정 라벨(시)
    state: str           # 발령: 그때 상태(heat/blind/compound). 해제: 바뀐 뒤 상태(safe/heat/blind)
    o3: Optional[float]
    count_today: int     # 오늘 몇 번째 발령인지(해제는 직전 발령 번호)
    prev: Optional[str] = None   # 바뀌기 전 발령 상태(해제·복합으로 올라간 발령)

    def dict(self) -> dict:
        return asdict(self)


def _warn_fn(warning: Union[bool, WarnAt]) -> WarnAt:
    return warning if callable(warning) else (lambda _h: bool(warning))


def scan(gu: str, date: dt.date, labels: dict[int, Optional[float]], warning: Union[bool, WarnAt], rules: dict,
         session: str = "live", now_label: Optional[int] = None) -> list[AlertEvent]:
    """warning: 하루 내내 같은 특보 여부(bool) 또는 라벨 → 그 시각 특보 여부(함수).
    now_label: 지금 공개된 마지막 라벨(시). release_until_label을 지났는데 오존 발령이 남아 있으면 '마감'."""
    th = rules["ozone_ppm"]
    w0, w1 = rules["work_hours"]
    until = rules["release_until_label"]
    cap = rules["max_alerts_per_day"]
    alert_states = set(rules["alert_states"])
    warn_at = _warn_fn(warning)
    active: Optional[str] = None
    n = r = 0
    out: list[AlertEvent] = []

    def ev(kind: str, h: int, state: str, v, prev=None) -> AlertEvent:
        return AlertEvent(f"{session}:{gu}:{date}:{h}:{kind}", kind, gu, str(date), h, state, v, n, prev)

    def issue(h, state, v, prev=None) -> bool:
        nonlocal n
        if w0 <= h <= w1 and n < cap:
            n += 1
            out.append(ev("issue", h, state, v, prev))
            return True
        return False      # 근무시간 밖·3번째 이후: 알림 없이 화면 상태만

    def release(h, state, v, prev):
        nonlocal r
        if r < n:         # 발령마다 해제 1번
            r += 1
            out.append(ev("release", h, state, v, prev))

    for h in sorted(labels):
        if h > until:
            break
        v = labels[h]
        state = classify(v, warn_at(h), th)
        if state == "unknown":                 # 결측: 상태 유지(해제 보류)
            continue
        alerting = state in alert_states
        if active is None:
            if alerting and issue(h, state, v):
                active = state
            continue
        if state == active:
            continue
        if not alerting:                       # 위험 → 안전: 해제
            release(h, state, v, active)
            active = None
        elif state == "compound":              # 폭염 특보·오존 나쁨 → 둘 다: 더 나빠짐
            issue(h, state, v, prev=active)
            active = state
        elif active == "compound":             # 둘 중 하나만 내려감: 부분 해제
            release(h, state, v, active)
            active = state
        else:                                  # 폭염 특보 ↔ 오존 나쁨이 한꺼번에 바뀜: 앞의 것 해제 + 새 발령
            release(h, "safe", v, active)
            active = state if issue(h, state, v) else None
    if active in ("blind", "compound") and now_label is not None and now_label > until:
        out.append(AlertEvent(f"{session}:{gu}:{date}:{until}:close", "close", gu, str(date), until, "unknown", None, n, active))
    return out


def is_active(events: list[AlertEvent]) -> bool:
    """지금 발령 중인지: 마지막 이벤트가 발령이거나, 부분 해제(아직 위험 상태가 남음)."""
    if not events:
        return False
    e = events[-1]
    return e.kind == "issue" or (e.kind == "release" and e.state in ("heat", "blind"))
