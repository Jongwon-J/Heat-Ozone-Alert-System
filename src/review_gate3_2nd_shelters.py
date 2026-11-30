"""
Gate 3 2차 검토: 쉼터 목록 관련 추가 점검 (판정 영향 계산용, 규칙은 바꾸지 않음).
 S1 정제본 '특정계층이용시설/기타' 36곳(장애인쉼터·복지관·청년센터 등)을 뺐을 때 구 평균·상위 5 (제안 검토용 진단)
 S2 D2: '에어컨 0 & 선풍기 0(미입력 의심)'까지 빼는 현행 D2 vs '에어컨 0 & 선풍기 ≥1'만 빼는 D2'
 S3 전용 쉼터: 정제본 운영 정보 vs 목록 v3 (중랑 1호점 요일 등), 새로 넣은 전용 쉼터의 하드코딩 값(전구간개방=Y, 평일 5일)과 목록 대조
 S4 v2 기준 집합(1,045) vs 원본(1,052) 행 차이 확인
거리 계산은 1차 수정본과 같은 방식(노드 연결·같은 칸 최솟값). 쉼터 기준: output/review/shelters_base_v2_review.csv
출력: output/review/shelters_2nd_review.txt, output/review/shelters_by_gu_2nd_review.csv
"""
import os, sys
import numpy as np, pandas as pd
from scipy.stats import spearmanr

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import review_gate3_2nd_network as R

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SH = os.path.join(ROOT, "data", "Shelter")
REV = os.path.join(ROOT, "output", "review")
L = []


def say(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); L.append(s)


def main():
    pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 40)
    v = pd.read_csv(os.path.join(REV, "shelters_base_v2_review.csv"))
    o = pd.read_csv(os.path.join(SH, "shelters_base.csv"))
    y = pd.read_csv(os.path.join(SH, "냉방매칭_결과.csv"))
    key = ["쉼터명칭", "도로명주소"]
    extra = y[key + ["시설구분1", "선풍기대수", "냉방판정"]].drop_duplicates(key)
    v = v.merge(extra, on=key, how="left")
    base = v["set_base"].astype(bool)

    # ---- S4 ----
    say("## S4 v2 vs 원본 기준 집합")
    kb = lambda d: set(map(tuple, d.loc[d["set_base"].astype(bool), ["쉼터명칭", "x", "y"]].round(1).itertuples(index=False, name=None)))
    say("원본에만:", sorted(n for n, *_ in kb(o) - kb(v)), "| v2에만:", sorted(n for n, *_ in kb(v) - kb(o)))

    # ---- S3 ----
    say("\n## S3 전용 쉼터 운영 정보")
    lst = pd.read_excel(os.path.join(SH, "이동노동자전용쉼터_목록_v3.xlsx"), sheet_name="목록")
    say("목록 운영 요일이 '월~금' 이상인데 정제본 평일운영일수 < 5인 전용 쉼터:")
    say(v.loc[v["전용"] & (v["평일운영일수"] < 5), ["쉼터명칭", "평일운영일수", "set_base", "set_P2"]].to_string())
    say("목록의 중랑 1호점:", lst.loc[lst["쉼터명"].eq("중랑 1호점"), ["운영 요일", "시작", "종료"]].to_dict("records"))
    new = o[o["source"].eq("전용쉼터목록")]["쉼터명칭"].tolist()
    say("build_shelters.py가 새로 넣은 전용 쉼터(전구간개방=Y·평일 5일로 고정):", new)
    say(lst.loc[lst["쉼터명"].isin(new), ["쉼터명", "운영 요일", "시작", "종료", "10~18시 평일 전부 개방 판정"]].to_string())
    say("v2에서 전용으로 표시된 기준 집합 쉼터 수:", int((v["전용"] & base).sum()))

    # ---- 거리 계산 준비 ----
    grid = pd.read_parquet(os.path.join(REV, "grid_cells_v2_review.parquet"))
    c = grid[grid.work50].reset_index(drop=True); X = c[["x", "y"]].to_numpy(); gu = c.gu.to_numpy()
    E, g, xy = R.load("walk")

    def dist(mask):
        d, td = R.node_mode(E, xy, v.loc[mask, ["x", "y"]].to_numpy(), X)
        return R.agg(gu, d, td <= 50)

    b = dist(base)
    out = pd.DataFrame({"본값_v2": b})

    # ---- S1 ----
    say("\n## S1 '특정계층이용시설/기타' 제외 (진단)")
    sp = base & v["시설구분1"].eq("특정계층이용시설") & v["시설구분2"].eq("기타")
    say("해당 쉼터:", int(sp.sum()), "| 구별:", v.loc[sp].assign(gu=v.loc[sp, "도로명주소"].str.extract(r"(\S+구)")[0])["gu"].value_counts().to_dict())
    s1 = dist(base & ~sp)
    out["S1_특정계층기타_제외"] = s1
    say(f"구 평균 변화: 평균 {(s1-b).mean():+.1f}m, 최대 {(s1-b).max():+.1f}m ({(s1-b).idxmax()})")
    say("상위5:", sorted(R.top5(s1)), "| 본값과 겹침", len(R.top5(b) & R.top5(s1)), "| ρ", round(spearmanr(b, s1.reindex(b.index)).statistic, 3))
    say("순위 변화(본값→S1) 2위 이상 움직인 구:", {k: (int(b.rank(ascending=False)[k]), int(s1.rank(ascending=False)[k])) for k in b.index
                                          if abs(b.rank(ascending=False)[k] - s1.rank(ascending=False)[k]) >= 2})

    # ---- S2 ----
    say("\n## S2 D2 정의")
    say("기준 집합 냉방판정 분포:", v.loc[base, "냉방판정"].value_counts(dropna=False).to_dict())
    ac0 = v["에어컨대수"].eq(0)
    fan = pd.to_numeric(v["선풍기대수"], errors="coerce")
    say("에어컨 0 중 선풍기 정보 없음(신규 전용 쉼터 등 매칭표 밖):", int((base & ac0 & fan.isna()).sum()), v.loc[base & ac0 & fan.isna(), "쉼터명칭"].tolist())
    d2 = dist(v["set_D2"].astype(bool))
    d2b = dist(base & ~(ac0 & (fan >= 1)))
    out["D2_현행"] = d2; out["D2'_선풍기만있는곳만제외"] = d2b
    for nm, s in [("D2 현행", d2), ("D2' (에어컨0·선풍기≥1만 제외)", d2b)]:
        say(f"{nm}: 제외 {int((base & ~(v['set_D2'].astype(bool) if nm.startswith('D2 현행') else ~(ac0 & (fan >= 1)))).sum())}곳, 서울 평균 변화 {(s-b).mean():+.1f}m, 겹침 {len(R.top5(b) & R.top5(s))}, 상위5 {sorted(R.top5(s))}")
    say("전용 쉼터 중 D2에서 빠지는 곳:", v.loc[base & v["전용"] & ~v["set_D2"].astype(bool), "쉼터명칭"].tolist())

    # ---- S3b: P2에 중랑 1호점(목록 월~금) 포함 ----
    p2 = v["set_P2"].astype(bool)
    jr = v["쉼터명칭"].eq("중랑구이동노동자쉼터1호점")
    a2, b2 = dist(p2), dist(p2 | (jr & base))
    out["P2_v2"] = a2; out["P2_중랑1호점포함"] = b2
    say(f"\nS3b P2: 중랑 1호점 포함 시 중랑구 {a2['중랑구']:.1f}→{b2['중랑구']:.1f}m, 구 평균 최대 변화 {(b2-a2).abs().max():.1f}m, "
        f"P2 상위5 {sorted(R.top5(a2))} → {sorted(R.top5(b2))}")

    out = out.sort_values("본값_v2", ascending=False)
    out.round(1).to_csv(os.path.join(REV, "shelters_by_gu_2nd_review.csv"), encoding="utf-8-sig")
    say("\n" + out.round(1).to_string())
    with open(os.path.join(REV, "shelters_2nd_review.txt"), "w") as f:
        f.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
