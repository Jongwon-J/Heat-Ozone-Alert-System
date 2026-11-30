"""
검토 D: 프리드먼 검정.
 D1 25구 × 2018~2025 표의 결측·중복, 측정소→구 매핑
 D2 사각지대 시간을 gate1 함수 없이 다시 계산(체감온도 AT 값만 gate1 입력 재사용) → 표·Gate 1 측정소 합계·중앙값 63.0과 대조
 D3 scipy friedmanchisquare vs 순열 검정(연도 안에서 구 값 섞기, 10,000회, 시드 고정)
출력: output/review/D_friedman_review.txt
"""
import os, sys
import numpy as np, pandas as pd
from scipy.stats import friedmanchisquare, rankdata, chi2

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate1_analysis as g1
from review_gate3_common import OUT, REV, SEED

L = []


def say(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); L.append(s)


def friedman_stat(R):
    """R: n×k 블록 내 순위. scipy와 같은 동점 보정 포함."""
    n, k = R.shape
    Rj = R.sum(axis=0)
    c = 12.0 / (n * k * (k + 1)) * (Rj ** 2).sum() - 3 * n * (k + 1)
    return c


def main():
    pd.set_option("display.width", 250)
    tab = pd.read_csv(os.path.join(OUT, "gate3_구별_사각지대_연도별.csv"), index_col=0)
    say("## D1 표 점검")
    say("모양:", tab.shape, "| 결측:", int(tab.isna().sum().sum()), "| 구 이름 중복:", int(tab.columns.duplicated().sum()),
        "| 연도:", tab.index.tolist())
    oz = g1.load_ozone_cached()
    oz = oz[(oz["datetime"].dt.year <= 2025)]
    u = oz[oz["station_type"] == "도시대기"][["station_code", "station_name", "region"]].drop_duplicates()
    u["gu"] = u["region"].str.replace("서울 ", "", regex=False)
    say("도시대기 측정소", len(u), "곳, 구 수", u["gu"].nunique(), "| 측정소명 = 구 이름:", int((u["station_name"] == u["gu"]).sum()), "/", len(u),
        "| 측정소 코드 1개당 region 1개:", bool(u.groupby("station_code")["region"].nunique().max() == 1))
    say("표의 구 집합 = 측정소 구 집합:", set(tab.columns) == set(u["gu"]))
    w = oz[oz["station_type"] == "도시대기"]
    hrs = w[w["datetime"].dt.hour.between(11, 18)].groupby([w["station_code"], w["datetime"].dt.year]).size().unstack()
    say(f"측정소·연도별 라벨 11~18 유효 시간 수: 최소 {int(hrs.min().min())}, 최대 {int(hrs.max().max())} (5~9월 153일×8 = 1,224)")
    low = hrs.stack()[hrs.stack() < 1224 * 0.9]
    say("유효 시간 90% 미만 측정소-연도:", "없음" if low.empty else low.to_dict())

    say("\n## D2 독립 재계산")
    a = g1.load_asos_with_at()                       # AT 값만 재사용 (Gate 1에서 검증된 입력)
    a = a.drop_duplicates("datetime")
    dmax = a.groupby("date")["AT"].max()
    days = pd.date_range(dmax.index.min(), dmax.index.max())
    hot = (dmax.reindex(days) >= 33).fillna(False).to_numpy()
    warn = hot & (np.r_[False, hot[:-1]] | np.r_[hot[1:], False])      # 33℃ 이상 2일 이상 연속인 구간의 모든 날
    warn = pd.Series(warn, index=days)
    x = w[["datetime", "station_code", "O3"]].merge(a[["datetime", "AT"]], on="datetime", how="inner")
    x = x[x["datetime"].dt.hour.between(11, 18) & (x["O3"] >= 0.09)]
    x["warn"] = x["datetime"].dt.normalize().map(warn).fillna(False).astype(bool)
    x = x[~x["warn"] | (x["AT"] < 33)]              # Type A(비특보) + Type B(특보일 & AT<33)
    mine = x.groupby([x["datetime"].dt.year, "station_code"]).size().unstack(fill_value=0)
    mine.columns = u.set_index("station_code").loc[mine.columns, "gu"].to_numpy()
    mine = mine.reindex(index=tab.index, columns=tab.columns, fill_value=0)
    diff = (mine - tab)
    say("독립 재계산 표 vs gate3 표: 다른 칸", int((diff != 0).sum().sum()), "/ 200, 최대 차", int(diff.abs().max().max()))
    say("연도별 25구 합계 (gate3 표):", tab.sum(axis=1).astype(int).to_dict())
    say("연도별 25구 합계 (독립 재계산):", mine.sum(axis=1).astype(int).to_dict())
    st = pd.read_csv(os.path.join(OUT, "gate1_label11_18_station_level.csv"))
    st = st[st["station_type"] == "도시대기"].assign(gu=lambda d: d["station_name"])
    g1tot = st.set_index("gu")["D"].reindex(tab.columns)
    say("Gate 1 측정소별 8년 합계(gate1_label11_18_station_level.D) vs 표의 구별 합: 다른 구", int((g1tot - tab.sum()).abs().gt(0).sum()),
        "| 최대 차", float((g1tot - tab.sum()).abs().max()))
    sm = pd.read_csv(os.path.join(OUT, "gate1_label11_18_summary.csv"))
    urb = float(sm[(sm["window"] == "11-18") & (sm["shift_h"] == 0)]["m3_urban_D"].iloc[0])
    say(f"구별 연평균 중앙값: {tab.mean().median():.2f}시간 (Gate 1 요약 m3_urban_D = {urb:.2f})")
    say(f"구별 연평균 범위 {tab.mean().min():.2f} ~ {tab.mean().max():.2f}")
    y1 = pd.read_csv(os.path.join(OUT, "gate1_label11_18_by_year.csv"))
    say("참고: Gate 1 연도별 표(gate1_label11_18_by_year)는 서울 전체 방식1·2·3 값이라 구별 합과 직접 같을 수 없음 → 측정소 합계·중앙값으로 대조")
    m3 = tab.median(axis=1)
    say("연도별 25구 중앙값:", m3.to_dict(), "| Gate 1 방식3(40곳 중앙값):", y1.set_index("year")["m3_stmedian_D"].to_dict())

    say("\n## D3 프리드먼 + 순열 검정")
    M = tab.to_numpy(float)
    stat, p = friedmanchisquare(*[M[:, j] for j in range(M.shape[1])])
    n, k = M.shape
    R = np.vstack([rankdata(r) for r in M])
    ties = sum((np.unique(r, return_counts=True)[1] ** 3 - np.unique(r, return_counts=True)[1]).sum() for r in M)
    corr = 1 - ties / (n * (k ** 3 - k))
    my = friedman_stat(R) / corr
    say(f"scipy: χ²={stat:.4f}, p={p:.4f}, W={stat/(n*(k-1)):.4f} | 손 계산(동점 보정 {corr:.5f}) χ²={my:.4f}, p={chi2.sf(my, k-1):.4f}")
    rng = np.random.default_rng(SEED)
    B = 10000
    obs = friedman_stat(R)                       # 블록 내 순열에서 동점 보정은 상수라 보정 전 통계량으로 비교해도 같음
    cnt = 0
    for _ in range(B):
        Rp = np.vstack([rng.permutation(r) for r in R])
        cnt += friedman_stat(Rp) >= obs - 1e-12
    pp = (cnt + 1) / (B + 1)
    se = np.sqrt(pp * (1 - pp) / B)
    say(f"순열 검정 (연도 안에서 구 값 섞기, {B:,}회, 시드 {SEED}): p = {pp:.4f} (±{1.96*se:.4f}) → 판정 {'p<0.05' if pp < 0.05 else 'p≥0.05'} (scipy와 같은 쪽: {(pp < 0.05) == (p < 0.05)})")
    with open(os.path.join(REV, "D_friedman_review.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
