"""
서울 무더위쉼터 정제본(윤서) ↔ 행정안전부 무더위쉼터 API(냉방기 보유) 매칭.
입력: data/Shelter/무더위쉼터_정제_검수.xlsx (정제본 시트), data/Shelter/raw/mois_shelters_*.csv (최신)
출력: data/Shelter/냉방매칭_결과.csv, output/냉방매칭_보고.md
매칭 규칙(사전 고정): ① 이름(공백·괄호·기호 제거) 같고 거리 300m 이내 중 가장 가까운 곳
                     ② ①이 없으면 50m 이내에서 이름 유사도 0.5 이상 중 가장 비슷한 곳
"""
import glob, os, re, difflib
import numpy as np, pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SH = os.path.join(ROOT, "data", "Shelter")
norm = lambda s: re.sub(r"[\s\(\)\[\]·・\-_.,]", "", str(s))

def haversine(la1, lo1, la2, lo2):
    la1, lo1, la2, lo2 = map(np.radians, (la1, lo1, la2, lo2))
    a = np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371000 * np.arcsin(np.sqrt(a))

def main():
    src = sorted(glob.glob(os.path.join(SH, "raw", "mois_shelters_*.csv")))[-1]
    m = pd.read_csv(src, dtype=str)
    m = m[m["ARCD"].str[:2] == "11"].copy()                       # 서울
    m["ac"] = pd.to_numeric(m["COLR_HOLD_ARCNDTN"], errors="coerce")
    m["fan"] = pd.to_numeric(m["COLR_HOLD_ELEFN"], errors="coerce")
    m["n"] = m["RSTR_NM"].map(norm)
    ML, MO = m["LA"].astype(float).values, m["LO"].astype(float).values

    y = pd.read_excel(os.path.join(SH, "무더위쉼터_정제_검수.xlsx"), sheet_name="정제본")
    y["n"] = y["쉼터명칭"].map(norm)
    out = []
    for _, r in y.iterrows():
        d = haversine(float(r["위도"]), float(r["경도"]), ML, MO)
        j, how = None, None
        same = m["n"].values == r["n"]
        if same.any():
            k = np.where(same)[0][np.argmin(d[same])]
            if d[k] <= 300: j, how = k, "이름일치_300m"
        if j is None:
            near = np.where(d <= 50)[0]
            if len(near):
                sc = [difflib.SequenceMatcher(None, r["n"], m["n"].values[k]).ratio() for k in near]
                b = int(np.argmax(sc))
                if sc[b] >= 0.5: j, how = near[b], "50m_이름유사"
        if j is None:
            out.append((None, None, None, None, None, None)); continue
        out.append((how, round(float(d[j]), 1), m["RSTR_NM"].values[j], m["RSTR_FCLTY_NO"].values[j], m["ac"].values[j], m["fan"].values[j]))
    y[["매칭방법", "매칭거리m", "행안부_쉼터명", "행안부_시설번호", "에어컨대수", "선풍기대수"]] = pd.DataFrame(out, index=y.index)
    y["냉방판정"] = np.select(
        [y["매칭방법"].isna(), (y["에어컨대수"] > 0), (y["에어컨대수"] == 0) & (y["선풍기대수"] > 0)],
        ["미매칭", "에어컨있음", "에어컨0_선풍기만"], default="에어컨0_선풍기0(미입력 의심)")
    y.drop(columns=["n"]).to_csv(os.path.join(SH, "냉방매칭_결과.csv"), index=False, encoding="utf-8-sig")

    base = y[(y["전구간개방"] == "Y") & (y["평일운영일수"] >= 4)]
    y["구"] = y["도로명주소"].str.extract(r"서울특별시\s+(\S+구)")
    b = y.loc[base.index]
    lines = [f"# 냉방 매칭 보고 (행안부 자료: {os.path.basename(src)}, 서울 {len(m)}곳)\n",
             "| 집합 | 쉼터 수 | 매칭 | 매칭률 |", "|---|---|---|---|"]
    for nm, df in [("정제본 전체", y), ("기준 집합 (10~18시 전부·평일 4일+)", b)]:
        k = df["매칭방법"].notna().sum()
        lines.append(f"| {nm} | {len(df)} | {k} | {k/len(df)*100:.1f}% |")
    lines += ["", "## 기준 집합 냉방 판정", "| 판정 | 곳 |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in b["냉방판정"].value_counts().items()]
    lines += ["", "## 기준 집합 구별 '에어컨 0' 비율 (입력 관행 점검)", "| 구 | 쉼터 | 에어컨0 | 비율 |", "|---|---|---|---|"]
    gg = b.assign(z=b["에어컨대수"] == 0).groupby("구").agg(n=("z", "size"), z=("z", "sum"))
    gg["r"] = gg["z"] / gg["n"]
    for gu, r in gg.sort_values("r", ascending=False).iterrows():
        lines.append(f"| {gu} | {r.n} | {r.z} | {r.r*100:.0f}% |")
    lines += ["", "## 미매칭 시설구분", "| 시설구분2 | 곳 |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in b.loc[b["매칭방법"].isna(), "시설구분2"].value_counts().items()]
    with open(os.path.join(ROOT, "output", "냉방매칭_보고.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))

if __name__ == "__main__":
    main()
