"""
검토 E: Gate 3 판정을 구별 표에서 직접 다시 계산 (상위 5곳 겹침, 스피어만 ρ, 동점, 네 방식 공통 상위 5곳, 우선 구역).
원본 결과와 수정본(v2) 결과 모두에 적용.
출력: output/review/E_gate_review.txt
"""
import os, sys
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from review_gate3_common import OUT, REV

L = []
COLS = {"본값": "평균거리m", "G1": "중앙값거리m(G1)", "G2": "차도거리m(G2)", "G3": "근무칸100m_평균거리m(G3)", "D1": "직선거리m(D1)"}


def say(*a):
    s = " ".join(str(x) for x in a); print(s); L.append(s)


def ranks(x):
    """평균 순위(동점은 평균) – 스피어만 정의 그대로 손으로 계산."""
    order = np.argsort(x, kind="mergesort"); r = np.empty(len(x)); r[order] = np.arange(1, len(x) + 1)
    for v in np.unique(x):
        m = x == v
        if m.sum() > 1:
            r[m] = r[m].mean()
    return r


def spearman(a, b):
    ra, rb = ranks(np.asarray(a, float)), ranks(np.asarray(b, float))
    return float(np.corrcoef(ra, rb)[0, 1])


def top5(s):
    s = s.sort_values(ascending=False, kind="mergesort")
    tie = bool(np.isclose(s.iloc[4], s.iloc[5]))
    return list(s.index[:5]), tie, float(s.iloc[4] - s.iloc[5])


def judge(path, label):
    t = pd.read_csv(path, index_col=0)
    say(f"\n### {label} ({os.path.basename(path)})")
    b5, tie, gap = top5(t[COLS["본값"]])
    say(f"본값 상위 5: {b5} | 5·6위 동점: {tie}, 5·6위 차 {gap:.1f}m")
    tops = {"본값": set(b5)}
    rows = []
    for k in ["G1", "G2", "G3", "D1"]:
        k5, tie, gap = top5(t[COLS[k]])
        tops[k] = set(k5)
        ov = len(set(b5) & set(k5))
        rows.append({"비교": k, "상위5": "·".join(k5), "겹침": ov, "통과(≥4)": ov >= 4, "ρ(손계산)": round(spearman(t[COLS['본값']], t[COLS[k]]), 4),
                     "5·6위동점": tie, "5·6위차m": round(gap, 1), "빠진구": "·".join(sorted(set(b5) - set(k5))), "들어온구": "·".join(sorted(set(k5) - set(b5)))})
    r = pd.DataFrame(rows)
    say(r.to_string(index=False))
    g = r[r["비교"].isin(["G1", "G2", "G3"])]
    say("Gate 3 (G1·G2·G3 모두 4곳 이상):", "통과" if g["통과(≥4)"].all() else "실패")
    common = tops["본값"] & tops["G1"] & tops["G2"] & tops["G3"]
    say("네 방식(본값·G1·G2·G3) 모두 상위 5곳:", sorted(common))
    say("값 전체에서 동점 쌍(본값):", int(t[COLS["본값"]].round(3).duplicated().sum()))
    return set(b5), r


def main():
    o5, ro = judge(os.path.join(OUT, "gate3_access_by_gu.csv"), "원본 결과")
    g = pd.read_csv(os.path.join(OUT, "gate3_gate3.csv"))
    say("원본 gate3_gate3.csv와 비교: 겹침 같음", bool((g["상위5_겹침"].to_numpy() == ro["겹침"].to_numpy()).all()),
        "| ρ 최대 차", float(np.abs(g["스피어만ρ"].to_numpy() - ro["ρ(손계산)"].to_numpy()).max()))
    for tag, lab in [("v2code", "수정본: 그래프 합산 버그만 수정"), ("v2shelter", "수정본: 쉼터 중복만 수정"), ("v2", "수정본: 둘 다 수정")]:
        v5, _ = judge(os.path.join(OUT, f"gate3_access_by_gu_{tag}_review.csv"), lab)
        say("원본과 본값 상위 5 같음:", v5 == o5)
    f = pd.read_csv(os.path.join(OUT, "gate3_friedman.csv"))
    say(f"\n우선 구역 규칙(6장 ①): 프리드먼 p={f['p'].iloc[0]:.3f} ≥ 0.05 → 접근성 순위 상위 5곳 = {sorted(o5)}")
    with open(os.path.join(REV, "E_gate_review.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
