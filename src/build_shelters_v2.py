"""
build_shelters.py 검토 수정본 (2026-11-30 독립 검토). 원본은 그대로 두고 새 파일로 둔다.

수정 1건: 전용 쉼터 '추가 9곳' 중 7곳(영등포 1·2호점, 종로 1·2·3호점, 강북노동자복지관, 서울시노동자복지관)은
정제본에 이미 '복지·문화·체육시설'로 들어 있다(같은 도로명주소, 좌표 0~38m). 원본은 이를 다시 추가해 같은 시설을 두 번 셌다.
→ 쉼터자료_안내.md의 '좌표·주소로 중복 제거 후 합친다' 규칙대로, 정제본 기준 집합에 50m 이내·같은 도로명주소인 시설이 있으면
  새로 추가하지 않고 그 정제본 행을 전용 쉼터(전용=True)로 표시한다. 나머지 규칙(기준·P1·P2·P4·P5·D2 정의)은 바꾸지 않는다.
출력: output/review/shelters_base_v2_review.csv
"""
import glob, os, re, sys
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_shelters as b0
from review_gate3_common import SH, REV

OUT = os.path.join(REV, "shelters_base_v2_review.csv")
DUP_M = 50.0


def road(s):
    """도로명주소에서 '도로명 + 건물번호'만 남김 (괄호·시도·구·공백 제거)."""
    s = re.sub(r"\(.*?\)", "", str(s))
    m = re.search(r"([가-힣0-9]+(?:로|길)\s*[0-9가-힣]*?(?:길)?)\s*(지하\s*)?([0-9]+(?:-[0-9]+)?)", s)
    return (m.group(1).replace(" ", "") + m.group(3)) if m else None


def main():
    y = pd.read_csv(os.path.join(SH, "냉방매칭_결과.csv"))
    y = y[y["쉼터명칭"] != "휴서울이동노동자북창쉼터"]
    y = y.assign(source="무더위쉼터", x=y["X_5186"].astype(float), y=y["Y_5186"].astype(float))
    y["전용"] = y["시설구분2"].eq("특수근로자 쉼터")
    ybase = (y["전구간개방"] == "Y") & (y["평일운영일수"] >= 4)

    m = pd.read_csv(sorted(glob.glob(os.path.join(SH, "raw", "mois_shelters_*.csv")))[-1], dtype=str)
    m = m[m["ARCD"].str[:2] == "11"]
    rows, log = [], []
    for lst, nm in b0.NEW.items():
        r = m[m["RSTR_NM"] == nm].iloc[0]
        x, yy = b0.TO5186.transform(float(r["LO"]), float(r["LA"]))
        d = np.hypot(y["x"] - x, y["y"] - yy)
        cand = y[ybase & (d <= DUP_M)]
        ra = road(r["RN_DTL_ADRES"]) if isinstance(r["RN_DTL_ADRES"], str) else None
        same = cand[cand["도로명주소"].map(road) == ra] if ra else cand.iloc[0:0]
        if len(same):
            y.loc[same.index, "전용"] = True
            log.append(f"중복: {lst} = 정제본 '{same.iloc[0]['쉼터명칭']}' ({d[same.index].min():.1f}m) → 추가하지 않고 전용 표시")
            continue
        rows.append({"쉼터명칭": lst, "도로명주소": r["RN_DTL_ADRES"], "시설구분2": "특수근로자 쉼터", "source": "전용쉼터목록",
                     "전구간개방": "Y", "일부개방": "Y", "평일운영일수": 5, "에어컨대수": pd.to_numeric(r["COLR_HOLD_ARCNDTN"]),
                     "x": x, "y": yy, "전용": True})
        log.append(f"추가: {lst} (정제본 최근접 {d[ybase].min():.0f}m)")
    new = pd.DataFrame(rows)

    e = pd.read_csv(os.path.join(SH, "이마트24_서울.csv"))
    e = e[e["상권업종소분류명"] == "편의점"]
    ex, ey = b0.TO5186.transform(e["경도"].to_numpy(), e["위도"].to_numpy())
    emart = pd.DataFrame({"쉼터명칭": e["상호명"], "도로명주소": e["도로명주소"], "시설구분2": "민간(이마트24)",
                          "source": "이마트24", "x": ex, "y": ey, "전용": False})

    s = pd.concat([y, new, emart], ignore_index=True)
    pub = s["source"] != "이마트24"
    full = s["전구간개방"].eq("Y"); part = s["일부개방"].eq("Y"); days = s["평일운영일수"]
    s["set_base"] = pub & full & (days >= 4)
    s["set_P1"] = pub & part & (days >= 4)
    s["set_P2"] = pub & full & (days == 5)
    s["set_P4"] = s["set_base"] & ~s["전용"]
    s["set_P5"] = s["set_base"] | ~pub
    s["set_D2"] = s["set_base"] & ~(s["에어컨대수"] == 0)
    keep = ["쉼터명칭", "도로명주소", "시설구분2", "source", "전용", "전구간개방", "일부개방", "평일운영일수", "에어컨대수",
            "x", "y"] + [c for c in s.columns if c.startswith("set_")]
    s[keep].to_csv(OUT, index=False, encoding="utf-8-sig")
    print("\n".join(log))
    print(s[[c for c in s.columns if c.startswith("set_")]].sum().to_string())
    print("전용 쉼터(기준 집합):", int((s["set_base"] & s["전용"]).sum()))


if __name__ == "__main__":
    main()
