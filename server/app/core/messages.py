"""알림·화면 문구. 한 문장 + 행동 하나, 존중하는 말투, 전문용어(ppm 등) 없이."""
from __future__ import annotations

from typing import Optional

PROVISIONAL_NOTE = "실시간 자료는 확정 전 자료라 나중에 바뀔 수 있어요"
DEMO_NOTE = "과거 확정자료를 재생하고 있어요"

HEADLINE = {
    "safe": "지금은 안전해요",
    "heat": "폭염 특보 중이에요",
    "blind": "오존이 나빠요",
    "compound": "폭염 특보에 오존도 나빠요",
    "unknown": "측정값을 받지 못했어요",
}
SUBLINE = {
    "safe": "오존과 더위 모두 기준 아래예요",
    "heat": "오존은 기준 아래예요. 물과 그늘을 챙기세요",
    "blind": "폭염 특보는 없지만 오존이 높아요",
    "compound": "더위와 오존이 함께 높아요",
    "unknown": "잠시 뒤 다시 확인해 볼게요",
}


def shelter_phrase(nearest: Optional[dict]) -> str:
    if not nearest:
        return "가까운 쉼터를 확인해 보세요"
    where = "실내 쉼터" if nearest.get("indoor") == "실내" else "쉼터"
    if nearest.get("minutes"):
        return f"가까운 {where} 도보 {nearest['minutes']}분"
    return f"가까운 {where} {nearest['distance_m']}m"


def alert_text(kind: str, gu: str, state: str, nearest: Optional[dict]) -> tuple[str, str]:
    if kind == "issue":
        title = f"{gu} 오존 나쁨" + (" · 폭염 특보 중" if state == "compound" else "")
        return title, f"{gu} 오존이 높아졌어요. {shelter_phrase(nearest)}"
    return f"{gu} 오존 내려감", f"{gu} 오존이 기준 아래로 내려갔어요."


def forecast_text(result: dict) -> tuple[str, str]:
    return "내일 오존 예보", f"{result['message']}. 출처: {result['source']}"
