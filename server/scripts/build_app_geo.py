"""앱 디자인 개편용 지리 자료(원본 data/·src/는 읽기만, 결과는 새 파일).

1) server/data/walk_graph.npz — 도보 경로 그리기용 경량 보행 그래프(git 제외)
   · Gate 3와 같은 보행망(gate3_access_v3.load_graph('walk'): 최대 연결 덩어리)에서 노드 좌표(EPSG:5186)·간선(u, v, 길이)만 남긴다.
   · 칸(서울 100m 격자, nearest_walk.npz와 같은 순서)·쉼터(shelters.json 순서)마다 가장 가까운 간선과 그 위 투영 비율을 미리 계산해 둔다
     (gate3_access_v3.project와 같은 방식). 서버는 이 파일만 읽어 다익스트라로 경로를 만든다.
2) server/data/cell_dong.npz — 칸마다 행정동 이름(현재 위치 'OO동' 표시용, git 제외)
   · data/GIS/HangJeongDong_ver20261001.geojson(서울 427개 동)과 칸 중심점을 공간 결합.
3) mobile/src/assets/seoul_gu_ll.json — 카카오맵에 겹칠 25개 구 경계(위경도, 30m 단순화)
   · data/OSM/seoul_gu.parquet → 단순화 → EPSG:4326, 소수 5자리.
실행: /opt/anaconda3/envs/gate3-review/bin/python server/scripts/build_app_geo.py
"""
import json, os, sys, time
import numpy as np, geopandas as gpd
from pyproj import Transformer
from shapely.geometry import MultiPolygon

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src"))
import gate3_access_v3 as g3  # noqa: E402

OUTD = os.path.join(ROOT, "server", "data")
T0 = time.time()


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


# ---------- 1) 보행 그래프 ----------
u, v, w, xy, geom = g3.load_graph("walk")
log("보행망", len(xy), "노드", len(u), "간선")
cells = np.load(os.path.join(OUTD, "nearest_walk.npz"))
cxy = np.c_[cells["x"], cells["y"]]
ctd, cej, cfr = g3.project(geom, cxy)
log("칸 투영", len(cxy))
sh = json.load(open(os.path.join(OUTD, "shelters.json"), encoding="utf-8"))
to5186 = Transformer.from_crs(4326, 5186, always_xy=True)
sx, sy = to5186.transform(np.array([s["lon"] for s in sh]), np.array([s["lat"] for s in sh]))
sxy = np.c_[sx, sy]
std, sej, sfr = g3.project(geom, sxy)
log("쉼터 투영", len(sxy), "최대 연결 거리", round(float(std.max()), 1))
# 양방향 인접 행렬(CSR)을 미리 만들어 둔다: 같은 두 노드 사이 여러 간선은 가장 짧은 것만(서버는 읽기만 → 메모리·시간 절약)
from scipy.sparse import csr_matrix  # noqa: E402
rows, cols, ws = np.r_[u, v], np.r_[v, u], np.r_[w, w].astype(np.float64)
order = np.lexsort((ws, cols, rows))
rows, cols, ws = rows[order], cols[order], ws[order]
first = np.r_[True, (rows[1:] != rows[:-1]) | (cols[1:] != cols[:-1])]
G = csr_matrix((ws[first], (rows[first], cols[first])), shape=(len(xy), len(xy)))
G.sort_indices()
np.savez_compressed(os.path.join(OUTD, "walk_graph.npz"),
                    xy=xy.astype(np.float64), u=u.astype(np.int32), v=v.astype(np.int32), w=w.astype(np.float32),
                    indptr=G.indptr.astype(np.int32), indices=G.indices.astype(np.int32), data=G.data.astype(np.float64),
                    cell_edge=cej.astype(np.int32), cell_frac=cfr.astype(np.float32), cell_snap=ctd.astype(np.float32),
                    sh_edge=sej.astype(np.int32), sh_frac=sfr.astype(np.float32), sh_snap=std.astype(np.float32),
                    sh_xy=sxy.astype(np.float64), cell_xy=cxy.astype(np.float64))
log("walk_graph.npz", os.path.getsize(os.path.join(OUTD, "walk_graph.npz")) // 1024, "KB")

# ---------- 2) 칸 → 행정동 ----------
d = gpd.read_file(os.path.join(ROOT, "data", "GIS", "HangJeongDong_ver20261001.geojson"))
d = d[d["sidonm"] == "서울특별시"].to_crs(5186)
pts = gpd.GeoDataFrame({"i": np.arange(len(cxy))}, geometry=gpd.points_from_xy(cxy[:, 0], cxy[:, 1]), crs=5186)
j = gpd.sjoin(pts, d[["adm_nm", "sggnm", "geometry"]], how="left", predicate="within").drop_duplicates("i").sort_values("i")
dong = j["adm_nm"].fillna("").str.split().str[-1].to_numpy().astype(str)
# 경계에 걸려 빠진 칸은 가장 가까운 동
miss = dong == ""
if miss.any():
    near = gpd.sjoin_nearest(pts[miss], d[["adm_nm", "geometry"]], how="left").drop_duplicates("i").sort_values("i")
    dong[miss] = near["adm_nm"].str.split().str[-1].to_numpy().astype(str)
np.savez_compressed(os.path.join(OUTD, "cell_dong.npz"), dong=dong)
log("cell_dong.npz", len(dong), "칸, 빈 칸", int((dong == "").sum()), "동 종류", len(set(dong)))

# ---------- 3) 구 경계 위경도 ----------
g = gpd.read_parquet(os.path.join(ROOT, "data", "OSM", "seoul_gu.parquet"))
g["geometry"] = g.geometry.simplify(30)
g = g.to_crs(4326)
items = []
for _, r in g.iterrows():
    polys = r.geometry.geoms if isinstance(r.geometry, MultiPolygon) else [r.geometry]
    rings = [[[round(y, 5), round(x, 5)] for x, y in p.exterior.coords] for p in polys]
    c = r.geometry.representative_point()
    items.append({"gu": r["gu"], "rings": rings, "c": [round(c.y, 5), round(c.x, 5)],
                  "bbox": [round(r.geometry.bounds[1], 5), round(r.geometry.bounds[0], 5), round(r.geometry.bounds[3], 5), round(r.geometry.bounds[2], 5)]})
out = os.path.join(ROOT, "mobile", "src", "assets", "seoul_gu_ll.json")
json.dump({"items": items, "source": "vuski/admdongkor ver20261001 → seoul_gu.parquet, 30m 단순화, [위도, 경도]"},
          open(out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
log(out, os.path.getsize(out) // 1024, "KB", len(items), "구")
