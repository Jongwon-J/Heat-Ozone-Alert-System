"""
Gate 3 독립 검토(2026-11-30)용 공통 경로·도구. 원본 data/·output/ 파일은 읽기만 하고, 결과는 *_review 이름의 새 파일로 쓴다.
"""
import os
import geopandas as gpd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA, OUT = os.path.join(ROOT, "data"), os.path.join(ROOT, "output")
SH, OSMD = os.path.join(DATA, "Shelter"), os.path.join(DATA, "OSM")
REV = os.path.join(OUT, "review")          # 검토용 중간 산출물 (새 폴더)
os.makedirs(REV, exist_ok=True)
SEED = 20261130


def review_path(path):
    """data/·output/ 아래 원본 경로 → output/ 아래 *_review 경로 (원본을 덮어쓰지 않기 위함)."""
    base, ext = os.path.splitext(os.path.basename(path))
    if os.path.dirname(os.path.abspath(path)) == OUT:
        return os.path.join(OUT, f"{base}_review{ext}")
    return os.path.join(REV, f"{base}_review{ext}")


def seoul_gu_from_geojson(crs=5186):
    """행정동 경계에서 직접 구 경계를 다시 만든다 (seoul_gu.parquet와 독립)."""
    g = gpd.read_file(os.path.join(DATA, "GIS", "HangJeongDong_ver20261001.geojson"))
    s = g[g["sidonm"] == "서울특별시"].to_crs(crs)
    return s.dissolve(by="sggnm", as_index=False)[["sggnm", "geometry"]].rename(columns={"sggnm": "gu"})
