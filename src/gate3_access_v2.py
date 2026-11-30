"""
gate3_access.py 검토 수정본 (2026-11-30 독립 검토). 원본은 그대로 두고, 방법(사전 고정 규칙)은 바꾸지 않는다.

수정 1건 (버그): scipy coo_matrix(...).tocsr()는 같은 (행, 열) 칸이 여러 번 나오면 값을 '더한다'.
  ① 가상 출발점 → 쉼터 노드: 쉼터 여러 곳이 같은 보행망 노드에 붙으면 연결 거리(snap)가 합쳐져 길어진다
     (예: 상암쉼터·미디어노동자쉼터, 정제본과 중복 추가된 전용 쉼터 7곳 등)
  ② 같은 두 노드를 잇는 OSM 간선이 2개 이상이면(보행망 311쌍) 길이가 합쳐져 그 구간이 실제보다 길어진다
  → 같은 칸은 '최솟값'만 남긴 뒤 행렬을 만든다 (_min_coo). 원본 함수는 gate3_access에서 그대로 가져와 쓴다.

실행: python src/gate3_access_v2.py --shelters <csv> --tag <이름> [--no-graph-fix]
출력: output/gate3_{access_by_gu,gate3,scenarios,scenarios_by_gu}_<tag>_review.csv, output/review/grid_cells_<tag>_review.parquet
"""
import argparse, os, sys
import numpy as np, pandas as pd, geopandas as gpd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra, connected_components
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate3_access as g0
from review_gate3_common import OUT, REV

FIX = True


def _min_coo(rows, cols, data, shape):
    """같은 (행, 열)이 여러 번 나오면 가장 작은 값만 남긴 CSR 행렬 (FIX=False면 원본처럼 합산)."""
    if not FIX:
        return coo_matrix((data, (rows, cols)), shape=shape).tocsr()
    df = pd.DataFrame({"r": rows, "c": cols, "w": data}).groupby(["r", "c"], sort=False)["w"].min().reset_index()
    return coo_matrix((df["w"].to_numpy(), (df["r"].to_numpy(), df["c"].to_numpy())), shape=shape).tocsr()


def nearest_dist(u, v, w, xy, src_xy, tgt_xy):
    N = len(xy)
    tree = cKDTree(xy)
    sd, sn = tree.query(src_xy)
    td, tn = tree.query(tgt_xy)
    S = N
    G = _min_coo(np.r_[u, v, np.full(len(sn), S)], np.r_[v, u, sn], np.r_[w, w, sd], (N + 1, N + 1))
    dist = dijkstra(G, directed=True, indices=S)
    return td + dist[tn], td, sd


def count_within(u, v, w, xy, src_xy, tgt_xy, limit=g0.BANDS[10], chunk=150):
    N = len(xy)
    tree = cKDTree(xy)
    sd, sn = tree.query(src_xy)
    td, tn = tree.query(tgt_xy)
    G = _min_coo(np.r_[u, v], np.r_[v, u], np.r_[w, w], (N, N))
    cnt = np.zeros(len(tgt_xy), dtype=np.int32)
    for i in range(0, len(sn), chunk):
        D = dijkstra(G, directed=True, indices=sn[i:i + chunk], limit=limit)
        D = D + sd[i:i + chunk, None]
        cnt += ((D[:, tn] + td[None, :]) <= limit).sum(axis=0).astype(np.int32)
    return cnt


def main():
    global FIX
    ap = argparse.ArgumentParser()
    ap.add_argument("--shelters", default=os.path.join(REV, "shelters_base_v2_review.csv"))
    ap.add_argument("--tag", default="v2")
    ap.add_argument("--no-graph-fix", action="store_true")
    a = ap.parse_args()
    FIX = not a.no_graph_fix
    # 원본 main()을 그대로 쓰되, 거리 함수·입력·출력 경로만 바꾼다
    g0.nearest_dist, g0.count_within = nearest_dist, count_within
    o_read_csv, o_to_csv, o_to_pq = pd.read_csv, pd.DataFrame.to_csv, pd.DataFrame.to_parquet

    def read_csv(p, *k, **kw):
        if str(p).endswith(os.path.join("Shelter", "shelters_base.csv")):
            p = a.shelters
        return o_read_csv(p, *k, **kw)

    def to_csv(self, p=None, *k, **kw):
        if isinstance(p, str) and os.path.dirname(os.path.abspath(p)) == OUT:
            b = os.path.splitext(os.path.basename(p))[0]
            p = os.path.join(OUT, f"{b}_{a.tag}_review.csv")
        return o_to_csv(self, p, *k, **kw)

    def to_parquet(self, p, *k, **kw):
        return o_to_pq(self, os.path.join(REV, f"grid_cells_{a.tag}_review.parquet"), *k, **kw)

    pd.read_csv, pd.DataFrame.to_csv, pd.DataFrame.to_parquet = read_csv, to_csv, to_parquet
    gpd.GeoDataFrame.to_parquet = to_parquet
    print(f"[v2] shelters={os.path.relpath(a.shelters)} tag={a.tag} graph_fix={FIX}", flush=True)
    g0.main()


if __name__ == "__main__":
    main()
