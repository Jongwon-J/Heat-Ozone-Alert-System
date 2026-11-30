"""
확정안 v26 3장 규칙으로 계산용 쉼터 목록을 만든다 (냉방 필터는 2026-11-30 결정으로 기본에서 제외, D2 진단으로만 사용).
입력: data/Shelter/냉방매칭_결과.csv (정제본 + 냉방 매칭), data/Shelter/이동노동자전용쉼터_목록_v3.xlsx,
      data/Shelter/raw/mois_shelters_*.csv (신규 전용 쉼터 좌표), data/Shelter/이마트24_서울.csv
출력: data/Shelter/shelters_base.csv  (x, y = EPSG:5186, set_* = 시나리오별 포함 여부)

- 기준(set_base): 정제본 중 평일 10~18시 전부 개방 & 평일 운영일수 4일 이상
- 전용 쉼터: 30곳 목록 중 정제본에 없는 곳을 행안부 자료 좌표로 추가. 북창쉼터는 청계쉼터로 이전(2026-11-02) → 북창 행을 청계로 교체
- P1: 일부라도 개방 / P2: 평일 5일 전부 / P4: 전용 쉼터 제외 / P5: + 이마트24(편의점 분류) / D2: 에어컨 0대 제외
"""
import glob, os
import numpy as np, pandas as pd
from pyproj import Transformer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SH = os.path.join(ROOT, "data", "Shelter")
TO5186 = Transformer.from_crs(4326, 5186, always_xy=True)

# 30곳 목록 중 정제본(서울시 무더위쉼터)에 없는 전용 쉼터 → 행안부 자료의 쉼터명으로 좌표를 가져옴
NEW = {  # 목록 쉼터명: 행안부 RSTR_NM
    "청계쉼터": "휴서울이동노동자청계쉼터",
    "가산쉼터": "휴서울이동노동자가산쉼터",
    "영등포 1호점": "노동자종합지원센터",
    "영등포 2호점": "이동노동자쉼터2호점",
    "종로 1호점": "종로구민회관이동노동자쉼터",
    "종로 2호점": "올림픽기념국민생활관이동노동자쉼터",
    "종로 3호점": "종로문화체육센터이동노동자쉼터",
    "강북노동자복지관": "강북노동자복지관쉼터",
    "서울시노동자복지관": "서울시노동자복지관쉼터",
}


def main():
    y = pd.read_csv(os.path.join(SH, "냉방매칭_결과.csv"))
    y = y[y["쉼터명칭"] != "휴서울이동노동자북창쉼터"]          # 청계쉼터로 이전
    y = y.assign(source="무더위쉼터", x=y["X_5186"].astype(float), y=y["Y_5186"].astype(float))
    y["전용"] = y["시설구분2"].eq("특수근로자 쉼터")

    m = pd.read_csv(sorted(glob.glob(os.path.join(SH, "raw", "mois_shelters_*.csv")))[-1], dtype=str)
    m = m[m["ARCD"].str[:2] == "11"]
    rows = []
    for lst, nm in NEW.items():
        r = m[m["RSTR_NM"] == nm]
        assert len(r) >= 1, nm
        r = r.iloc[0]
        x, yy = TO5186.transform(float(r["LO"]), float(r["LA"]))
        rows.append({"쉼터명칭": lst, "도로명주소": r["RN_DTL_ADRES"], "시설구분2": "특수근로자 쉼터", "source": "전용쉼터목록",
                     "전구간개방": "Y", "일부개방": "Y", "평일운영일수": 5, "에어컨대수": pd.to_numeric(r["COLR_HOLD_ARCNDTN"]),
                     "x": x, "y": yy, "전용": True})
    new = pd.DataFrame(rows)

    e = pd.read_csv(os.path.join(SH, "이마트24_서울.csv"))
    e = e[e["상권업종소분류명"] == "편의점"]
    ex, ey = TO5186.transform(e["경도"].to_numpy(), e["위도"].to_numpy())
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
    s[keep].to_csv(os.path.join(SH, "shelters_base.csv"), index=False, encoding="utf-8-sig")
    print(s[[c for c in s.columns if c.startswith("set_")]].sum().to_string())
    print("전용 쉼터(기준 집합):", int((s["set_base"] & s["전용"]).sum()))


if __name__ == "__main__":
    main()
