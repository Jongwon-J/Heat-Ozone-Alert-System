"""
2차 검토에서 새로 나온 문제를 1차 검토자가 별도 코드로 다시 계산해 확인한다 (판정에는 쓰지 않음, 진단).
 R1 칸을 '가장 가까운 노드' 대신 '가장 가까운 보행 간선 위 지점'에 연결 (확정안 4장 ③ 문구) — 쉼터 쪽은 노드 연결 유지
 R2 연결 안 된 칸이 쉼터에서 더 먼가 (직선거리)
 R3 D2를 '에어컨0·선풍기1+ (확인된 무냉방)'만 빼는 경우
 R4 중랑 1호점을 목록대로 평일 5일로 보면 P2
 R5 프리드먼 결측 민감도 (유효시간 비율 보정)
입력은 v2(그래프 합산 수정 + 쉼터 중복 수정) 기준. 출력: output/review/recheck_2nd_review.txt, output/review/R1_edge_snap_by_gu_review.csv
"""
import os, sys
import numpy as np, pandas as pd, geopandas as gpd
from scipy.sparse.csgraph import dijkstra, connected_components
from scipy.sparse import coo_matrix
from scipy.spatial import cKDTree
from scipy.stats import spearmanr, friedmanchisquare
from shapely import STRtree, points

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate3_access as g0
import gate3_access_v2 as g2
from review_gate3_common import OSMD, REV, OUT, SH

L = []


def say(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); L.append(s)


def top5(s):
    return set(s.sort_values(ascending=False).index[:5])


def main():
    g2.FIX = True
    sh = pd.read_csv(os.path.join(REV, "shelters_base_v2_review.csv"))
    shb = sh[sh["set_base"]]
    grid = pd.read_parquet(os.path.join(REV, "grid_cells_v2_review.parquet"))
    c = grid[grid["work50"]].copy()
    v2 = pd.read_csv(os.path.join(OUT, "gate3_access_by_gu_v2_review.csv"), index_col=0)

    # ---- R1 간선 연결 ----
    n = gpd.read_parquet(os.path.join(OSMD, "seoul_walk_nodes.parquet"))
    e = gpd.read_parquet(os.path.join(OSMD, "seoul_walk_edges.parquet"))
    pos = pd.Series(np.arange(len(n)), index=n["id"])
    u = pos[e["u"]].to_numpy(); v = pos[e["v"]].to_numpy(); w = e["length"].astype(float).to_numpy()
    _, lab = connected_components(coo_matrix((np.ones(len(u)), (u, v)), shape=(len(n), len(n))), directed=False)
    keep = lab == np.bincount(lab).argmax()
    ok = keep[u] & keep[v]
    new = -np.ones(len(n), dtype=np.int64); new[keep] = np.arange(keep.sum())
    xy = np.c_[n.geometry.x.to_numpy(), n.geometry.y.to_numpy()][keep]
    uu, vv, ww = new[u[ok]], new[v[ok]], w[ok]
    N = len(xy)
    sd, sn = cKDTree(xy).query(shb[["x", "y"]].to_numpy())
    G = g2._min_coo(np.r_[uu, vv, np.full(len(sn), N)], np.r_[vv, uu, sn], np.r_[ww, ww, sd], (N + 1, N + 1))
    dist = dijkstra(G, directed=True, indices=N)[:N]
    geo = e.geometry.values[ok]
    tree = STRtree(geo)
    P = points(c["x"].to_numpy(), c["y"].to_numpy())
    (pi, ei), de = tree.query_nearest(P, return_distance=True, all_matches=False)
    tdE = np.full(len(c), np.inf); tdE[pi] = de
    eidx = np.zeros(len(c), dtype=np.int64); eidx[pi] = ei
    frac = np.array([geo[j].project(p) / max(geo[j].length, 1e-9) for j, p in zip(eidx, P)])
    dE = tdE + np.minimum(dist[uu[eidx]] + frac * ww[eidx], dist[vv[eidx]] + (1 - frac) * ww[eidx])
    connE = tdE <= 50
    tdN, _ = cKDTree(xy).query(c[["x", "y"]].to_numpy())
    connN = tdN <= 50
    say("## R1 간선 위 지점 연결 (진단)")
    say(f"연결 안 된 칸: 노드 연결 {int((~connN).sum())} → 간선 연결 {int((~connE).sum())}; 노드 미연결 중 간선 50m 이내 {int((~connN & connE).sum())} ({(~connN & connE).sum()/(~connN).sum()*100:.1f}%)")
    both = connN & connE
    diff = dE[both] - c["dist_base"].to_numpy()[both]
    say(f"둘 다 연결된 칸 {both.sum()}: 간선−노드 차이 |>100m| {int((np.abs(diff) > 100).sum())}, |>300m| {int((np.abs(diff) > 300).sum())}, 범위 {diff.min():.0f}~{diff.max():.0f}m")
    gE = pd.DataFrame({"gu": c["gu"].to_numpy(), "d": dE})[connE].groupby("gu")["d"]
    t = pd.DataFrame({"노드연결_v2": v2["평균거리m"], "간선연결": gE.mean(), "간선연결_중앙값": gE.median()})
    t["간선연결_순위"] = t["간선연결"].rank(ascending=False).astype(int)
    t = t.sort_values("간선연결", ascending=False)
    t.to_csv(os.path.join(REV, "R1_edge_snap_by_gu_review.csv"), encoding="utf-8-sig", float_format="%.1f")
    say(t.head(8).round(1).to_string())
    b5 = top5(t["간선연결"])
    say(f"간선 연결 상위 5 {sorted(b5)} | v2 본값 상위 5와 겹침 {len(b5 & top5(v2['평균거리m']))}/5 | 간선 연결 내부 G1(중앙값) 겹침 {len(b5 & top5(t['간선연결_중앙값']))}/5, ρ(v2) {spearmanr(t['노드연결_v2'], t['간선연결']).statistic:.3f}")

    # ---- R2 ----
    say("\n## R2 연결 안 된 칸의 직선거리")
    dl, _ = cKDTree(shb[["x", "y"]].to_numpy()).query(c[["x", "y"]].to_numpy())
    say(f"가장 가까운 쉼터 직선거리 평균: 연결 안 됨 {dl[~connN].mean():.0f}m, 연결됨 {dl[connN].mean():.0f}m")
    gg = pd.DataFrame({"gu": c["gu"].to_numpy(), "dl": dl, "conn": connN}).groupby(["gu", "conn"])["dl"].mean().unstack()
    say(f"연결 안 된 칸이 더 먼 구: {int((gg[False] > gg[True]).sum())}/25, 차이 상위: {(gg[False] - gg[True]).sort_values(ascending=False).head(3).round(0).to_dict()}")

    # ---- R3 ----
    say("\n## R3 D2 정의")
    cm = pd.read_csv(os.path.join(SH, "냉방매칭_결과.csv"))
    b = cm[(cm["전구간개방"] == "Y") & (cm["평일운영일수"] >= 4)]
    say("정제본 기준 집합 냉방판정:", b["냉방판정"].value_counts().to_dict())
    f = cm.set_index("쉼터명칭")["선풍기대수"]
    fan = sh["쉼터명칭"].map(f.groupby(level=0).first())
    alt = sh["set_base"] & ~((sh["에어컨대수"] == 0) & (fan > 0))
    say(f"현재 D2 제외 {int((sh['set_base'] & ~sh['set_D2']).sum())}곳 / 대안(에어컨0·선풍기1+만 제외) 제외 {int((sh['set_base'] & ~alt).sum())}곳")
    walk = g0.load_graph("walk")
    cc = grid[grid["work50"]]
    d_alt, td, _ = g2.nearest_dist(*walk, sh.loc[alt, ["x", "y"]].to_numpy(), cc[["x", "y"]].to_numpy())
    m_alt = pd.DataFrame({"gu": cc["gu"].to_numpy(), "d": d_alt})[td <= 50].groupby("gu")["d"].mean()
    say(f"대안 D2: 서울 평균 변화 {(m_alt - v2['평균거리m']).mean():+.1f}m, 상위5 겹침 {len(top5(m_alt) & top5(v2['평균거리m']))}/5 "
        f"(현재 D2 v2: {pd.read_csv(os.path.join(OUT, 'gate3_scenarios_v2_review.csv')).set_index('시나리오').loc['D2 에어컨0 제외'].to_dict()})")

    # ---- R4 ----
    say("\n## R4 중랑 1호점 P2")
    p2 = sh["set_P2"] | sh["쉼터명칭"].eq("중랑구이동노동자쉼터1호점")
    d4, td4, _ = g2.nearest_dist(*walk, sh.loc[p2, ["x", "y"]].to_numpy(), cc[["x", "y"]].to_numpy())
    m4 = pd.DataFrame({"gu": cc["gu"].to_numpy(), "d": d4})[td4 <= 50].groupby("gu")["d"].mean()
    sc = pd.read_csv(os.path.join(OUT, "gate3_scenarios_by_gu_v2_review.csv"), index_col=0)["P2 평일 5일만"]
    say(f"중랑구 P2: {sc['중랑구']:.1f} → {m4['중랑구']:.1f}m, P2 상위5 같음: {top5(m4) == top5(sc)}")

    # ---- R5 ----
    say("\n## R5 프리드먼 결측 민감도")
    tab = pd.read_csv(os.path.join(OUT, "gate3_구별_사각지대_연도별.csv"), index_col=0)
    import gate1_analysis as g1
    oz = g1.load_ozone_cached()
    oz = oz[(oz["datetime"].dt.year <= 2025) & (oz["station_type"] == "도시대기")]
    oz = oz[oz["datetime"].dt.hour.between(11, 18)]
    hrs = oz.groupby([oz["datetime"].dt.year, oz["region"].str.replace("서울 ", "", regex=False)]).size().unstack()
    adj = tab * (1224 / hrs.reindex(index=tab.index, columns=tab.columns))
    p_adj = friedmanchisquare(*[adj[col].values for col in adj.columns]).pvalue
    low = (hrs < 1224 * 0.9).reindex(index=tab.index, columns=tab.columns)
    drop = tab.loc[:, ~low.any()]
    p_drop = friedmanchisquare(*[drop[col].values for col in drop.columns]).pvalue
    say(f"유효시간 비율 보정 p={p_adj:.3f} | 결측 많은 측정소 {int(low.any().sum())}개 구 제외 p={p_drop:.3f} (원본 0.246)")
    with open(os.path.join(REV, "recheck_2nd_review.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
