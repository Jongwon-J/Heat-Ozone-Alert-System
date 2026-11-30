"""
검토 F: 쉼터에서 보행거리 3km 넘는 근무 가능 칸의 위치 확인 + (진단) 3km 초과 칸을 뺀 구별 평균·순위.
위치 확인: 칸 중심 → 행정동(행정동 경계 geojson) + OSM 추출본의 이름 있는 면 지물(공항·공원·산·군사·묘지 등).
판정에는 쓰지 않는다.
출력: output/review/F_far_cells_review.csv(칸별), output/review/F_far_clusters_review.csv(덩어리별), output/review/F_far_review.txt
"""
import glob, os, sys
import numpy as np, pandas as pd, geopandas as gpd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from pyproj import Transformer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from review_gate3_common import DATA, OSMD, OUT, REV

L = []
TO4326 = Transformer.from_crs(5186, 4326, always_xy=True)


def say(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); L.append(s)


def osm_areas(bbox):
    from pyrosm import OSM
    pbf = sorted(glob.glob(os.path.join(OSMD, "south-korea-*.osm.pbf")))[-1]
    osm = OSM(pbf, bounding_box=list(bbox))
    f = {"aeroway": ["aerodrome"], "leisure": ["park", "nature_reserve", "golf_course"],
         "landuse": ["military", "cemetery", "industrial", "railway", "forest", "reservoir", "landfill"],
         "boundary": ["national_park", "protected_area"], "natural": ["wood", "water"], "amenity": ["university", "college"]}
    g = osm.get_data_by_custom_criteria(custom_filter=f, filter_type="keep", keep_nodes=False, keep_ways=True, keep_relations=True)
    g = g[g["name"].notna() & g.geometry.geom_type.isin(["Polygon", "MultiPolygon"])].to_crs(5186)
    kind = np.select([g.get("aeroway", pd.Series(index=g.index)).notna(), g.get("boundary", pd.Series(index=g.index)).notna(),
                      g.get("leisure", pd.Series(index=g.index)).notna(), g.get("landuse", pd.Series(index=g.index)).notna(),
                      g.get("amenity", pd.Series(index=g.index)).notna()], ["공항", "보호구역", "공원·레저", "토지이용", "대학"], "자연")
    return g.assign(kind=kind)[["name", "kind", "geometry"]]


def run(tag, path):
    g = pd.read_parquet(path)
    c = g[g["work50"] & g["dist_base"].notna()].copy()
    far = c[c["dist_base"] > 3000].copy()
    say(f"\n### {tag}: 3km 초과 칸 {len(far)} / 연결된 근무 칸 {len(c)}")
    say("구별:", far["gu"].value_counts().to_dict())
    base = c.groupby("gu")["dist_base"].mean()
    cut = c[c["dist_base"] <= 3000].groupby("gu")["dist_base"].mean()
    t = pd.DataFrame({"평균m": base, "순위": base.rank(ascending=False).astype(int), "3km이하평균m": cut,
                      "3km이하순위": cut.rank(ascending=False).astype(int), "3km초과칸": far["gu"].value_counts()}).fillna({"3km초과칸": 0})
    t = t.sort_values("순위")
    say(t.round(1).to_string())
    a, b = set(t.index[t["순위"] <= 5]), set(t.index[t["3km이하순위"] <= 5])
    say(f"3km 초과 제외 상위 5: {sorted(b)} | 본값 상위 5와 겹침 {len(a & b)}/5 | 빠진 구 {sorted(a - b)} 들어온 구 {sorted(b - a)}")
    return far, t


def main():
    far, t0 = run("원본", os.path.join(REV, "grid_cells_review.parquet"))
    far2, t2 = run("수정본 v2", os.path.join(REV, "grid_cells_v2_review.parquet"))
    t0.to_csv(os.path.join(REV, "F_cut3km_by_gu_review.csv"), encoding="utf-8-sig", float_format="%.1f")
    hj = gpd.read_file(os.path.join(DATA, "GIS", "HangJeongDong_ver20261001.geojson"))
    hj = hj[hj["sidonm"] == "서울특별시"].to_crs(5186)
    pts = gpd.GeoDataFrame(far, geometry=gpd.points_from_xy(far["x"], far["y"]), crs=5186)
    pts = gpd.sjoin(pts, hj[["adm_nm", "geometry"]], predicate="within", how="left").drop(columns="index_right")
    lon, lat = TO4326.transform(pts["x"].to_numpy(), pts["y"].to_numpy())
    pts["경도"], pts["위도"] = lon.round(5), lat.round(5)
    pts["행정동"] = pts["adm_nm"].str.split().str[-1]
    # 붙어 있는 칸(중심 거리 ≤ 150m)끼리 덩어리로 묶기
    xy = pts[["x", "y"]].to_numpy()
    pr = np.array(list(cKDTree(xy).query_pairs(150.0)))
    A = coo_matrix((np.ones(len(pr)), (pr[:, 0], pr[:, 1])), shape=(len(xy), len(xy))) if len(pr) else coo_matrix((len(xy), len(xy)))
    _, lab = connected_components(A, directed=False)
    pts["덩어리"] = lab
    bbox = gpd.GeoSeries(pts.geometry, crs=5186).buffer(1500).to_crs(4326).total_bounds
    areas = osm_areas(bbox)
    say(f"OSM 이름 있는 면 지물 {len(areas)}개 로드")
    j = gpd.sjoin(pts[["geometry"]], areas, predicate="within", how="left")
    inside = j.groupby(level=0).apply(lambda d: " / ".join(sorted({f"{n}({k})" for n, k in zip(d["name"], d["kind"]) if isinstance(n, str)})))
    pts["포함된_OSM지물"] = inside.reindex(pts.index).fillna("")
    near = gpd.sjoin_nearest(pts[["geometry"]], areas, how="left", distance_col="거리m", max_distance=800)
    near = near.sort_values("거리m").groupby(level=0).first()
    pts["가까운_OSM지물"] = (near["name"] + "(" + near["kind"] + ", " + near["거리m"].round(0).astype("Int64").astype(str) + "m)").reindex(pts.index)
    out = pts[["gu", "행정동", "x", "y", "경도", "위도", "dist_base", "덩어리", "포함된_OSM지물", "가까운_OSM지물"]].rename(columns={"dist_base": "보행거리m"})
    out.sort_values(["gu", "덩어리", "보행거리m"]).to_csv(os.path.join(REV, "F_far_cells_review.csv"), index=False, encoding="utf-8-sig", float_format="%.1f")

    def summ(d):
        from collections import Counter
        inn = Counter(s for v in d["포함된_OSM지물"] for s in v.split(" / ") if s)
        nr = Counter(v for v in d["가까운_OSM지물"].dropna())
        return pd.Series({"칸수": len(d), "구": "·".join(sorted(d["gu"].unique())), "행정동": "·".join(sorted(d["행정동"].dropna().unique())),
                          "중심_경도": round(float(d["경도"].mean()), 4), "중심_위도": round(float(d["위도"].mean()), 4),
                          "보행거리_최소~최대m": f"{d['보행거리m'].min():.0f}~{d['보행거리m'].max():.0f}" if '보행거리m' in d else "",
                          "포함_지물(칸수)": "; ".join(f"{k}×{v}" for k, v in inn.most_common(4)),
                          "근처_지물": "; ".join(k for k, _ in nr.most_common(2))})

    cl = out.groupby("덩어리").apply(summ).sort_values("칸수", ascending=False)
    cl.to_csv(os.path.join(REV, "F_far_clusters_review.csv"), encoding="utf-8-sig")
    pd.set_option("display.width", 300); pd.set_option("display.max_colwidth", 80)
    say("\n덩어리별 위치 (칸 수 큰 순):")
    say(cl.to_string())
    with open(os.path.join(REV, "F_far_review.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
