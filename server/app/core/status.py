"""구별 상태 판정 (설계안 1절). 체감온도는 보조 정보이며 상태를 바꾸지 않는다."""
from __future__ import annotations

import sys
from typing import Optional

from ..settings import ROOT

sys.path.insert(0, str(ROOT / "src"))
from apparent_temperature import apparent_temperature  # noqa: E402  (src/ 원본을 그대로 사용)

EPS = 1e-9   # 0.091이 0.09099999…로 저장되는 경우 흡수(src/gate2_common.EPS와 같은 이유)

# 화면 표시 이름. 연구 용어 '사각지대'·'복합 위험' 대신 뜻이 보이는 말(결정대기 22번). 코드 값(state)은 그대로.
STATE_LABEL = {
    "safe": "안전",
    "heat": "폭염 특보",
    "blind": "오존 나쁨",
    "compound": "폭염 특보 · 오존 나쁨",
    "unknown": "측정값 없음",
}


def ozone_high(o3: Optional[float], threshold: float) -> Optional[bool]:
    if o3 is None:
        return None
    return o3 >= threshold - EPS


def classify(o3: Optional[float], warning: bool, threshold: float) -> str:
    hi = ozone_high(o3, threshold)
    if hi is None:
        return "unknown"
    if warning:
        return "compound" if hi else "heat"
    return "blind" if hi else "safe"


def ozone_grade_word(o3: Optional[float]) -> Optional[str]:
    """사용자에게 보여 줄 말(ppm 대신). 대기질 예보 등급 구간과 같은 경계."""
    if o3 is None:
        return None
    if o3 <= 0.030 + EPS:
        return "좋음"
    if o3 < 0.091 - EPS:          # 0.0901~0.0909는 '보통'(상태 판정 0.091 이상과 같게, 화면 표기 0.090)
        return "보통"
    if o3 < 0.151 - EPS:
        return "나쁨"
    return "매우나쁨"


def feels_like(ta: Optional[float], rh: Optional[float]) -> Optional[float]:
    if ta is None or rh is None:
        return None
    return round(apparent_temperature(ta, rh), 1)
