"""
검토 B: 쉼터 목록이 확정안 v26 3장(+2026-11-30 팀 결정) 규칙대로 만들어졌는지 독립 확인.
- 냉방매칭_결과.csv가 아니라 정제본 xlsx에서 직접 다시 만든다.
- 원본 shelters_base.csv(행 단위)와 비교한다.
출력: output/review/B_shelters_review.txt, output/review/B_new9_review.csv, output/review/B_dedicated_map_review.csv
"""
import os, re, sys
import numpy as np, pandas as pd, geopandas as gpd
from pyproj import CRS, Transformer
from shapely import points

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from review_gate3_common import SH, REV, seoul_gu_from_geojson

TO5186 = Transformer.from_crs(4326, 5186, always_xy=True)
LINES = []


def say(*a):
    s = " ".join(str(x) for x in a); print(s); LINES.append(s)


def hm(s):
    s = str(s)
    h, m = s.split(":")
    return int(h) * 60 + int(m)


def covers_10_18(start, end):
    a, b = hm(start), hm(end)
    if b <= a:            # 익일 종료(예: 08:00~03:00)
        b += 1440
    return a <= 600 and b >= 1080


def norm_addr(s):
    s = str(s)
    s = re.sub(r"\(.*?\)", "", s)
    s = re.sub(r"서울특별시|서울", "", s)
    s = re.sub(r"\S+구\s", "", s)
    s = re.sub(r"\d+층|\d+호|지하", "", s)
    return re.sub(r"[\s,]", "", s)


def main():
    gu = seoul_gu_from_geojson()
    seoul = gu.union_all()
    # ---------------- B1 ----------------
    y = pd.read_excel(os.path.join(SH, "무더위쉼터_정제_검수.xlsx"), sheet_name="정제본")
    say("## B1 기준 집합")
    say("정제본 행 수:", len(y))
    cov = np.array([covers_10_18(a, b) for a, b in zip(y["기본운영_시작시간"], y["기본운영_종료시간"])])
    wd = y["기본운영_요일"].astype(str).map(lambda s: sum(d in s.split(",") for d in "월화수목금"))
    say("전구간개방 플래그 vs 시간 재계산 불일치:", int(((y["전구간개방"] == "Y") != cov).sum()))
    say("평일운영일수 vs 요일 재계산 불일치:", int((wd != y["평일운영일수"]).sum()))
    part = np.array([max(hm(a), 600) < min(hm(b) + (1440 if hm(b) <= hm(a) else 0), 1080)
                     for a, b in zip(y["기본운영_시작시간"], y["기본운영_종료시간"])])
    say("일부개방 플래그 vs 재계산 불일치:", int(((y["일부개방"] == "Y") != part).sum()))
    base0 = y[(y["전구간개방"] == "Y") & (y["평일운영일수"] >= 4)]
    say("정제본 기준 집합(전구간개방=Y & 평일≥4):", len(base0), "(기대 1,044)")
    cm = pd.read_csv(os.path.join(SH, "냉방매칭_결과.csv"))
    key = ["원본행번호", "쉼터명칭", "X_5186", "Y_5186", "전구간개방", "일부개방", "평일운영일수"]
    same = cm[key].reset_index(drop=True).equals(y[key].reset_index(drop=True))
    say("냉방매칭_결과.csv 핵심 열이 정제본과 같은가:", same)

    # ---------------- B2 ----------------
    say("\n## B2 북창 제거·전용 쉼터 9곳 추가")
    s = pd.read_csv(os.path.join(SH, "shelters_base.csv"))
    say("shelters_base 기준 집합:", int(s["set_base"].sum()), "(기대 1,052)")
    bc = base0["쉼터명칭"].eq("휴서울이동노동자북창쉼터").sum()
    say("북창쉼터가 정제본 기준 집합에 있던 수:", int(bc), "/ shelters_base에 남은 수:", int(s["쉼터명칭"].str.contains("북창").sum()))
    lst = pd.read_excel(os.path.join(SH, "이동노동자전용쉼터_목록_v3.xlsx"), sheet_name="목록")
    m = pd.read_csv(sorted(__import__("glob").glob(os.path.join(SH, "raw", "mois_shelters_*.csv")))[-1], dtype=str)
    m = m[m["ARCD"].str[:2] == "11"]
    NEW = {"청계쉼터": ("휴서울이동노동자청계쉼터", "종로구"), "가산쉼터": ("휴서울이동노동자가산쉼터", "금천구"),
           "영등포 1호점": ("노동자종합지원센터", "영등포구"), "영등포 2호점": ("이동노동자쉼터2호점", "영등포구"),
           "종로 1호점": ("종로구민회관이동노동자쉼터", "종로구"), "종로 2호점": ("올림픽기념국민생활관이동노동자쉼터", "종로구"),
           "종로 3호점": ("종로문화체육센터이동노동자쉼터", "종로구"), "강북노동자복지관": ("강북노동자복지관쉼터", "마포구"),
           "서울시노동자복지관": ("서울시노동자복지관쉼터", "영등포구")}
    new = s[s["source"] == "전용쉼터목록"]
    say("추가된 전용 쉼터 수:", len(new), "이름:", ", ".join(new["쉼터명칭"]))
    bx = s.loc[s["set_base"] & (s["source"] == "무더위쉼터"), ["x", "y"]].to_numpy()
    rows = []
    for nm, (mn, g) in NEW.items():
        L = lst[lst["쉼터명"] == nm].iloc[0]
        r = m[m["RSTR_NM"] == mn]
        R = r.iloc[0]
        mois_addr = R["RN_DTL_ADRES"] if isinstance(R["RN_DTL_ADRES"], str) else f"(도로명 없음) 위치설명={R['DTL_POSITION']}"
        la, lo = float(R["LA"]), float(R["LO"])
        x, yy = TO5186.transform(lo, la)
        row = s[(s["쉼터명칭"] == nm) & (s["source"] == "전용쉼터목록")].iloc[0]
        a1, a2 = norm_addr(L["주소"]), norm_addr(R["RN_DTL_ADRES"]) if isinstance(R["RN_DTL_ADRES"], str) else ""
        addr_ok = bool(a2) and (a2.startswith(a1[:max(4, len(a1) - 2)]) or a1 in a2 or a2 in a1)
        if not addr_ok and not a2:
            addr_ok = str(R["DTL_POSITION"]) in str(L["주소"])
        in_gu = gu.loc[gu["gu"] == g, "geometry"].iloc[0].contains(points(row["x"], row["y"]))
        gu_at = gu.loc[gu.contains(points(row["x"], row["y"])), "gu"].tolist()
        dd = np.hypot(bx[:, 0] - row["x"], bx[:, 1] - row["y"])
        dn = dd.min()
        twin = s.loc[s["set_base"] & (s["source"] == "무더위쉼터")].iloc[int(dd.argmin())]
        rows.append({"정제본_최근접쉼터": twin["쉼터명칭"], "정제본_최근접_시설구분2": twin["시설구분2"],
                     "정제본_최근접_주소": twin["도로명주소"],"목록명": nm, "목록주소": L["주소"], "목록판정": L["10~18시 평일 전부 개방 판정"], "행안부명": mn, "행안부_동명수": len(r),
                     "행안부주소": mois_addr, "주소일치": addr_ok, "기대구": g, "좌표가_속한구": ",".join(gu_at), "구경계안": bool(in_gu),
                     "좌표재변환차m": float(np.hypot(x - row["x"], yy - row["y"])), "가장가까운_정제본쉼터m": round(float(dn), 1),
                     "에어컨대수(행안부)": row["에어컨대수"]})
    nd = pd.DataFrame(rows)
    nd.to_csv(os.path.join(REV, "B_new9_review.csv"), index=False, encoding="utf-8-sig")
    say(nd.drop(columns=["목록주소", "행안부주소", "정제본_최근접_주소"]).to_string())
    dup = nd[nd["가장가까운_정제본쉼터m"] <= 50]
    say(f"→ 정제본 기준 집합에 이미 같은 시설(50m 이내·같은 주소)이 있는 '새' 쉼터: {len(dup)}곳 ({', '.join(dup['목록명'])})")
    say(f"→ 중복을 빼면 기준 집합 = 1,044 − 북창 1 + {len(nd) - len(dup)} = {1044 - 1 + len(nd) - len(dup)}")
    for _, r in nd.iterrows():
        say(f"  {r['목록명']}: 목록='{r['목록주소']}' | 행안부='{r['행안부주소']}'")

    # 목록 30곳이 각각 기준 집합에 정확히 한 번씩 들어갔는지 (정제본 매핑은 주소·이름 대조로 수기 지정)
    MAP = {"서초쉼터": "휴서울이동노동자서초쉼터", "합정쉼터": "휴서울이동노동자합정쉼터", "상암쉼터": "휴서울이동노동자상암쉼터",
           "종각역쉼터": "휴서울이동노동자종각역쉼터", "사당역쉼터": "휴서울이동노동자사당역쉼터", "구로쉼터": "휴서울이동노동자구로쉼터",
           "서대문 쉼터": "휴서대문이동노동자쉼터", "강남 1호점": "이동노동자쉼터(강남취창업허브센터후면)",
           "강남 2호점": "이동노동자쉼터(파이낸스센터후면)", "강남 3호점": "이동노동자쉼터(무역센터남문이륜차주차장)",
           "강남 4호점": "이동노동자쉼터(수서역2번출구앞)", "강남 5호점": "이동노동자쉼터(논현점)",
           "강서 1호점": "강서구플랫폼노동자쉼터1호점", "강서 2호점": "강서구플랫폼노동자쉼터2호점",
           "관악 포레스트": "관악더포레스트(ForRest)(이동노동자쉼터)", "광진 쉼터": "광진구이동노동자쉼터", "도봉 쉼터": "도봉구이동노동자쉼터",
           "성동 필수·플랫폼 노동자 쉼터": "성동필수플랫폼노동자쉼터", "용산 쉼터": "용산구노동자종합지원센터",
           "중랑 1호점": "중랑구이동노동자쉼터1호점", "중랑 2호점": "중랑구이동노동자쉼터2호점"}
    MAP.update({k: k for k in NEW})
    mp = []
    for _, L in lst.iterrows():
        nm = MAP.get(L["쉼터명"])
        hit = s[s["쉼터명칭"] == nm]
        mp.append({"목록명": L["쉼터명"], "목록판정": L["10~18시 평일 전부 개방 판정"], "shelters_base명": nm, "행수": len(hit),
                   "기준집합": bool(hit["set_base"].any()) if len(hit) else False, "목록주소": L["주소"],
                   "자료주소": hit["도로명주소"].iloc[0] if len(hit) else None})
    mp = pd.DataFrame(mp)
    mp.to_csv(os.path.join(REV, "B_dedicated_map_review.csv"), index=False, encoding="utf-8-sig")
    say("\n목록 30곳 → shelters_base 대응 (행수≠1이거나 판정과 기준집합 포함이 다른 곳):")
    bad = mp[(mp["행수"] != 1) | ((mp["목록판정"] == "통과") != mp["기준집합"])]
    say(bad.to_string() if len(bad) else "  없음 (30곳 모두 1행, 통과 28곳 = 기준 집합 포함, 제외 2곳 = 미포함)")
    extra = s[s["set_base"] & s["전용"] & ~s["쉼터명칭"].isin(MAP.values())]
    say("목록 30곳에 없는데 '전용'으로 표시된 기준 집합 쉼터:", len(extra), "→", ", ".join(extra["쉼터명칭"]))
    say("기준 집합 내 전용 쉼터 수:", int((s["set_base"] & s["전용"]).sum()))
    # 정제본 전용 쉼터 중 목록 주소와 문자열이 다른 곳 (같은 시설인지 행안부 좌표로 거리 확인)
    say("\n정제본 쪽 전용 쉼터: 목록 주소와 다른 경우 행안부 동일명 좌표와의 거리")
    for _, r in mp[mp["목록명"].isin([k for k in MAP if k not in NEW])].iterrows():
        a1, a2 = norm_addr(r["목록주소"]), norm_addr(r["자료주소"])
        if a1 and a2 and (a1 in a2 or a2 in a1):
            continue
        row = s[s["쉼터명칭"] == r["shelters_base명"]].iloc[0]
        mm = m[m["RSTR_NM"] == r["shelters_base명"]]
        d = np.nan
        if len(mm):
            x, yy = TO5186.transform(float(mm.iloc[0]["LO"]), float(mm.iloc[0]["LA"]))
            d = float(np.hypot(x - row["x"], yy - row["y"]))
        say(f"  {r['목록명']}: 목록='{r['목록주소']}' / 정제본='{r['자료주소']}' / 행안부 동일명 좌표와 {d:.0f}m")

    # ---------------- B3 ----------------
    say("\n## B3 회원제 시설 혼입")
    b = s[s["set_base"]]
    say("기준 집합 시설구분2 분포:", b["시설구분2"].value_counts().to_dict())
    kw = b[b["쉼터명칭"].astype(str).str.contains("경로당|어르신|노인정|사랑방|회원|노인회|노인복지|실버")]
    say("이름에 경로당·어르신·노인 등 포함:", len(kw))
    if len(kw):
        say(kw[["쉼터명칭", "시설구분2", "도로명주소"]].to_string())
    yb = y.set_index("쉼터명칭")
    sp = y[(y["시설구분1"] == "특정계층이용시설") & (y["시설구분2"] == "기타")]
    sp_in = sp[sp["원본행번호"].isin(base0["원본행번호"])]
    say("정제본의 '특정계층이용시설/기타' 행:", len(sp), "그중 기준 집합:", len(sp_in))
    say(sp_in[["쉼터명칭", "도로명주소"]].to_string() if len(sp_in) else "  없음")
    ex = pd.read_excel(os.path.join(SH, "무더위쉼터_정제_검수.xlsx"), sheet_name="제외목록")
    inter = set(ex["원본행번호"]) & set(y["원본행번호"])
    say("제외목록과 정제본의 원본행번호 겹침:", len(inter))

    # ---------------- B4 ----------------
    say("\n## B4 좌표")
    xy = s[["x", "y"]].to_numpy()
    crs = CRS.from_epsg(5186); aou = crs.area_of_use
    bx0, by0 = TO5186.transform([aou.west, aou.east, aou.west, aou.east], [aou.south, aou.south, aou.north, aou.north])
    say(f"EPSG:5186 사용범위(경위도) {aou.bounds} → 투영 x {min(bx0):.0f}~{max(bx0):.0f}, y {min(by0):.0f}~{max(by0):.0f}")
    out5186 = ~((xy[:, 0] >= min(bx0)) & (xy[:, 0] <= max(bx0)) & (xy[:, 1] >= min(by0)) & (xy[:, 1] <= max(by0)))
    say("EPSG:5186 범위 밖 좌표(전체 2,020행):", int(out5186.sum()))
    say("x 범위", xy[:, 0].min().round(0), xy[:, 0].max().round(0), "y 범위", xy[:, 1].min().round(0), xy[:, 1].max().round(0),
        "(x=동향 약 18~21만, y=북향 약 54~56만이면 x/y 순서 정상)")
    pts = points(xy[:, 0], xy[:, 1])
    inside = np.array([seoul.contains(p) for p in pts])
    dout = np.array([0 if i else seoul.distance(p) for i, p in zip(inside, pts)])
    for nm, mask in [("기준 집합", s["set_base"]), ("P1", s["set_P1"]), ("이마트24(편의점)", s["source"] == "이마트24")]:
        mk = mask.to_numpy()
        say(f"{nm}: 서울 경계 밖 {int((~inside & mk).sum())}곳 (경계 밖 최대 거리 {dout[mk].max():.1f}m)")
    if (~inside & s["set_P1"].to_numpy()).any():
        say(s.loc[~inside & s["set_P1"].to_numpy(), ["쉼터명칭", "도로명주소", "x", "y"]].assign(경계밖m=dout[~inside & s["set_P1"].to_numpy()].round(1)).to_string())
    # 정제본 X/Y vs 경위도 재변환 (x=경도 순서 확인)
    ox, oy = TO5186.transform(y["경도"].to_numpy(), y["위도"].to_numpy())
    say("정제본 X_5186/Y_5186 vs (경도,위도) 재변환 차이 최대 m:", round(float(np.hypot(ox - y["X_5186"], oy - y["Y_5186"]).max()), 3))
    for nm, mask in [("기준 집합", s["set_base"]), ("P5 전체", s["set_P5"])]:
        d = s.loc[mask, ["x", "y"]].round(1)
        dup = d.duplicated(keep=False)
        say(f"{nm}: 좌표 완전 중복 행 {int(dup.sum())} (그룹 {d[dup].drop_duplicates().shape[0]})")
    bb = s[s["set_base"]]
    d = bb.assign(k=bb["x"].round(1).astype(str) + "," + bb["y"].round(1).astype(str))
    g = d[d.duplicated("k", keep=False)].groupby("k")["쉼터명칭"].apply(lambda v: " / ".join(v))
    say("기준 집합 같은 좌표 그룹(예시 10):"); say(g.head(10).to_string())
    from scipy.spatial import cKDTree
    t = cKDTree(bb[["x", "y"]].to_numpy())
    pr = t.query_pairs(5.0)
    say("기준 집합 5m 이내 쌍:", len(pr))

    # ---------------- B5 ----------------
    say("\n## B5 시나리오 집합 정의")
    e = pd.read_csv(os.path.join(SH, "이마트24_서울.csv"))
    say("이마트24 전체", len(e), "편의점", int((e["상권업종소분류명"] == "편의점").sum()),
        "/ shelters_base 이마트24 행:", int((s["source"] == "이마트24").sum()))
    say("이마트24 행 상호명에 '이마트24' 없는 행:", int((~s.loc[s["source"] == "이마트24", "쉼터명칭"].astype(str).str.contains("이마트24|emart24|이마트 24", case=False)).sum()))
    pub = s["source"] != "이마트24"
    full, prt, days = s["전구간개방"].eq("Y"), s["일부개방"].eq("Y"), s["평일운영일수"]
    ref = {"set_base": pub & full & (days >= 4), "set_P1": pub & prt & (days >= 4), "set_P2": pub & full & (days == 5),
           "set_P4": pub & full & (days >= 4) & ~s["전용"].astype(bool), "set_P5": (pub & full & (days >= 4)) | ~pub,
           "set_D2": pub & full & (days >= 4) & ~(s["에어컨대수"] == 0)}
    for k, v in ref.items():
        say(f"{k}: 파일 {int(s[k].sum())}, 규칙 재계산 {int(v.sum())}, 행 불일치 {int((s[k] != v).sum())}")
    say("P1에 새로 들어오는 곳(기준 대비):", int((s['set_P1'] & ~s['set_base']).sum()), "/ P1에서 빠지는 기준 쉼터:", int((s['set_base'] & ~s['set_P1']).sum()))
    say("P2에서 빠지는 4일 운영:", int((s['set_base'] & ~s['set_P2']).sum()))
    say("D2에서 빠지는 에어컨 0:", int((s['set_base'] & ~s['set_D2']).sum()), "그중 새 전용 쉼터:", int((s['set_base'] & ~s['set_D2'] & (s['source'] == '전용쉼터목록')).sum()),
        "/ 에어컨 결측(미매칭, D2 유지):", int((s['set_base'] & s['에어컨대수'].isna()).sum()))
    with open(os.path.join(REV, "B_shelters_review.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(LINES) + "\n")


if __name__ == "__main__":
    main()
