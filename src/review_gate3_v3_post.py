"""
v3(칸 = 간선 투영점 연결) 결과 후처리·검증.
 1) Gate 3 재판정(겹침·ρ·5·6위 차이, 네 방식 공통 상위 5), v2와 구별 비교
 2) 3km 초과 칸 위치(구·행정동·경위도)와 3km 초과 제외 구 평균(진단)
 3) networkx 300칸 대조: 칸·쉼터 투영점을 코드와 다른 방법(후보 간선 경계상자 + 하나씩 거리 계산)으로 찾고,
    투영점을 임시 노드로 넣은(같은 간선 위 칸-쉼터 직접 연결 포함) networkx 그래프에서 가상 출발점 최단거리를 따로 계산
 4) 10분 안 쉼터 수 50칸 networkx 대조
출력: output/gate3_far3km_v3_review.csv, output/gate3_far3km_by_gu_v3_review.csv, output/gate3_nx300_v3_review.csv, output/gate3_nx_count50_v3_review.csv,
      output/gate3_v2_vs_v3_review.csv, output/review/v3_post_review.txt
"""
import os, sys
import numpy as np, pandas as pd, geopandas as gpd, networkx as nx
from pyproj import Transformer
from scipy.stats import spearmanr

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from review_gate3_common import DATA, OSMD, OUT, REV, SEED

L = []
TO4326 = Transformer.from_crs(5186, 4326, always_xy=True)
COLS = {"G1": "중앙값거리m(G1)", "G2": "차도거리m(G2)", "G3": "근무칸100m_평균거리m(G3)", "D1": "직선거리m(D1)"}


def say(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); L.append(s)


def top5(s):
    return list(s.sort_values(ascending=False, kind="mergesort").index[:5])


def main():
    pd.set_option("display.width", 250)
    v3 = pd.read_csv(os.path.join(OUT, "gate3_access_by_gu_v3_review.csv"), index_col=0)
    v2 = pd.read_csv(os.path.join(OUT, "gate3_access_by_gu_v2_review.csv"), index_col=0)
    o = pd.read_csv(os.path.join(OUT, "gate3_access_by_gu.csv"), index_col=0)

    # ---- 1) Gate 3 ----
    say("## 1) Gate 3 재판정 (v3)")
    b = top5(v3["평균거리m"]); s = v3["평균거리m"].sort_values(ascending=False)
    say(f"본값 상위 5: {b}, 5·6위 차 {s.iloc[4] - s.iloc[5]:.1f}m, 동점 {int(v3['평균거리m'].round(3).duplicated().sum())}")
    tops = {"본값": set(b)}
    for k, c in COLS.items():
        t = top5(v3[c]); tops[k] = set(t); sc = v3[c].sort_values(ascending=False)
        say(f"{k}: 상위5 {t}, 겹침 {len(set(b) & set(t))}/5, ρ {spearmanr(v3['평균거리m'], v3[c]).statistic:.3f}, "
            f"빠진 구 {sorted(set(b) - set(t))}, 들어온 구 {sorted(set(t) - set(b))}, 5·6위 차 {sc.iloc[4] - sc.iloc[5]:.1f}m")
    ok = all(len(set(b) & tops[k]) >= 4 for k in ["G1", "G2", "G3"])
    say("Gate 3:", "통과" if ok else "실패", "| 네 방식 공통 상위 5:", sorted(tops["본값"] & tops["G1"] & tops["G2"] & tops["G3"]))
    cmp = pd.DataFrame({"원본m": o["평균거리m"], "원본순위": o["순위"], "v2m": v2["평균거리m"], "v2순위": v2["순위"],
                        "v3m": v3["평균거리m"], "v3순위": v3["순위"], "v3-v2m": v3["평균거리m"] - v2["평균거리m"],
                        "연결안된칸_v2": v2["연결안된칸"], "연결안된칸_v3": v3["연결안된칸"], "v3_G1": v3[COLS["G1"]],
                        "v3_G2": v3[COLS["G2"]], "v3_G3": v3[COLS["G3"]]}).sort_values("v3순위")
    cmp.to_csv(os.path.join(OUT, "gate3_v2_vs_v3_review.csv"), encoding="utf-8-sig", float_format="%.1f")
    say(f"연결 안 된 칸: v2 {int(v2['연결안된칸'].sum())} → v3 {int(v3['연결안된칸'].sum())}")
    say(f"v3−v2 구 평균: {cmp['v3-v2m'].min():+.1f} ~ {cmp['v3-v2m'].max():+.1f}m, 순위가 바뀐 구 {int((cmp['v2순위'] != cmp['v3순위']).sum())}곳: "
        f"{cmp.loc[cmp['v2순위'] != cmp['v3순위'], ['v2순위', 'v3순위']].astype(int).apply(lambda r: f'{r.v2순위}→{r.v3순위}', axis=1).to_dict()}")

    # ---- 2) 3km 초과 ----
    say("\n## 2) 3km 초과 칸 (v3)")
    g = pd.read_parquet(os.path.join(REV, "grid_cells_v3_review.parquet"))
    c = g[g["work50"] & g["dist_base"].notna()]
    far = c[c["dist_base"] > 3000].copy()
    hj = gpd.read_file(os.path.join(DATA, "GIS", "HangJeongDong_ver20261001.geojson"))
    hj = hj[hj["sidonm"] == "서울특별시"].to_crs(5186)
    pts = gpd.GeoDataFrame(far, geometry=gpd.points_from_xy(far["x"], far["y"]), crs=5186)
    pts = gpd.sjoin(pts, hj[["adm_nm", "geometry"]], predicate="within", how="left")
    lon, lat = TO4326.transform(pts["x"].to_numpy(), pts["y"].to_numpy())
    out = pd.DataFrame({"구": pts["gu"], "행정동": pts["adm_nm"].str.split().str[-1], "x": pts["x"], "y": pts["y"],
                        "경도": lon.round(5), "위도": lat.round(5), "보행거리m": pts["dist_base"].round(1)}).sort_values(["구", "보행거리m"], ascending=[True, False])
    out.to_csv(os.path.join(OUT, "gate3_far3km_v3_review.csv"), index=False, encoding="utf-8-sig")
    say(f"3km 초과 칸 {len(far)} / 연결된 근무 칸 {len(c)} (v2는 135)")
    say("구별:", far["gu"].value_counts().to_dict())
    say("행정동 상위:", out.groupby(["구", "행정동"]).size().sort_values(ascending=False).head(10).to_dict())
    m_all = c.groupby("gu")["dist_base"].mean(); m_cut = c[c["dist_base"] <= 3000].groupby("gu")["dist_base"].mean()
    fb = pd.DataFrame({"평균m": m_all, "순위": m_all.rank(ascending=False).astype(int), "3km이하평균m": m_cut,
                       "3km이하순위": m_cut.rank(ascending=False).astype(int), "3km초과칸": far["gu"].value_counts()}).fillna({"3km초과칸": 0}).sort_values("순위")
    fb.to_csv(os.path.join(OUT, "gate3_far3km_by_gu_v3_review.csv"), encoding="utf-8-sig", float_format="%.1f")
    say(fb.head(8).round(1).to_string())
    say(f"3km 초과 제외 상위 5 {sorted(top5(m_cut))}, 본값과 겹침 {len(set(top5(m_cut)) & set(b))}/5 (진단, 판정에 쓰지 않음)")

    # ---- 3) networkx 300칸 ----
    say("\n## 3) networkx 300칸 대조 (v3)")
    e = gpd.read_parquet(os.path.join(OSMD, "seoul_walk_edges.parquet"))
    n = gpd.read_parquet(os.path.join(OSMD, "seoul_walk_nodes.parquet"))
    NG = nx.Graph()
    ed = pd.DataFrame({"a": np.minimum(e.u, e.v), "b": np.maximum(e.u, e.v), "w": e["length"].astype(float)}).groupby(["a", "b"], as_index=False)["w"].min()
    NG.add_weighted_edges_from(ed.itertuples(index=False, name=None))
    comp = max(nx.connected_components(NG), key=len)
    NG = NG.subgraph(comp).copy()
    em = e[e["u"].isin(comp) & e["v"].isin(comp)].reset_index(drop=True)
    bnd = em.geometry.bounds.to_numpy()
    eg, ew, eu, ev = em.geometry.values, em["length"].astype(float).to_numpy(), em["u"].to_numpy(), em["v"].to_numpy()
    from shapely.geometry import Point

    def proj_brute(x, y, R=250.0):
        """코드(STRtree)와 다른 방법: 경계상자로 후보 간선을 고른 뒤 하나씩 거리 계산(후보가 없으면 범위를 넓힘)."""
        p = Point(x, y)
        cand = np.where((bnd[:, 0] <= x + R) & (bnd[:, 2] >= x - R) & (bnd[:, 1] <= y + R) & (bnd[:, 3] >= y - R))[0]
        while len(cand) == 0 or min(eg[k].distance(p) for k in cand) > R:
            R *= 2
            cand = np.where((bnd[:, 0] <= x + R) & (bnd[:, 2] >= x - R) & (bnd[:, 1] <= y + R) & (bnd[:, 3] >= y - R))[0]
        dd = np.array([eg[k].distance(p) for k in cand])
        k = int(cand[int(dd.argmin())])
        return float(dd.min()), k, eg[k].project(p) / eg[k].length

    sh = pd.read_csv(os.path.join(REV, "shelters_base_v2_review.csv")); sh = sh[sh["set_base"]]
    S = [proj_brute(x, y) for x, y in sh[["x", "y"]].to_numpy()]
    S = list(enumerate(S))                                   # 쉼터는 거리 제한 없이 모두 연결 (50m 제한은 칸에만)
    say(f"쉼터 간선 연결(brute force): {len(S)}/{len(sh)}곳 모두 사용, 연결 거리 50m 초과 {sum(t[0] > 50 for _, t in S)}곳 (최대 {max(t[0] for _, t in S):.1f}m)")
    rng = np.random.default_rng(SEED)
    pick = c.iloc[np.sort(rng.choice(len(c), 300, replace=False))]
    C = [proj_brute(x, y) for x, y in pick[["x", "y"]].to_numpy()]
    H = NG                                                   # 임시 노드를 넣고 계산 뒤 뺀다
    for i, (sd, k, f) in S:
        H.add_edge(("s", i), int(eu[k]), weight=f * ew[k]); H.add_edge(("s", i), int(ev[k]), weight=(1 - f) * ew[k])
        H.add_edge("SRC", ("s", i), weight=sd)
    by_edge = {}
    for i, (sd, k, f) in S:
        by_edge.setdefault(k, []).append((i, f))
    n_direct = 0
    for j, (td, k, f) in enumerate(C):
        H.add_edge(("c", j), int(eu[k]), weight=f * ew[k]); H.add_edge(("c", j), int(ev[k]), weight=(1 - f) * ew[k])
        for i, fs in by_edge.get(k, []):                     # 같은 간선 위 직접 거리
            H.add_edge(("c", j), ("s", i), weight=abs(f - fs) * ew[k]); n_direct += 1
    Ld = nx.single_source_dijkstra_path_length(H, "SRC")
    R3 = pd.DataFrame({"x": pick["x"].to_numpy(), "y": pick["y"].to_numpy(), "gu": pick["gu"].to_numpy(),
                       "v3코드m": pick["dist_base"].to_numpy(), "networkx_m": [C[j][0] + Ld[("c", j)] for j in range(len(C))],
                       "칸투영거리m": [t[0] for t in C]})
    R3["차이m"] = R3["v3코드m"] - R3["networkx_m"]
    R3.to_csv(os.path.join(OUT, "gate3_nx300_v3_review.csv"), index=False, encoding="utf-8-sig", float_format="%.3f")
    q = R3["차이m"]
    say(f"300칸(시드 {SEED}) v3 코드 − networkx: 평균 {q.mean():.4f}, 중앙값 {q.median():.4f}, 최소 {q.min():.4f}, 최대 {q.max():.4f}m, "
        f"|차|>0.01m {int((q.abs() > 0.01).sum())}칸, >1m {int((q.abs() > 1).sum())}칸 (같은 간선 직접 연결 {n_direct}쌍 포함)")
    if (q.abs() > 0.01).any():
        say(R3[q.abs() > 0.01].to_string())

    say("\n## 4) 10분 안 쉼터 수 50칸 대조 (v3)")
    H.remove_node("SRC")                                     # 쉼터끼리 가상 출발점을 거쳐 가는 지름길 제거
    sdv = {i: t[0] for i, t in S}
    j50 = np.sort(rng.choice(len(C), 50, replace=False))
    lim = 802.0
    cnx = []
    for j in j50:
        L2 = nx.single_source_dijkstra_path_length(H, ("c", j), cutoff=lim)
        cnx.append(sum(1 for i in sdv if ("s", i) in L2 and C[j][0] + L2[("s", i)] + sdv[i] <= lim + 1e-9))
    import gate3_access_v3 as v3m
    import gate3_access_v2 as g2m
    g2m.FIX = True
    wg = v3m.load_graph("walk")
    cc = v3m.count_within(*wg, sh[["x", "y"]].to_numpy(), pick[["x", "y"]].to_numpy()[j50])
    C7 = pd.DataFrame({"x": pick["x"].to_numpy()[j50], "y": pick["y"].to_numpy()[j50], "v3코드": cc, "networkx": cnx})
    C7.to_csv(os.path.join(OUT, "gate3_nx_count50_v3_review.csv"), index=False, encoding="utf-8-sig")
    say(f"v3 코드 = networkx {int((C7['v3코드'] == C7['networkx']).sum())}/50, 차이 범위 {int((C7['v3코드'] - C7['networkx']).min())}~{int((C7['v3코드'] - C7['networkx']).max())}, 칸 평균 {C7['networkx'].mean():.2f}곳")
    if (C7["v3코드"] != C7["networkx"]).any():
        say(C7[C7["v3코드"] != C7["networkx"]].to_string())
    with open(os.path.join(REV, "v3_post_review.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
