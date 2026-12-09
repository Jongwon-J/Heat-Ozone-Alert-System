"""알림·화면 문구. 한 문장 + 행동 하나, 끝 마침표 없음(두 문장 이상일 때만), 전문용어(ppm 등) 없이."""
from __future__ import annotations

from typing import Optional

PROVISIONAL_NOTE = "실시간 자료는 확정 전이라 바뀔 수 있어요"
DEMO_NOTE = "과거 확정자료를 재생하고 있어요"

HEADLINE = {
    "safe": "지금은 안전해요",
    "heat": "더위가 위험해요",
    "blind": "오존이 나빠요",
    "compound": "폭염에 오존까지 나빠요",
    "unknown": "지금 측정값이 없어요",
}
SUBLINE = {
    "safe": "오존과 더위 모두 기준 아래예요",
    "heat": "물 자주 마시고, 쉼터에서 쉬어 가세요",
    "blind": "덥지 않아도 야외 작업은 쉬어 가세요",
    "compound": "야외활동은 줄이고 물 자주 마시세요",
    "unknown": "잠시 뒤 다시 확인해 볼게요",
}
SUBLINE_WARNING_UNKNOWN = "특보 확인 중 · 야외 작업은 쉬어 가세요"


MODE_WORD = {"walk": "도보", "car": "차"}
APP = "[쉼표]"


def _ppm(v: Optional[float]) -> str:
    return f"{v:.3f}" if v is not None else "-"


def _travel(nearest: dict) -> Optional[str]:
    """'도보 4분' / '차 약 3분'. 시간이 없으면 None."""
    if not nearest.get("minutes"):
        return None
    mode = nearest.get("mode", "walk")
    return f"{MODE_WORD.get(mode, '도보')} {'약 ' if mode == 'car' else ''}{nearest['minutes']}분"


def shelter_phrase(nearest: Optional[dict]) -> str:
    """'{쉼터명} 도보 N분'. 위치를 모르면 빈 문자열(문장을 뺀다)."""
    if not nearest or not _travel(nearest):
        return ""
    return f"{nearest['name']} {_travel(nearest)}"


def _shelter_tail(nearest: Optional[dict]) -> str:
    """' 가까운 쉼터 도보 N분'(차는 '차 약 N분'). 위치를 모르면 빈 문자열."""
    t = _travel(nearest) if nearest else None
    return f" 가까운 쉼터 {t}" if t else ""


def alert_text(kind: str, gu: str, state: str, nearest: Optional[dict], ppm: Optional[float] = None,
               warning_known: bool = True, warning_level: Optional[str] = None, label: Optional[int] = None,
               grade: Optional[str] = None, prev: Optional[str] = None, feels: Optional[float] = None) -> tuple[str, str]:
    """푸시 문구: 제목 '[쉼표] + 구 + 무슨 일 + 숫자', 본문 '할 일 + 가까운 쉼터'(위치를 모르면 쉼터 문장 뺌).
    state: 발령은 그때 상태, 해제는 바뀐 뒤 상태. prev: 해제 전 상태(heat/blind/compound)."""
    lvl = warning_level or "특보"
    if kind == "issue":
        if state == "compound":
            return f"{APP} {gu} 폭염{lvl}·오존 나쁨", "야외활동 자제. 물 자주 마시기." + _shelter_tail(nearest)
        if state == "heat":        # 폭염 특보 단독(오존 정상), 결정대기 33
            fl = f"체감 {round(feels)}℃. " if feels is not None else ""
            return (f"{APP} {gu} 폭염{lvl} 발효 중",
                    f"{fl}야외 작업 중 자주 쉬고 물을 마시세요." + _shelter_tail(nearest))
        if warning_known:      # 특보 없는 오존 나쁨(사각지대), 결정대기 32: 쉼터 문장도 넣는다
            return (f"{APP} {gu} 오존 '나쁨' (폭염특보 없음)",
                    "덥지 않아도 오존은 높아요. 무리한 야외 작업은 피하세요." + _shelter_tail(nearest))
        # 특보 조회 실패: 사각지대로 단정하지 않고 '오존 나쁨 발령' 문구 + 쉼터
        sp = shelter_phrase(nearest)
        return (f"{APP} {gu} 오존 '나쁨' {_ppm(ppm)}ppm",
                "야외 작업은 잠시 쉬고, 가까운 쉼터를 이용하세요." + (f" {sp}" if sp else ""))
    if kind == "close":
        return f"{APP} {gu} 오늘 오존 알림 마감", "측정이 끊겨 해제를 확인하지 못했어요"
    # 해제: 무엇이 내려갔는지에 따라
    heat_gone = prev in ("heat", "compound") and state in ("safe", "blind")
    ozone_gone = prev in ("blind", "compound") and state in ("safe", "heat")
    if heat_gone and ozone_gone:
        return f"{APP} {gu} 폭염{lvl} 해제·오존 '{grade or '보통'}'", f"{label}시 기준 {_ppm(ppm)}ppm"
    if heat_gone:
        return f"{APP} {gu} 폭염{lvl} 해제", f"{label}시 기준" + (" · 오존은 아직 '나쁨'이에요" if state == "blind" else "")
    tail = f" · 폭염{lvl}는 계속돼요" if state == "heat" else ""
    return f"{APP} {gu} 오존 '{grade or '보통'}'으로 내려갔어요", f"{label}시 기준 {_ppm(ppm)}ppm{tail}"


def forecast_text(result: dict, gu: str, work_hours: tuple[int, int] = (11, 18)) -> tuple[str, str]:
    return f"{APP} 내일 {gu} 오존 '나쁨' 예보", f"{work_hours[0]}~{work_hours[1]}시 야외 일정이 있다면 미리 확인하세요."
