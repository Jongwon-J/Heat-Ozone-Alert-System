"""
확정안 v26 2·4·5장: 쉼터 접근성(구 평균 보행거리) 계산과 Gate 3.
입력: data/OSM/seoul_*.parquet (build_osm_network.py), data/Shelter/shelters_base.csv (build_shelters.py)
출력: output/gate3_access_by_gu.csv, output/gate3_gate3.csv, output/gate3_scenarios.csv, data/OSM/grid_cells.parquet

방법 (사전 고정)
- 격자: 서울 100m 칸(EPSG:5186), 칸 중심이 속한 구에 배정
- 근무 가능 칸: 칸 중심 50m(G3: 100m) 안에 일반 차도. 자동차전용도로(motorway, motorway_link, motorroad=yes) 제외
- 칸·쉼터를 가장 가까운 보행망 노드에 연결(연결 거리 50m 초과 칸은 '연결 안 됨'으로 제외, 구별 보고)
- 쉼터 전체를 출발점으로 한 번에 최단거리(가상 출발점 + 다익스트라), 칸 거리 = 칸 연결 + 망 거리 + 쉼터 연결
- 구 값 = 칸 거리의 평균(본값) / 중앙값(G1). G2 = 차도망(양방향으로 단순화), G3 = 근무 칸 기준 100m
- 보조: 5·10·15분(401·802·1,203m) 안에 쉼터 없는 칸 비율, 10분 안 쉼터 수(칸 평균)
"""
import os, time
import numpy as np, pandas as pd, geopandas as gpd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra, connected_components
from scipy.spatial import cKDTree
from scipy.stats import spearmanr
from shapely import STRtree, points

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OSMD, OUT = os.path.join(ROOT, "data", "OSM"), os.path.join(ROOT, "output")
SPEED = 1.337            # m/s (서희진·이준우 2026 ← Choi et al. 2024)
BANDS = {5: 401, 10: 802, 15: 1203}
SNAP_MAX = 50.0
T0 = time.time()


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


def load_graph(kind):
    e = pd.read_parquet(os.path.join(OSMD, f"seoul_{kind}_edges.parquet"), columns=["u", "v", "length"])
    n = gpd.read_parquet(os.path.join(OSMD, f"seoul_{kind}_nodes.parquet"))
    ids = n["id"].to_numpy()
    idx = pd.Series(np.arange(len(ids)), index=ids)
    e = e[e["u"].isin(idx.index) & e["v"].isin(idx.index)]
    u, v, w = idx[e["u"]].to_numpy(), idx[e["v"]].to_numpy(), e["length"].astype(float).to_numpy()
    xy = np.c_[n.geometry.x.to_numpy(), n.geometry.y.to_numpy()]
    # OSM 망에는 끊긴 조각(단지 내부 길 등)이 있어, 칸이 그런 조각에 붙으면 거리가 무한대가 된다.
    # → 가장 큰 연결 덩어리(서울 본망)만 남긴다. 버려진 노드 비율을 기록한다.
    G = coo_matrix((np.ones(len(u)), (u, v)), shape=(len(xy), len(xy)))
    _, lab = connected_components(G, directed=False)
    big = np.bincount(lab).argmax()
    keep = lab == big
    log(f"{kind}: 최대 연결 덩어리 노드 {keep.sum():,} / {len(keep):,} ({keep.mean()*100:.1f}%)")
    new = -np.ones(len(xy), dtype=np.int64); new[keep] = np.arange(keep.sum())
    ok = keep[u] & keep[v]
    return new[u[ok]], new[v[ok]], w[ok], xy[keep]


def nearest_dist(u, v, w, xy, src_xy, tgt_xy):
    """src(쉼터)들에서 tgt(칸)까지의 최단거리. 무방향 그래프 + 가상 출발점."""
    N = len(xy)
    tree = cKDTree(xy)
    sd, sn = tree.query(src_xy)                  # 쉼터 → 가장 가까운 노드
    td, tn = tree.query(tgt_xy)                  # 칸 → 가장 가까운 노드
    S = N                                         # 가상 출발점
    rows = np.r_[u, v, np.full(len(sn), S)]
    cols = np.r_[v, u, sn]
    data = np.r_[w, w, sd]
    G = coo_matrix((data, (rows, cols)), shape=(N + 1, N + 1)).tocsr()
    dist = dijkstra(G, directed=True, indices=S)
    return td + dist[tn], td, sd


def count_within(u, v, w, xy, src_xy, tgt_xy, limit=BANDS[10], chunk=150):
    """칸마다 망 거리 limit 안에 있는 쉼터 수."""
    N = len(xy)
    tree = cKDTree(xy)
    sd, sn = tree.query(src_xy)
    td, tn = tree.query(tgt_xy)
    G = coo_matrix((np.r_[w, w], (np.r_[u, v], np.r_[v, u])), shape=(N, N)).tocsr()
    cnt = np.zeros(len(tgt_xy), dtype=np.int32)
    for i in range(0, len(sn), chunk):
        D = dijkstra(G, directed=True, indices=sn[i:i + chunk], limit=limit)
        D = D + sd[i:i + chunk, None]
        cnt += ((D[:, tn] + td[None, :]) <= limit).sum(axis=0).astype(np.int32)
    return cnt


def build_grid(gu):
    xmin, ymin, xmax, ymax = gu.total_bounds
    xs = np.arange(np.floor(xmin / 100) * 100 + 50, xmax, 100)
    ys = np.arange(np.floor(ymin / 100) * 100 + 50, ymax, 100)
    X, Y = np.meshgrid(xs, ys)
    pts = gpd.GeoDataFrame(geometry=points(X.ravel(), Y.ravel()), crs=gu.crs)
    j = gpd.sjoin(pts, gu, predicate="within", how="inner")
    return pd.DataFrame({"x": j.geometry.x.to_numpy(), "y": j.geometry.y.to_numpy(), "gu": j["gu"].to_numpy()})


def workable(grid, maxd):
    e = gpd.read_parquet(os.path.join(OSMD, "seoul_drive_edges.parquet"))
    hw = e["highway"].astype(str)
    mr = e["motorroad"].astype(str).str.lower().eq("yes") if "motorroad" in e else False
    e = e[~hw.isin(["motorway", "motorway_link"]) & ~mr]
    tree = STRtree(e.geometry.values)
    p = points(grid["x"].to_numpy(), grid["y"].to_numpy())
    idx = tree.query(p, predicate="dwithin", distance=maxd)
    ok = np.zeros(len(grid), bool)
    ok[np.unique(idx[0])] = True
    return ok


def by_gu(cells, d, conn, agg="mean"):
    df = pd.DataFrame({"gu": cells["gu"].to_numpy(), "d": d})[conn]
    return df.groupby("gu")["d"].agg(agg)


def main():
    gu = gpd.read_parquet(os.path.join(OSMD, "seoul_gu.parquet"))
    sh = pd.read_csv(os.path.join(ROOT, "data", "Shelter", "shelters_base.csv"))
    grid = build_grid(gu)
    log("격자 칸", len(grid))
    grid["work50"] = workable(grid, 50)
    grid["work100"] = workable(grid, 100)
    log("근무 가능 칸 50m:", int(grid.work50.sum()), " 100m:", int(grid.work100.sum()))

    walk = load_graph("walk")
    drive = load_graph("drive")
    log("보행망 노드", len(walk[3]), "차도망 노드", len(drive[3]))

    def access(mask_set, graph=walk, cellmask="work50"):
        S = sh[mask_set]
        c = grid[grid[cellmask]]
        d, td, _ = nearest_dist(*graph, S[["x", "y"]].to_numpy(), c[["x", "y"]].to_numpy())
        conn = td <= SNAP_MAX
        return c, d, conn

    base_mask = sh["set_base"].astype(bool)
    c, d, conn = access(base_mask)
    grid.loc[c.index, "dist_base"] = np.where(conn, d, np.nan)
    res = pd.DataFrame({"근무가능칸": c.groupby("gu").size(), "연결안된칸": pd.Series(~conn).groupby(c["gu"].to_numpy()).sum()})
    res["평균거리m"] = by_gu(c, d, conn)
    res["평균도보분"] = res["평균거리m"] / SPEED / 60
    res["중앙값거리m(G1)"] = by_gu(c, d, conn, "median")
    for mnt, m in BANDS.items():
        res[f"{mnt}분내_쉼터없는칸비율"] = pd.Series((d > m)[conn]).groupby(c["gu"].to_numpy()[conn]).mean()
    log("본값 계산 완료")

    cnt = count_within(*walk, sh.loc[base_mask, ["x", "y"]].to_numpy(), c[["x", "y"]].to_numpy())
    res["10분내_쉼터수_칸평균"] = pd.Series(cnt[conn]).groupby(c["gu"].to_numpy()[conn]).mean()
    log("10분 내 쉼터 수 완료")

    c2, d2, conn2 = access(base_mask, graph=drive)
    res["차도거리m(G2)"] = by_gu(c2, d2, conn2)
    c3, d3, conn3 = access(base_mask, cellmask="work100")
    res["근무칸100m_평균거리m(G3)"] = by_gu(c3, d3, conn3)
    # D1 직선거리
    tr = cKDTree(sh.loc[base_mask, ["x", "y"]].to_numpy())
    dl, _ = tr.query(c[["x", "y"]].to_numpy())
    res["직선거리m(D1)"] = by_gu(c, dl, np.ones(len(c), bool))
    # 서울 경계 15분 이내 칸 비율 (경계 효과 표시)
    border = gu.union_all().boundary
    bd = np.array([border.distance(p) for p in points(c["x"].to_numpy(), c["y"].to_numpy())])
    res["경계1203m이내칸비율"] = pd.Series(bd <= BANDS[15]).groupby(c["gu"].to_numpy()).mean()
    log("G1~G3·D1·경계 완료")

    # 시나리오·진단 (쉼터 집합만 바꿈)
    scen = {}
    for col, name in [("set_P1", "P1 일부개방 포함"), ("set_P2", "P2 평일 5일만"), ("set_P4", "P4 전용쉼터 제외"),
                      ("set_P5", "P5 민간(이마트24) 포함"), ("set_D2", "D2 에어컨0 제외")]:
        if col in sh:
            cs, ds, cns = access(sh[col].astype(bool))
            scen[name] = by_gu(cs, ds, cns)
            log(name, "완료")
    res.index.name = "gu"
    res = res.sort_values("평균거리m", ascending=False)
    res["순위"] = np.arange(1, len(res) + 1)
    res.to_csv(os.path.join(OUT, "gate3_access_by_gu.csv"), encoding="utf-8-sig", float_format="%.3f")

    top = lambda s: set(s.sort_values(ascending=False).index[:5])
    base_top = top(res["평균거리m"])
    g3 = []
    for col in ["중앙값거리m(G1)", "차도거리m(G2)", "근무칸100m_평균거리m(G3)", "직선거리m(D1)"]:
        ov = len(base_top & top(res[col]))
        rho = spearmanr(res["평균거리m"], res[col]).statistic
        g3.append({"비교": col, "상위5_겹침": ov, "겹침비율": ov / 5, "스피어만ρ": rho,
                   "판정대상": col.startswith(("중앙값", "차도", "근무칸")), "통과(4곳 이상)": ov >= 4})
    g3 = pd.DataFrame(g3)
    g3.to_csv(os.path.join(OUT, "gate3_gate3.csv"), index=False, encoding="utf-8-sig", float_format="%.3f")
    sc = pd.DataFrame(scen).reindex(res.index)
    sc.insert(0, "본값", res["평균거리m"])
    rows = []
    for k in sc.columns[1:]:
        rows.append({"시나리오": k, "상위5_겹침": len(base_top & top(sc[k])), "스피어만ρ": spearmanr(sc["본값"], sc[k]).statistic,
                     "서울평균_변화m": (sc[k] - sc["본값"]).mean()})
    sc.to_csv(os.path.join(OUT, "gate3_scenarios_by_gu.csv"), encoding="utf-8-sig", float_format="%.1f")
    pd.DataFrame(rows).to_csv(os.path.join(OUT, "gate3_scenarios.csv"), index=False, encoding="utf-8-sig", float_format="%.3f")
    grid.to_parquet(os.path.join(OSMD, "grid_cells.parquet"))
    pd.set_option("display.width", 250)
    print(res.round(1).to_string()); print(g3.to_string()); print(pd.DataFrame(rows).round(3).to_string())
    log("끝")


if __name__ == "__main__":
    main()
