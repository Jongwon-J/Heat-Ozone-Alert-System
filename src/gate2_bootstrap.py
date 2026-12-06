"""
Gate 2 블록 부트스트랩 (문서 v1.1 3.3절): ΔCSI = CSI(방법 1) − CSI(방법 0)의 95% 신뢰구간.

- 한 블록의 단위 = 하루(그날 25개 지점 × 8개 라벨의 평가 행 전부)
- (가) 1일 블록: 시즌 일수 n만큼 날짜를 복원 추출
- (나) 연속 7일 이동 블록: 시작일을 [0, n−7]에서 균등 복원 추출, 7일씩 이어 붙여 앞에서부터 n일만 사용
- 시즌 일수 n = 5/1~9/30 전체 날짜(평가 행이 없는 날은 빈 날로 두어 날짜 인접성을 유지)
- B = 2000, 시드 20251231. (가)(나)는 각각 같은 시드로 새 난수 생성기를 만든다(서로 독립적으로 재현 가능).
- 신뢰구간: 2000개 ΔCSI의 2.5%·97.5% 백분위수 (numpy 기본 선형 보간)
- 각 표본의 CSI는 그 표본에 뽑힌 날들의 적중·놓침·헛경보를 합산해 계산한다.

단독 실행: 2024 검증 예측으로 동작만 시험 (python src/gate2_bootstrap.py). 2025 판정에는 gate2_test2025.py가 이 함수를 쓴다.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate2_common as C

B = 2000
SEED = 20251231
BLOCK7 = 7


def daily_counts(df, pred_col, theta, year):
    """5/1~9/30 날짜별 (적중, 놓침, 헛경보). 반환 shape (n_days, 3)."""
    days = pd.date_range(f"{year}-05-01", f"{year}-09-30", freq="D")
    obs = C.is_event(df["y"])
    fc = C.is_forecast(df[pred_col], theta)
    t = pd.DataFrame({"date": df["date"].to_numpy(), "a": obs & fc, "b": obs & ~fc, "c": ~obs & fc})
    g = t.groupby("date")[["a", "b", "c"]].sum().reindex(days, fill_value=0)
    return g.to_numpy(dtype=np.int64), days


def _csi(sums):
    d = sums.sum(axis=-1)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(d > 0, sums[..., 0] / d, np.nan)


def resample_index(n, scheme, rng, b=B):
    if scheme == "day1":
        return rng.integers(0, n, size=(b, n))
    if scheme == "mbb7":
        nb = -(-n // BLOCK7)
        starts = rng.integers(0, n - BLOCK7 + 1, size=(b, nb))
        return (starts[:, :, None] + np.arange(BLOCK7)).reshape(b, -1)[:, :n]
    raise ValueError(scheme)


def delta_ci(cnt1, cnt0, scheme, seed=SEED, b=B):
    """cnt1·cnt0: 같은 날짜 순서의 (n_days, 3). 같은 재표본 인덱스를 두 방법에 함께 적용(짝 비교)."""
    assert cnt1.shape == cnt0.shape
    n = cnt1.shape[0]
    rng = np.random.default_rng(seed)
    idx = resample_index(n, scheme, rng, b)
    d = _csi(cnt1[idx].sum(axis=1)) - _csi(cnt0[idx].sum(axis=1))
    point = float(_csi(cnt1.sum(axis=0)) - _csi(cnt0.sum(axis=0)))
    lo, hi = np.percentile(d, [2.5, 97.5])
    return {"scheme": scheme, "B": b, "seed": seed, "delta_CSI": point, "ci_low": float(lo), "ci_high": float(hi),
            "n_days": int(n), "n_nan": int(np.isnan(d).sum()), "pass_low_gt_0": bool(lo > 0)}, d


def compare(df, col1, th1, col0, th0, year):
    c1, _ = daily_counts(df, col1, th1, year)
    c0, _ = daily_counts(df, col0, th0, year)
    res = [delta_ci(c1, c0, s)[0] for s in ("day1", "mbb7")]
    return res, all(r["pass_low_gt_0"] for r in res)


def _self_test():
    """구현 점검: (1) 재표본 없이 합산한 CSI가 행 단위 CSI와 같다 (2) 이동 블록 인덱스가 연속 7일이다
    (3) 같은 시드로 두 번 돌리면 같은 결과."""
    rng = np.random.default_rng(0)
    idx = resample_index(153, "mbb7", rng, 50)
    blocks = idx[:, :147].reshape(50, 21, 7)
    assert (np.diff(blocks, axis=2) == 1).all() and idx.shape == (50, 153) and idx.max() <= 152
    idx1 = resample_index(153, "day1", np.random.default_rng(0), 50)
    assert idx1.shape == (50, 153) and idx1.min() >= 0 and idx1.max() <= 152
    return True


def main():
    """2024 검증 예측으로 부트스트랩 동작 시험. 이 결과는 판정이 아니다(θ·모델을 2024로 골랐으므로 낙관적)."""
    _self_test()
    p = pd.read_parquet(os.path.join(C.OUT, "gate2_val2024_predictions.parquet"))
    with open(os.path.join(C.OUT, "gate2_selection.json"), encoding="utf-8") as f:
        sel = json.load(f)
    a = sel["model_A"]["algo"]
    tb, ta, tB = sel["baseline"]["theta"], sel["candidates"][a]["theta"], sel["model_B"]["theta"]
    # 행 단위 CSI와 날짜 합산 CSI 일치 확인
    for col, th in (("pred_baseline", tb), (f"pred_{a}", ta), ("pred_modelB", tB)):
        cnt, _ = daily_counts(p, col, th, C.VAL_YEAR)
        assert abs(_csi(cnt.sum(axis=0)) - C.scores(p["y"], p[col], th)["CSI"]) < 1e-12
    # 재현성
    c1, _ = daily_counts(p, f"pred_{a}", ta, C.VAL_YEAR)
    c0, _ = daily_counts(p, "pred_baseline", tb, C.VAL_YEAR)
    r1, d1 = delta_ci(c1, c0, "mbb7")
    r2, d2 = delta_ci(c1, c0, "mbb7")
    assert np.array_equal(d1, d2)

    rows = []
    for label, (col1, th1, col0, th0) in {"A_vs_baseline": (f"pred_{a}", ta, "pred_baseline", tb),
                                          "B_vs_A": ("pred_modelB", tB, f"pred_{a}", ta)}.items():
        res, ok = compare(p, col1, th1, col0, th0, C.VAL_YEAR)
        for r in res:
            rows.append({"comparison": label, **r})
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(C.OUT, "gate2_bootstrap_dryrun_2024.csv"), index=False, encoding="utf-8-sig")
    print("부트스트랩 동작 시험(2024, 판정 아님)")
    print(out.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
