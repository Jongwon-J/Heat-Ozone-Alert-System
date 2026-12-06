"""지도 화면용 서울 25개 구 SVG 경로(단순화). 입력 data/OSM/seoul_gu.parquet(읽기만) → mobile/src/assets/seoul_gu.json"""
import json, os
import geopandas as gpd
from shapely.geometry import MultiPolygon

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
g = gpd.read_parquet(os.path.join(ROOT, "data", "OSM", "seoul_gu.parquet"))
g["geometry"] = g.geometry.simplify(60)
xmin, ymin, xmax, ymax = g.total_bounds
W = 1000.0
s = W / (xmax - xmin)
H = (ymax - ymin) * s


def ring(c):
    pts = [f"{(x - xmin) * s:.1f},{(ymax - y) * s:.1f}" for x, y in c]
    return "M" + "L".join(pts) + "Z"


items = []
for _, r in g.iterrows():
    polys = r.geometry.geoms if isinstance(r.geometry, MultiPolygon) else [r.geometry]
    d = "".join(ring(p.exterior.coords) for p in polys)
    c = r.geometry.representative_point()
    items.append({"gu": r["gu"], "d": d, "cx": round((c.x - xmin) * s, 1), "cy": round((ymax - c.y) * s, 1)})
out = os.path.join(ROOT, "mobile", "src", "assets", "seoul_gu.json")
json.dump({"width": W, "height": round(H, 1), "items": items, "source": "vuski/admdongkor ver20261001 → seoul_gu.parquet, 60m 단순화"},
          open(out, "w", encoding="utf-8"), ensure_ascii=False)
print(out, os.path.getsize(out), "bytes", len(items))
