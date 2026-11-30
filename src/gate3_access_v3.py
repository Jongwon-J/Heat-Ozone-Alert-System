"""
gate3_access.py 검토 수정본 v3 (2026-11-30). 원본·v2는 그대로 두고 새 파일로 둔다.

v2에서 이어받은 것
- 희소행렬 중복 합산 수정(같은 (행, 열)은 최솟값만, gate3_access_v2._min_coo)
- 쉼터 목록: build_shelters_v2 결과(기준 1,045곳, 전용 쉼터 중복 7곳 제거)

v3에서 바꾼 것: 칸·쉼터 연결 방식 (확정안 v26 4장 ③ "칸 중심과 쉼터를 가장 가까운 보행로 지점에 연결")
- 칸 중심 → 가장 가까운 간선(엣지) 위의 투영점. 연결 거리 td > 50m인 칸은 '연결 안 됨'으로 제외.
- 쉼터 → 가장 가까운 간선 위의 투영점. 거리와 상관없이 모두 연결하고 연결 거리 sd를 경로에 더한다
  (확정안 4장의 50m 제한은 칸에만 적용, 2026-11-30 결정). 진단용으로 --shelter-snap-max <m>을 주면 그 거리 초과 쉼터를 뺀다.
- 구간 길이: 투영점→u = (투영 위치 / 간선 기하 길이) × 간선 length(OSM 길이), 투영점→v = length − 그 값.
- 다중 출발 다익스트라: 가상 출발점 → 쉼터 간선의 양 끝 노드 u, v에 각각 (sd + 투영점→u), (sd + 투영점→v) 간선.
- 칸 거리 = td + min( dist[u] + 투영점→u, dist[v] + 투영점→v,
                     같은 간선 위 쉼터가 있으면 sd + |칸 위치 − 쉼터 위치| × length ) (간선 위 직접 거리 후보)
- G2(차도망)·G3(100m 칸)·시나리오·10분 내 쉼터 수에도 같은 연결을 쓴다.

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


SHELTER_SNAP_MAX = np.inf   # 쉼터 연결 거리 제한 없음(확정안 4장 50m 제한은 칸에만). 진단용으로 --shelter-snap-max 50 등


def project_shelters(geom, src_xy):
    """쉼터 → 간선 투영점. 연결 거리 SHELTER_SNAP_MAX 초과 쉼터는 뺀다."""
    sd, se, sf = project(geom, src_xy)
    keep = sd <= SHELTER_SNAP_MAX
    lim = "제한 없음" if np.isinf(SHELTER_SNAP_MAX) else f"{SHELTER_SNAP_MAX:g}m 초과 제외 {int((~keep).sum())}곳"
    g0.log(f"  쉼터 간선 연결: {int(keep.sum())}/{len(sd)}곳 사용({lim}), 연결 거리 50m 초과 {int((sd > 50).sum())}곳 (최대 {sd.max():.1f}m)")
    return sd[keep], se[keep], sf[keep]


def nearest_dist(u, v, w, xy, geom, src_xy, tgt_xy):
    N = len(xy)
    sd, se, sf = project_shelters(geom, src_xy)
    S = np.full(len(se), N)
    G = g2._min_coo(np.r_[u, v, S, S], np.r_[v, u, u[se], v[se]],
                    np.r_[w, w, sd + sf * w[se], sd + (1 - sf) * w[se]], (N + 1, N + 1))
    dist = dijkstra(G, directed=True, indices=N)
    td, ej, fr = project(geom, tgt_xy)
    d = td + np.minimum(dist[u[ej]] + fr * w[ej], dist[v[ej]] + (1 - fr) * w[ej])
    # 칸과 쉼터가 같은 간선 위에 있으면 간선 위 직접 거리도 후보
    on = pd.DataFrame({"e": se, "f": sf, "sd": sd})
    hit = np.isin(ej, se)
    for k in np.where(hit)[0]:
        s = on[on["e"] == ej[k]]
        d[k] = min(d[k], td[k] + float((s["sd"] + np.abs(fr[k] - s["f"]) * w[ej[k]]).min()))
    return d, td, sd


def count_within(u, v, w, xy, geom, src_xy, tgt_xy, limit=g0.BANDS[10], chunk=60):
    """칸마다 망 거리 limit 안 쉼터 수. 쉼터 s → 노드 x = min(sd + 투영점→u + D[u,x], sd + 투영점→v + D[v,x])."""
    N = len(xy)
    sd, se, sf = project_shelters(geom, src_xy)
    G = g2._min_coo(np.r_[u, v], np.r_[v, u], np.r_[w, w], (N, N))
    td, ej, fr = project(geom, tgt_xy)
    cu, cv = u[ej], v[ej]
    au, av = fr * w[ej], (1 - fr) * w[ej]
    cells_on = pd.Series(np.arange(len(ej))).groupby(ej).apply(np.asarray).to_dict()
    cnt = np.zeros(len(tgt_xy), dtype=np.int32)
    for i in range(0, len(se), chunk):
        e_, f_, s_ = se[i:i + chunk], sf[i:i + chunk], sd[i:i + chunk]
        k = len(e_)
        D = dijkstra(G, directed=True, indices=np.r_[u[e_], v[e_]], limit=limit)
        Ds = np.minimum(D[:k] + (s_ + f_ * w[e_])[:, None], D[k:] + (s_ + (1 - f_) * w[e_])[:, None])
        del D
        best = np.minimum(Ds[:, cu] + au[None, :], Ds[:, cv] + av[None, :]) + td[None, :]
        del Ds
        for j in range(k):                                   # 같은 간선 위 직접 거리
            c = cells_on.get(e_[j])
            if c is not None:
                best[j, c] = np.minimum(best[j, c], s_[j] + np.abs(fr[c] - f_[j]) * w[e_[j]] + td[c])
        cnt += (best <= limit).sum(axis=0).astype(np.int32)
    return cnt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shelters", default=os.path.join(REV, "shelters_base_v2_review.csv"))
    ap.add_argument("--tag", default="v3")
    ap.add_argument("--shelter-snap-max", type=float, default=np.inf)
    a = ap.parse_args()
    global SHELTER_SNAP_MAX
    SHELTER_SNAP_MAX = a.shelter_snap_max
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
    print(f"[v3] 칸·쉼터=간선 투영점 연결(칸 50m 제한, 쉼터 {'제한 없음' if np.isinf(SHELTER_SNAP_MAX) else f'{SHELTER_SNAP_MAX:g}m'}), 같은 간선 직접 거리 포함, 중복 합산 수정, shelters={os.path.relpath(a.shelters)}", flush=True)
    g0.main()


if __name__ == "__main__":
    main()
