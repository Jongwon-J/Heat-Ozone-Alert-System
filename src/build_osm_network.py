"""
OSM 대한민국 추출본에서 서울(+경계 밖 2km) 보행망·차도망을 뽑아 저장한다.
입력: data/OSM/south-korea-*.osm.pbf, data/GIS/HangJeongDong_ver20261001.geojson
출력: data/OSM/seoul_{walk,drive}_{nodes,edges}.parquet, data/OSM/seoul_gu.parquet (구 경계, EPSG:5186)
확정안 v26 4장: 거리는 EPSG:5186(미터). 근무 가능 칸 판정은 차도(자동차전용도로 제외), 거리는 보행망.
"""
import glob, os, sys, time
import geopandas as gpd
from pyrosm import OSM

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OSMD = os.path.join(ROOT, "data", "OSM")
CRS = 5186


def main():
    t0 = time.time()
    g = gpd.read_file(os.path.join(ROOT, "data", "GIS", "HangJeongDong_ver20261001.geojson"))
    seoul = g[g["sidonm"] == "서울특별시"].to_crs(CRS)
    gu = seoul.dissolve(by="sggnm", as_index=False)[["sggnm", "geometry"]].rename(columns={"sggnm": "gu"})
    gu.to_parquet(os.path.join(OSMD, "seoul_gu.parquet"))
    bbox = gu.buffer(2000).to_crs(4326).total_bounds  # 경계 밖 2km까지 (이웃 시 길로 돌아가는 경우 포함)
    pbf = sorted(glob.glob(os.path.join(OSMD, "south-korea-*.osm.pbf")))[-1]
    print("pbf:", os.path.basename(pbf), "bbox:", bbox.round(4).tolist(), flush=True)
    osm = OSM(pbf, bounding_box=list(bbox))
    for kind, nt in (("walk", "walking"), ("drive", "driving")):
        nodes, edges = osm.get_network(network_type=nt, nodes=True)
        keep = [c for c in ("id", "u", "v", "length", "highway", "oneway", "motorroad", "name", "geometry") if c in edges.columns]
        edges = edges[keep].to_crs(CRS)
        nodes = nodes[["id", "geometry"]].to_crs(CRS)
        edges.to_parquet(os.path.join(OSMD, f"seoul_{kind}_edges.parquet"))
        nodes.to_parquet(os.path.join(OSMD, f"seoul_{kind}_nodes.parquet"))
        print(f"{kind}: nodes {len(nodes):,}, edges {len(edges):,}  ({time.time()-t0:.0f}s)", flush=True)


if __name__ == "__main__":
    main()
