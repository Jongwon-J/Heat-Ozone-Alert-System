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
    "heat": "오존은 괜찮아요. 물 한 잔, 그늘에서 잠깐 쉬어 가도 좋아요",
    "blind": "폭염 특보는 없지만 오존이 높아요",
    "compound": "더위와 오존이 함께 높아요",
    "unknown": "잠시 뒤 다시 확인해 볼게요",
}
SUBLINE_WARNING_UNKNOWN = "오존이 높아요. 폭염 특보는 지금 확인하지 못했어요"


MODE_WORD = {"walk": "도보", "car": "자동차", "moto": "오토바이"}


def shelter_phrase(nearest: Optional[dict]) -> str:
    """한 문장 + 행동 하나. 위치를 모르면 앱에서 볼 수 있다는 안내만."""
    if not nearest:
        return "가까운 실내 쉼터를 앱에서 바로 볼 수 있어요"
    where = "실내 쉼터" if nearest.get("indoor") == "실내" else "쉼터"
    if nearest.get("minutes"):
        return f"가까운 {where} {MODE_WORD.get(nearest.get('mode', 'walk'), '도보')} {nearest['minutes']}분"
    return f"가까운 {where} {nearest['distance_m']:,}m"


def alert_text(kind: str, gu: str, state: str, nearest: Optional[dict]) -> tuple[str, str]:
    if kind == "issue":
        title = f"{gu} 오존 나쁨" + (" · 폭염 특보 중" if state == "compound" else "")
        return title, shelter_phrase(nearest)
    if kind == "close":
        return f"{gu} 오늘 측정 마감", "오늘은 오존이 내려간 것을 확인하지 못하고 측정을 마쳤어요"
    return f"{gu} 오존 내려감", "오존이 기준 아래로 내려갔어요"


def forecast_text(result: dict) -> tuple[str, str]:
    return "내일 오존 예보", f"{result['message']} · 에어코리아·기상청 예보"
