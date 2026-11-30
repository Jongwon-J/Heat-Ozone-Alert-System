"""
Gate 3 2차 검토: 보행망 연결 방식·연결 안 된 칸·D1·G2 칸 집합 점검.
원본/1차 수정본 코드는 바꾸지 않고, 별도 계산으로 판정이 바뀌는지만 본다.

 N0 1차 수정본(v2) 재현: 노드 연결(원본 방식) + 같은 칸 최솟값 → output/gate3_access_by_gu_v2_review.csv와 대조
 N1 연결 안 된 칸(칸→가장 가까운 노드 > 50m): 직선거리로 본 '먼 정도', 가장 가까운 보행 '간선'까지 거리
 N2 연결 안 된 칸을 넣었을 때(노드 연결 거리 제한 없음) 구 평균·상위 5·Gate 3
 N3 확정안 4장 ③ 문구("가장 가까운 보행로 지점에 연결")대로 간선 위 지점 연결 → 본값·G1·G2·G3 다시 계산
 N4 D1(직선거리)을 연결된 칸만으로 계산
 N5 G2 칸 집합(차도 노드 연결 50m)과 본값 칸 집합 차이, 공통 칸만으로 G2
쉼터: output/review/shelters_base_v2_review.csv (1차 수정본 기준 집합 1,045곳). --shelters로 원본 목록도 가능.
출력: output/review/network_2nd_review.txt, output/review/network_by_gu_2nd_review.csv
"""
import argparse, os, sys, time
import numpy as np, pandas as pd, geopandas as gpd
import shapely
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra, connected_components
from scipy.spatial import cKDTree
from scipy.stats import spearmanr

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate3_access as g0

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OSMD, OUT = os.path.join(ROOT, "data", "OSM"), os.path.join(ROOT, "output")
REV = os.path.join(OUT, "review")
L = []
T0 = time.time()


def say(*a):
    s = " ".join(str(x) for x in a); print(f"[{time.time()-T0:5.0f}s]", s, flush=True); L.append(s)


def load(kind):
    """최대 연결 덩어리 간선(기하 포함)과 노드 좌표. 원본 load_graph와 같은 덩어리 규칙."""
    e = gpd.read_parquet(os.path.join(OSMD, f"seoul_{kind}_edges.parquet"), columns=["u", "v", "length", "highway", "geometry"])
    n = gpd.read_parquet(os.path.join(OSMD, f"seoul_{kind}_nodes.parquet"))
    idx = pd.Series(np.arange(len(n)), index=n["id"].to_numpy())
    e = e[e["u"].isin(idx.index) & e["v"].isin(idx.index)]
    u, v = idx[e["u"]].to_numpy(), idx[e["v"]].to_numpy()
    xy = np.c_[n.geometry.x.to_numpy(), n.geometry.y.to_numpy()]
    _, lab = connected_components(coo_matrix((np.ones(len(u)), (u, v)), shape=(len(xy), len(xy))), directed=False)
    keep = lab == np.bincount(lab).argmax()
    new = -np.ones(len(xy), dtype=np.int64); new[keep] = np.arange(keep.sum())
    ok = keep[u] & keep[v]
    E = pd.DataFrame({"u": new[u[ok]], "v": new[v[ok]], "w": e["length"].astype(float).to_numpy()[ok],
                      "hw": e["highway"].astype(str).to_numpy()[ok]})
    geom = e.geometry.values[ok]
    # 기하 시작점이 u 노드인가 (간선 위 지점의 u 쪽 길이를 쓰기 위함)
    st = shapely.get_point(geom, 0)
    xyk = xy[keep]
    dstart = np.hypot(shapely.get_x(st) - xyk[E.u, 0], shapely.get_y(st) - xyk[E.u, 1])
    E["rev"] = dstart > 0.01
    return E, geom, xyk


def graph(E, N, extra_r=(), extra_c=(), extra_w=()):
    r = np.r_[E.u, E.v, extra_r]; c = np.r_[E.v, E.u, extra_c]; w = np.r_[E.w, E.w, extra_w]
    df = pd.DataFrame({"r": r, "c": c, "w": w}).groupby(["r", "c"], sort=False)["w"].min().reset_index()
    return coo_matrix((df.w, (df.r, df.c)), shape=(N + 1, N + 1)).tocsr()


def node_mode(E, xy, S_xy, C_xy):
    N = len(xy); t = cKDTree(xy)
    sd, sn = t.query(S_xy); td, tn = t.query(C_xy)
    G = graph(E, N, np.full(len(sn), N), sn, sd)
    dist = dijkstra(G, directed=True, indices=N)
    return td + dist[tn], td


def edge_snap(E, geom, P):
    tree = shapely.STRtree(geom)
    (pi, ei), d = tree.query_nearest(shapely.points(P[:, 0], P[:, 1]), return_distance=True, all_matches=False)
    o = np.argsort(pi, kind="stable"); pi, ei, d = pi[o], ei[o], d[o]
    _, first = np.unique(pi, return_index=True); pi, ei, d = pi[first], ei[first], d[first]
    frac = shapely.line_locate_point(geom[ei], shapely.points(P[pi, 0], P[pi, 1]), normalized=True)
    frac = np.where(E["rev"].to_numpy()[ei], 1 - frac, frac)          # u 쪽에서 잰 비율
    Lw = E["w"].to_numpy()[ei]
    return ei, d, frac * Lw, (1 - frac) * Lw


def edge_mode(E, geom, xy, S_xy, C_xy):
    """칸·쉼터를 가장 가까운 간선 위 지점에 연결. 쉼터 지점 → 그 간선 양 끝 노드로 가상 간선."""
    N = len(xy)
    se, sdp, sau, sav = edge_snap(E, geom, S_xy)
    ce, cdp, cau, cav = edge_snap(E, geom, C_xy)
    U, V = E["u"].to_numpy(), E["v"].to_numpy()
    G = graph(E, N, np.r_[np.full(len(se), N), np.full(len(se), N)], np.r_[U[se], V[se]], np.r_[sdp + sau, sdp + sav])
    dist = dijkstra(G, directed=True, indices=N)
    d = cdp + np.minimum(cau + dist[U[ce]], cav + dist[V[ce]])
    # 칸과 쉼터가 같은 간선 위: 간선을 따라 바로 가는 길
    sh_on = pd.DataFrame({"e": se, "a": sau, "p": sdp})
    m = pd.DataFrame({"i": np.arange(len(ce)), "e": ce, "a": cau, "p": cdp}).merge(sh_on, on="e", suffixes=("", "_s"))
    if len(m):
        m["dd"] = m["p"] + (m["a"] - m["a_s"]).abs() + m["p_s"]
        best = m.groupby("i")["dd"].min()
        d[best.index] = np.minimum(d[best.index], best.to_numpy())
    return d, cdp


def agg(gu, d, mask, how="mean"):
    return pd.Series(d[mask]).groupby(gu[mask]).agg(how)


def top5(s):
    return set(s.sort_values(ascending=False).index[:5])


def gate(base, others):
    bt = top5(base)
    out = {}
    for k, s in others.items():
        out[k] = (len(bt & top5(s)), round(spearmanr(base.reindex(s.index), s).statistic, 3), sorted(top5(s) - bt), sorted(bt - top5(s)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shelters", default=os.path.join(REV, "shelters_base_v2_review.csv"))
    a = ap.parse_args()
    sh = pd.read_csv(a.shelters)
    S_xy = sh.loc[sh["set_base"].astype(bool), ["x", "y"]].to_numpy()
    say("쉼터 파일:", os.path.relpath(a.shelters, ROOT), "기준 집합", len(S_xy))
    grid = pd.read_parquet(os.path.join(REV, "grid_cells_v2_review.parquet"))
    c50 = grid[grid.work50].reset_index(drop=True); c100 = grid[grid.work100].reset_index(drop=True)
    gu50, gu100 = c50.gu.to_numpy(), c100.gu.to_numpy()
    X50, X100 = c50[["x", "y"]].to_numpy(), c100[["x", "y"]].to_numpy()

    Ew, gw, xyw = load("walk")
    say("보행망 본망 간선", len(Ew), "노드", len(xyw), "| 기하 시작점≠u 노드인 간선:", int(Ew.rev.sum()))
    Ed, gd, xyd = load("drive")
    say("차도망 본망 간선", len(Ed), "노드", len(xyd), "| 기하 시작점≠u 노드인 간선:", int(Ed.rev.sum()))

    # ---------- N0 ----------
    say("\n## N0 v2 재현 (노드 연결)")
    d0, td0 = node_mode(Ew, xyw, S_xy, X50); conn0 = td0 <= 50
    base0 = agg(gu50, d0, conn0)
    ref = pd.read_csv(os.path.join(OUT, "gate3_access_by_gu_v2_review.csv"), index_col=0)
    say("v2 파일 평균거리와 최대 차:", round(float((base0 - ref["평균거리m"].reindex(base0.index)).abs().max()), 6), "m")
    g1_0 = agg(gu50, d0, conn0, "median")
    d3_0, td3_0 = node_mode(Ew, xyw, S_xy, X100); g3_0 = agg(gu100, d3_0, td3_0 <= 50)
    d2_0, td2_0 = node_mode(Ed, xyd, S_xy, X50); conn2 = td2_0 <= 50; g2_0 = agg(gu50, d2_0, conn2)
    say("노드 연결 Gate 3:", gate(base0, {"G1": g1_0, "G2": g2_0, "G3": g3_0}))

    # ---------- N1 ----------
    say("\n## N1 연결 안 된 칸")
    dl, _ = cKDTree(S_xy).query(X50)
    _, de = shapely.STRtree(gw).query_nearest(shapely.points(X50[:, 0], X50[:, 1]), return_distance=True, all_matches=False)
    ed_ = np.full(len(X50), np.inf)
    pi, _e = shapely.STRtree(gw).query_nearest(shapely.points(X50[:, 0], X50[:, 1]), all_matches=False)
    ed_[pi] = de
    unc = ~conn0
    say(f"연결 안 된 칸 {unc.sum()} / {len(X50)} ({unc.mean()*100:.2f}%)")
    say(f"  그중 가장 가까운 보행 간선(본망)까지 50m 이내: {int((unc & (ed_ <= 50)).sum())}칸 ({(unc & (ed_ <= 50)).sum()/unc.sum()*100:.1f}%), "
        f"25m 이내 {int((unc & (ed_ <= 25)).sum())}칸")
    say(f"  직선거리(가장 가까운 쉼터) 평균: 연결 안 된 칸 {dl[unc].mean():.0f}m vs 연결된 칸 {dl[conn0].mean():.0f}m, 중앙값 {np.median(dl[unc]):.0f} vs {np.median(dl[conn0]):.0f}")
    t = pd.DataFrame({"gu": gu50, "unc": unc, "dl": dl, "edge50": unc & (ed_ <= 50)})
    T = t.groupby("gu").agg(근무칸=("unc", "size"), 연결안됨=("unc", "sum"), 연결안됨_간선50m내=("edge50", "sum"))
    T["연결안됨%"] = T["연결안됨"] / T["근무칸"] * 100
    T["직선_연결안됨_평균"] = t[t.unc].groupby("gu")["dl"].mean()
    T["직선_연결됨_평균"] = t[~t.unc].groupby("gu")["dl"].mean()
    T["직선_차이"] = T["직선_연결안됨_평균"] - T["직선_연결됨_평균"]
    say(f"  구별 '연결 안 된 칸 직선거리 − 연결된 칸 직선거리' > 0인 구: {int((T['직선_차이'] > 0).sum())}/25, 차이 중앙값 {T['직선_차이'].median():.0f}m, 범위 {T['직선_차이'].min():.0f}~{T['직선_차이'].max():.0f}m")

    # ---------- N2 ----------
    say("\n## N2 연결 안 된 칸 포함 (노드 연결 거리 제한 없음)")
    allm = np.ones(len(X50), bool)
    base2 = agg(gu50, d0, allm)
    say("본값 상위5 (제외) :", sorted(top5(base0)), "| (포함):", sorted(top5(base2)), "| 겹침", len(top5(base0) & top5(base2)))
    say("포함 시 Gate 3:", gate(base2, {"G1": agg(gu50, d0, allm, "median"), "G2": agg(gu50, d2_0, allm), "G3": agg(gu100, d3_0, np.ones(len(X100), bool))}))
    T["본값_v2"] = base0; T["포함_평균"] = base2; T["포함_변화"] = base2 - base0

    # ---------- N3 ----------
    say("\n## N3 간선 위 지점 연결 (확정안 4장 ③ 문구)")
    d_e, p_e = edge_mode(Ew, gw, xyw, S_xy, X50); conn_e = p_e <= 50
    say(f"연결 안 된 칸: 노드 연결 {unc.sum()} → 간선 연결 {(~conn_e).sum()}")
    base_e = agg(gu50, d_e, conn_e)
    d_e3, p_e3 = edge_mode(Ew, gw, xyw, S_xy, X100)
    d_e2, p_e2 = edge_mode(Ed, gd, xyd, S_xy, X50)
    G = {"G1": agg(gu50, d_e, conn_e, "median"), "G2": agg(gu50, d_e2, p_e2 <= 50), "G3": agg(gu100, d_e3, p_e3 <= 50)}
    say("간선 연결 본값 상위5:", sorted(top5(base_e)), "| 노드 연결 상위5와 겹침", len(top5(base0) & top5(base_e)))
    say("간선 연결 Gate 3:", gate(base_e, G))
    dd = d_e[conn0 & conn_e] - d0[conn0 & conn_e]
    say(f"두 방식 모두 연결된 칸에서 (간선 − 노드) 거리: 평균 {dd.mean():.1f}m, 중앙값 {np.median(dd):.1f}m, 최소 {dd.min():.1f}, 최대 {dd.max():.1f}")
    T["간선연결_평균"] = base_e; T["간선연결_연결안됨"] = pd.Series(~conn_e).groupby(gu50).sum()
    T["간선연결_G1"] = G["G1"]; T["간선연결_G2"] = G["G2"]; T["간선연결_G3"] = G["G3"]

    # ---------- N4 ----------
    say("\n## N4 D1 직선거리: 전 근무 칸(원본) vs 연결된 칸만")
    D1_all = agg(gu50, dl, allm); D1_c = agg(gu50, dl, conn0)
    say("D1 전 칸 겹침/ρ:", gate(base0, {"D1_all": D1_all, "D1_conn": D1_c}), "| 구 평균 차 최대", round(float((D1_all - D1_c).abs().max()), 1), "m")

    # ---------- N5 ----------
    say("\n## N5 G2 칸 집합")
    say(f"본값 연결 칸 {conn0.sum()}, G2 연결 칸 {conn2.sum()}, 본값만 {int((conn0 & ~conn2).sum())}, G2만 {int((~conn0 & conn2).sum())}, 공통 {int((conn0 & conn2).sum())}")
    both = conn0 & conn2
    say("공통 칸만으로 G2:", gate(agg(gu50, d0, both), {"G2_common": agg(gu50, d2_0, both)}))
    sdd, _ = cKDTree(xyd).query(S_xy); sdw, _ = cKDTree(xyw).query(S_xy)
    say(f"쉼터 노드 연결 거리: 보행 중앙값 {np.median(sdw):.1f}·최대 {sdw.max():.1f}m(50m 초과 {int((sdw>50).sum())}) / 차도 중앙값 {np.median(sdd):.1f}·최대 {sdd.max():.1f}m(50m 초과 {int((sdd>50).sum())}, 100m 초과 {int((sdd>100).sum())})")

    T = T.sort_values("본값_v2", ascending=False)
    T.round(2).to_csv(os.path.join(REV, "network_by_gu_2nd_review.csv"), encoding="utf-8-sig")
    pd.set_option("display.width", 250)
    say("\n구별 표:\n" + T.round(1).to_string())
    with open(os.path.join(REV, "network_2nd_review.txt"), "w") as f:
        f.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
