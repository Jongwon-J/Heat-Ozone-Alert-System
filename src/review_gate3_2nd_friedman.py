"""
Gate 3 2차 검토: 프리드먼 검정 결측 민감도 (원본 gate3_friedman.py와 같은 정의, 결측 처리만 바꿔 본다).
 - 측정소·연도별 라벨 11~18 유효 시간(오존·ASOS 병합 후) 수
 - 변형: (a) 원본 (b) 유효시간 비율로 보정(전 측정소-연도 D × 1224/유효) (c) 90% 미만만 보정
         (d) 90% 미만 측정소-연도가 있는 구(측정소)를 통째로 제외 (e) 90% 미만 칸이 있는 연도(블록)를 제외
         (f) 90% 미만 칸을 NaN으로 두고 그 칸만 해당 연도 25구 중앙값 순위로 대체하지 않고, 결측 블록 제외 대신 Skillings-Mack 근사는 생략
 - Kendall's W 공식 확인 (동점 보정 χ² / (n(k−1)) vs 순위합 직접 계산)
출력: output/review/friedman_sensitivity_2nd_review.csv, output/review/friedman_2nd_review.txt
"""
import os, sys
import numpy as np, pandas as pd
from scipy.stats import friedmanchisquare, rankdata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate1_analysis as g1

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REV = os.path.join(ROOT, "output", "review")
FULL = 153 * 8
L = []


def say(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); L.append(s)


def fried(wide, name):
    c = wide.dropna(axis=0, how="any")
    st, p = friedmanchisquare(*[c[k].values for k in c.columns])
    n, k = c.shape
    W = st / (n * (k - 1))
    # 동점 보정 없는 W (순위합 직접)
    R = np.vstack([rankdata(r) for r in c.values])
    S = ((R.sum(0) - n * (k + 1) / 2) ** 2).sum()
    W0 = 12 * S / (n ** 2 * (k ** 3 - k))
    return {"변형": name, "블록(연도) n": n, "구 k": k, "chi2": st, "p": p, "W(scipy χ²/(n(k-1)))": W, "W(동점보정 없음)": W0,
            "판정": "p<0.05" if p < 0.05 else "p≥0.05"}


def main():
    oz = g1.load_ozone_cached()
    oz = oz[(oz["datetime"].dt.year <= 2025) & (oz["station_type"] == "도시대기")]
    gu = oz[["station_code", "region"]].drop_duplicates().assign(gu=lambda d: d["region"].str.replace("서울 ", "", regex=False))
    asos = g1.load_asos_with_at()
    _, _, warn = g1.heatwave_days(asos)
    m = g1.flags(g1.merge_shift(oz, asos, warn, 0), (11, 18))
    w = m[m["hour"].between(11, 18)].copy()
    w["year"] = w["datetime"].dt.year
    t = w.groupby(["station_code", "year"]).agg(D=("D", "sum"), n=("D", "size")).reset_index().merge(gu[["station_code", "gu"]], on="station_code")
    D = t.pivot(index="year", columns="gu", values="D").astype(float)
    N = t.pivot(index="year", columns="gu", values="n")
    # ASOS 쪽 결측: 측정소와 무관하게 빠지는 시간
    a_hours = asos[asos["datetime"].dt.hour.between(11, 18) & asos["datetime"].dt.month.between(5, 9)]
    say("ASOS AT 유효 시간(라벨 11~18, 5~9월) 연도별:", a_hours.groupby(a_hours["datetime"].dt.year).size().to_dict())
    orig = pd.read_csv(os.path.join(ROOT, "output", "gate3_구별_사각지대_연도별.csv"), index_col=0)
    say("원본 표와 일치:", bool((orig.reindex(columns=D.columns).values == D.values).all()))
    say("병합 후 유효 시간: 최소", int(N.min().min()), "최대", int(N.max().max()))
    low = N < FULL * 0.9
    say("병합 후 90% 미만 측정소-연도:", int(low.sum().sum()), {f"{g}-{y}": int(N.loc[y, g]) for y, g in zip(*np.where(low)) for y, g in [(N.index[y], N.columns[g])]})
    say("해당 칸의 D 값:", {f"{N.columns[j]}-{N.index[i]}": int(D.iloc[i, j]) for i, j in zip(*np.where(low.values))})

    rows = [fried(D, "a 원본")]
    rows.append(fried(D * FULL / N, "b 전 칸 유효시간 비율 보정"))
    Dc = D.copy(); Dc[low] = (D * FULL / N)[low]
    rows.append(fried(Dc, "c 90% 미만 칸만 비율 보정"))
    bad_gu = low.any(axis=0)
    rows.append(fried(D.loc[:, ~bad_gu], f"d 90% 미만 있는 구 {int(bad_gu.sum())}곳 제외"))
    rows.append(fried(D.where(~low), "e 90% 미만 칸 있는 연도 제외"))
    # f: 순위 기반 — 결측 칸을 그 연도 안 중간 순위로 (Skillings–Mack 비슷한 보수적 처리)
    Dm = D.where(~low)
    Df = Dm.apply(lambda r: r.fillna(r.median()), axis=1)
    rows.append(fried(Df, "f 90% 미만 칸을 그 해 25구 중앙값으로 대체"))
    # g: 연도 하나씩 빼기(leave-one-year-out)
    for y in D.index:
        rows.append(fried(D.drop(index=y), f"g {y}년 제외"))
    R = pd.DataFrame(rows)
    pd.set_option("display.width", 250)
    say(R.round(4).to_string())
    say("p 범위:", round(R["p"].min(), 4), "~", round(R["p"].max(), 4), "| p<0.05인 변형:", R.loc[R["p"] < 0.05, "변형"].tolist())
    R.to_csv(os.path.join(REV, "friedman_sensitivity_2nd_review.csv"), index=False, encoding="utf-8-sig")
    # 동점 정도
    ties = sum(int((pd.Series(r).value_counts() > 1).sum()) for r in D.values)
    say("연도 안 동점 묶음 수(8개 연도 합):", ties)
    with open(os.path.join(REV, "friedman_2nd_review.txt"), "w") as f:
        f.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
