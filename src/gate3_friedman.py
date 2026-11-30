"""
확정안 v26 6장 ①: 구별 사각지대 시간이 구마다 실제로 다른가 (프리드먼 검정).
Gate 1과 같은 함수·정의를 그대로 쓴다 (gate1_analysis: 오존 ≥0.09, 특보 미발령 A + 특보일 AT<33 B, 라벨 11~18).
도시대기 측정소 25곳(구별 1곳) × 2018~2025 연도별 사각지대(D) 시간 → 연도를 묶음(block)으로 두고 구를 비교.
출력: output/gate3_구별_사각지대_연도별.csv, output/gate3_friedman.csv
"""
import os, sys
import numpy as np, pandas as pd
from scipy.stats import friedmanchisquare

sys.path.insert(0, os.path.dirname(__file__))
import gate1_analysis as g1

OUT = g1.OUT


def main():
    oz = g1.load_ozone_cached()
    oz = oz[(oz["datetime"].dt.year <= 2025) & (oz["station_type"] == "도시대기")]
    gu = oz[["station_code", "region"]].drop_duplicates().assign(gu=lambda d: d["region"].str.replace("서울 ", "", regex=False))
    asos = g1.load_asos_with_at()
    _, _, warn = g1.heatwave_days(asos)
    m = g1.flags(g1.merge_shift(oz, asos, warn, 0), (11, 18))
    w = m[m["hour"].between(11, 18)].copy()
    w["year"] = w["datetime"].dt.year
    t = w.groupby(["station_code", "year"])["D"].sum().reset_index().merge(gu[["station_code", "gu"]], on="station_code")
    wide = t.pivot(index="year", columns="gu", values="D")
    wide.to_csv(os.path.join(OUT, "gate3_구별_사각지대_연도별.csv"), encoding="utf-8-sig")
    complete = wide.dropna()                      # 8개 연도 모두 있는 경우만 (결측 연도는 블록에서 제외)
    stat, p = friedmanchisquare(*[complete[c].values for c in complete.columns])
    n, k = complete.shape
    W = stat / (n * (k - 1))                      # Kendall's W
    mean = wide.mean().sort_values(ascending=False)
    res = pd.DataFrame([{"검정": "Friedman", "구 수(k)": k, "연도 수(n)": n, "chi2": stat, "p": p, "Kendall_W": W,
                         "구별_연평균_최소": mean.min(), "구별_연평균_중앙값": mean.median(), "구별_연평균_최대": mean.max(),
                         "판정": "2×2 사용 (p<0.05)" if p < 0.05 else "서울 공통 위험 (접근성만으로 우선 구역)"}])
    res.to_csv(os.path.join(OUT, "gate3_friedman.csv"), index=False, encoding="utf-8-sig")
    print(res.T.to_string())
    print("\n구별 연평균 사각지대 시간 (2018~2025):")
    print(mean.round(2).to_string())
    return mean


if __name__ == "__main__":
    main()
