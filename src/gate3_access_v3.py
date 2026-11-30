"""
gate3_access.py 검토 수정본 v3 (2026-11-30). 원본·v2는 그대로 두고 새 파일로 둔다.

v2에서 이어받은 것
- 희소행렬 중복 합산 수정(같은 (행, 열)은 최솟값만, gate3_access_v2._min_coo)
- 쉼터 목록: build_shelters_v2 결과(기준 1,045곳, 전용 쉼터 중복 7곳 제거)

v3에서 바꾼 것: 칸 연결 방식
- 확정안 v26 4장 ③ "칸 중심과 쉼터를 가장 가까운 보행로 지점에 연결"을 칸 쪽에 문구대로 적용.
  칸 중심 → 가장 가까운 간선(엣지) 위의 투영점. 칸 거리 = 칸~투영점 거리(td)
  + min(투영점→u 구간 길이 + u의 망 거리, 투영점→v 구간 길이 + v의 망 거리).
  투영점→u 구간 길이 = (투영 위치 / 간선 기하 길이) × 간선 length(OSM 길이).
- 연결 거리 td > 50m인 칸은 '연결 안 됨'으로 제외(50m 제한 유지).
- 쉼터 쪽은 v2와 같이 가장 가까운 노드에 연결(이번 요청 범위는 칸 연결).
- G2(차도망)·G3(100m 칸)·시나리오·10분 내 쉼터 수에도 같은 칸 연결을 쓴다.

실행: python src/gate3_access_v3.py  [--shelters <csv>] [--tag v3]
출력: output/gate3_{access_by_gu,gate3,scenarios,scenarios_by_gu}_v3_review.csv, output/review/grid_cells_v3_review.parquet
"""
import argparse, os, sys
import numpy as np, pandas as pd, geopandas as gpd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra, connected_components
from scipy.spatial import cKDTree
from shapely import STRtree, points, line_locate_point

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate3_access as g0
import gate3_access_v2 as g2
from review_gate3_common import OUT, REV

OSMD = g0.OSMD


def load_graph(kind):
    """원본 load_graph와 같은 최대 연결 덩어리 처리 + 남은 간선의 기하(geometry)도 함께 돌려준다."""
    e = gpd.read_parquet(os.path.join(OSMD, f"seoul_{kind}_edges.parquet"), columns=["u", "v", "length", "geometry"])
    n = gpd.read_parquet(os.path.join(OSMD, f"seoul_{kind}_nodes.parquet"))
    ids = n["id"].to_numpy()
    idx = pd.Series(np.arange(len(ids)), index=ids)
    e = e[e["u"].isin(idx.index) & e["v"].isin(idx.index)]
    u, v, w = idx[e["u"]].to_numpy(), idx[e["v"]].to_numpy(), e["length"].astype(float).to_numpy()
    xy = np.c_[n.geometry.x.to_numpy(), n.geometry.y.to_numpy()]
    G = coo_matrix((np.ones(len(u)), (u, v)), shape=(len(xy), len(xy)))
    _, lab = connected_components(G, directed=False)
    keep = lab == np.bincount(lab).argmax()
    g0.log(f"{kind}: 최대 연결 덩어리 노드 {keep.sum():,} / {len(keep):,} ({keep.mean()*100:.1f}%)")
    new = -np.ones(len(xy), dtype=np.int64); new[keep] = np.arange(keep.sum())
    ok = keep[u] & keep[v]
    return new[u[ok]], new[v[ok]], w[ok], xy[keep], e.geometry.values[ok]


def project(geom, tgt_xy):
    """칸 → 가장 가까운 간선 위 투영점. (td, 간선 번호, u쪽 비율)."""
    tree = STRtree(geom)
    P = points(tgt_xy[:, 0], tgt_xy[:, 1])
    (pi, ei), dd = tree.query_nearest(P, return_distance=True, all_matches=False)
    td = np.full(len(P), np.inf); td[pi] = dd
    ej = np.zeros(len(P), dtype=np.int64); ej[pi] = ei
    gl = np.array([g.length for g in geom[ej]])
    frac = np.clip(line_locate_point(geom[ej], P) / np.maximum(gl, 1e-9), 0, 1)
    return td, ej, frac


def nearest_dist(u, v, w, xy, geom, src_xy, tgt_xy):
    N = len(xy)
    sd, sn = cKDTree(xy).query(src_xy)                       # 쉼터 → 가장 가까운 노드 (v2와 같음)
    G = g2._min_coo(np.r_[u, v, np.full(len(sn), N)], np.r_[v, u, sn], np.r_[w, w, sd], (N + 1, N + 1))
    dist = dijkstra(G, directed=True, indices=N)
    td, ej, fr = project(geom, tgt_xy)
    d = td + np.minimum(dist[u[ej]] + fr * w[ej], dist[v[ej]] + (1 - fr) * w[ej])
    return d, td, sd


def count_within(u, v, w, xy, geom, src_xy, tgt_xy, limit=g0.BANDS[10], chunk=150):
    N = len(xy)
    sd, sn = cKDTree(xy).query(src_xy)
    G = g2._min_coo(np.r_[u, v], np.r_[v, u], np.r_[w, w], (N, N))
    td, ej, fr = project(geom, tgt_xy)
    cu, cv = u[ej], v[ej]
    au, av = fr * w[ej], (1 - fr) * w[ej]
    cnt = np.zeros(len(tgt_xy), dtype=np.int32)
    for i in range(0, len(sn), chunk):
        D = dijkstra(G, directed=True, indices=sn[i:i + chunk], limit=limit) + sd[i:i + chunk, None]
        best = np.minimum(D[:, cu] + au[None, :], D[:, cv] + av[None, :]) + td[None, :]
        cnt += (best <= limit).sum(axis=0).astype(np.int32)
    return cnt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shelters", default=os.path.join(REV, "shelters_base_v2_review.csv"))
    ap.add_argument("--tag", default="v3")
    a = ap.parse_args()
    g2.FIX = True
    g0.load_graph, g0.nearest_dist, g0.count_within = load_graph, nearest_dist, count_within
    o_read_csv, o_to_csv, o_to_pq = pd.read_csv, pd.DataFrame.to_csv, pd.DataFrame.to_parquet

    def read_csv(p, *k, **kw):
        if str(p).endswith(os.path.join("Shelter", "shelters_base.csv")):
            p = a.shelters
        return o_read_csv(p, *k, **kw)

    def to_csv(self, p=None, *k, **kw):
        if isinstance(p, str) and os.path.dirname(os.path.abspath(p)) == OUT:
            p = os.path.join(OUT, f"{os.path.splitext(os.path.basename(p))[0]}_{a.tag}_review.csv")
        return o_to_csv(self, p, *k, **kw)

    def to_parquet(self, p, *k, **kw):
        return o_to_pq(self, os.path.join(REV, f"grid_cells_{a.tag}_review.parquet"), *k, **kw)

    pd.read_csv, pd.DataFrame.to_csv, pd.DataFrame.to_parquet = read_csv, to_csv, to_parquet
    gpd.GeoDataFrame.to_parquet = to_parquet
    print(f"[v3] 칸=간선 투영점 연결, 쉼터=노드 연결, 중복 합산 수정, shelters={os.path.relpath(a.shelters)}", flush=True)
    g0.main()


if __name__ == "__main__":
    main()
