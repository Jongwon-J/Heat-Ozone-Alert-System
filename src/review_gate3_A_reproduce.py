"""
검토 A-1: 원본 코드(build_shelters → gate3_access → gate3_friedman)를 고치지 않고 그대로 다시 실행한다.
쓰기·읽기 경로만 가로채서 원본 data/·output/ 파일을 덮어쓰지 않게 한다.
  data/Shelter/shelters_base.csv   → output/review/shelters_base_review.csv (gate3_access도 이것을 읽음)
  data/OSM/grid_cells.parquet      → output/review/grid_cells_review.parquet
  output/gate3_*.csv               → output/gate3_*_review.csv
실행: python src/review_gate3_A_reproduce.py
"""
import os, sys, time
import pandas as pd, geopandas as gpd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from review_gate3_common import ROOT, DATA, OUT, review_path

PROTECT = (DATA, OUT)
_written = []


def _redirect(path, write):
    if not isinstance(path, (str, os.PathLike)):
        return path
    p = os.path.abspath(path)
    if p.endswith(os.path.join("Shelter", "shelters_base.csv")) or p.endswith("grid_cells.parquet"):
        new = review_path(p)
        if write or os.path.exists(new):
            return new
        return p
    if write:
        if "_review" in os.path.basename(p) or os.path.join("output", "review") in p:
            return p
        if p.startswith(PROTECT):
            return review_path(p)
    return p


def install_guards():
    o_to_csv, o_to_pq, o_gto_pq, o_read_csv = pd.DataFrame.to_csv, pd.DataFrame.to_parquet, gpd.GeoDataFrame.to_parquet, pd.read_csv

    def to_csv(self, path=None, *a, **k):
        np_ = _redirect(path, True); _written.append(np_); return o_to_csv(self, np_, *a, **k)

    def to_parquet(self, path, *a, **k):
        np_ = _redirect(path, True); _written.append(np_); return o_to_pq(self, np_, *a, **k)

    def gto_parquet(self, path, *a, **k):
        np_ = _redirect(path, True); _written.append(np_); return o_gto_pq(self, np_, *a, **k)

    def read_csv(path, *a, **k):
        return o_read_csv(_redirect(path, False), *a, **k)

    pd.DataFrame.to_csv, pd.DataFrame.to_parquet, gpd.GeoDataFrame.to_parquet, pd.read_csv = to_csv, to_parquet, gto_parquet, read_csv


def main():
    install_guards()
    import build_shelters, gate3_access, gate3_friedman
    t = time.time()
    print("== build_shelters", flush=True); build_shelters.main()
    print("== gate3_access", flush=True); gate3_access.main()
    print("== gate3_friedman", flush=True); gate3_friedman.main()
    print(f"끝 ({time.time()-t:.0f}s). 쓴 파일:")
    for w in _written:
        assert "_review" in os.path.basename(w), f"원본 경로에 쓰기 시도: {w}"
        print("  ", os.path.relpath(w, ROOT))


if __name__ == "__main__":
    main()
