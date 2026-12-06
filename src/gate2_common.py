"""
Gate 2 (익일 근무시간 오존 고농도 예측) 공통 설정·지표 함수.
근거 문서: docs/Gate2_예측모델_판정기준.md (v1.1)

- 경로, 연도 구분(1.2절), 사건 기준(1.1절), θ 후보(2.4절), 격자(2.2절), 입력 목록(2.1절)
- CSI·POD·FAR·빈도편향·MAE(3.1·3.5절)
"""
import itertools
import os

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "output", "gate2")
os.makedirs(OUT, exist_ok=True)

# ---- 1.2절 분할 ----
TRAIN_YEARS = list(range(2018, 2024))   # 2018–2023
VAL_YEAR = 2024
TEST_YEAR = 2025                        # 문서 동결 후 사용자 지시가 있을 때만 연다
SEASON = range(5, 10)                   # 5~9월 (예보일 D 기준)
LABELS = list(range(11, 19))            # 라벨 11~18 (1.1절)

# ---- 파일 ----
TABLE_DEV = os.path.join(OUT, "gate2_table_2018_2024.parquet")    # 학습+검증
TABLE_TEST = os.path.join(OUT, "gate2_table_2025_SEALED.parquet")  # 2025 — 열람 금지(통계 출력 금지)
SOLAR_DEV = os.path.join(OUT, "gate2_solar_pred_2018_2024.parquet")

# ---- 1.1절 사건 ----
EVENT_PPM = 0.091
EPS = 1e-9   # 부동소수 표현 오차(0.091이 0.09099999…로 저장되는 경우) 흡수용. 원자료 값은 반올림하지 않고 그대로 비교한다.
             # 원자료 해상도: 2018–2022 0.001 ppm, 2023–2024 0.0001 ppm(예: 0.0905~0.0909는 사건 아님). 1e-9는 둘보다 훨씬 작다.

# ---- 2.4절 θ 후보: 0.060~0.120, 0.001 간격 (정수 천분율로 만들어 부동소수 누적오차 방지) ----
THETAS = np.arange(60, 121) / 1000.0

# ---- 2.2절 공통 ----
SEED = 42
MAX_TREES = 2000
PATIENCE = 100

# ---- 2.2절 격자 (v1.1) ----
GRIDS = {
    "xgboost": [dict(max_depth=d, learning_rate=lr, min_child_weight=w, subsample=0.8, colsample_bytree=0.8)
                for d, lr, w in itertools.product([3, 5, 7], [0.03, 0.1], [1, 5])],
    "lightgbm": [dict(max_depth=d, num_leaves=2 ** d - 1, learning_rate=lr, min_child_samples=m,
                      subsample=0.8, colsample_bytree=0.8)
                 for d, lr, m in itertools.product([3, 5, 7], [0.03, 0.1], [5, 20])],
    "catboost": [dict(depth=d, learning_rate=lr, l2_leaf_reg=l2)
                 for d, lr, l2 in itertools.product([4, 6, 8], [0.03, 0.1], [1, 3])],
}
ALGOS = list(GRIDS)

# ---- 2.1절 입력 (이 목록 밖 변수 추가 금지) ----
O3_D1_LABELS = [f"o3_d1_l{h}" for h in LABELS]       # 같은 지점 D-1 라벨 11~18 오존 (라벨 18 오존 포함)
AIR_FEATURES = O3_D1_LABELS + [
    "o3_d1_max",          # D-1 일최고 오존 (라벨 1~18 — 19시 발표 시 가용 범위)
    "no2_d1_mean",        # D-1 라벨 11~18 NO2 평균
    "o3_d3d1_max_mean",   # D-3~D-1 일최고 오존 평균 (D-1은 라벨 1~18)
]
WEATHER_FEATURES = [
    "ta",                 # 구별 AWS 기온, D일 대상 라벨
    "ta_dmax",            # 구별 AWS 기온, D일 라벨 1~24 최고
    "sky3",               # 하늘상태 3범주(ASOS 108 전운량 0–5:0 / 6–8:1 / 9–10:2), D일 대상 라벨
    "ws",                 # 구별 AWS 풍속, D일 대상 라벨
    "rh",                 # ASOS 108 습도, D일 대상 라벨
    "rain",               # 구별 AWS 강수 여부(>0mm), D일 대상 라벨
]
SOLAR_FEATURES = [
    "clearsky",           # 맑은 하늘 이론 일사량(Haurwitz, MJ/m²/h), D일 대상 라벨
    "sr_d1_sum",          # D-1 관측 일사 합(ASOS 108, 라벨 1~18)
]
CAL_FEATURES = ["month", "doy_sin", "doy_cos", "dow", "holiday", "label", "station"]
FEATURES_A = AIR_FEATURES + WEATHER_FEATURES + SOLAR_FEATURES + CAL_FEATURES
FEATURES_B = FEATURES_A + ["solar_pred"]   # 모델 B만: D일 시간별 예측 일사량 (2.3절)
CAT_FEATURES = ["station"]                 # 지점 ID는 범주형으로 다룬다
BASELINE_COL = "o3_d1_same"                # 기준선: D-1 같은 라벨 오존 (1.4절)

# 2.3절 일사 예측 모델 입력: 하늘상태·이론 일사량·D-1 일사·달력 (단일 지점 ASOS 108이라 지점 ID 없음)
SOLAR_MODEL_FEATURES = ["sky3", "clearsky", "sr_d1_sum", "month", "doy_sin", "doy_cos", "dow", "holiday", "label"]


# ---------------- 지표 (3.1·3.5절) ----------------
def is_event(y):
    return np.asarray(y, dtype=float) >= EVENT_PPM - EPS


def is_forecast(pred, theta):
    return np.asarray(pred, dtype=float) >= theta - EPS


def contingency(obs_event, fc_event):
    o = np.asarray(obs_event, bool)
    f = np.asarray(fc_event, bool)
    return int((o & f).sum()), int((o & ~f).sum()), int((~o & f).sum())   # 적중, 놓침, 헛경보


def csi_from(a, b, c):
    d = a + b + c
    return a / d if d else np.nan


def scores(y, pred, theta):
    a, b, c = contingency(is_event(y), is_forecast(pred, theta))
    return {
        "theta": float(theta), "hits": a, "misses": b, "false_alarms": c,
        "CSI": csi_from(a, b, c),
        "POD": a / (a + b) if a + b else np.nan,
        "FAR": c / (a + c) if a + c else np.nan,
        "freq_bias": (a + c) / (a + b) if a + b else np.nan,
        "MAE": float(np.mean(np.abs(np.asarray(y, float) - np.asarray(pred, float)))),
        "n_rows": int(len(y)),
    }


def csi_curve(y, pred, thetas=THETAS):
    obs = is_event(y)
    out = []
    for t in thetas:
        a, b, c = contingency(obs, is_forecast(pred, t))
        out.append(csi_from(a, b, c))
    return np.array(out)


class TieError(RuntimeError):
    """v1.1 결정 ⑤: CSI가 정확히 같은 후보가 나오면 멈추고 보고한다."""


def pick_theta(y, pred, thetas=THETAS):
    """2.4절: 2024에서 CSI 최대 θ. 최대값이 둘 이상이면 TieError."""
    curve = csi_curve(y, pred, thetas)
    best = np.nanmax(curve)
    idx = np.flatnonzero(curve == best)
    if len(idx) > 1:
        raise TieError(f"θ 동률: CSI={best:.6f}, θ={[float(thetas[i]) for i in idx]}")
    return float(thetas[idx[0]]), float(best), curve


def rmse(y, p):
    return float(np.sqrt(np.mean((np.asarray(y, float) - np.asarray(p, float)) ** 2)))
