"""
쉼터 안내용 사전 계산표 만들기 (앱 서버 전용, 원본 src/·data/는 읽기만 한다).

- 쉼터: build_shelters_v2.py 결과(output/review/shelters_base_v2_review.csv)의 기준 집합 set_base 1,045곳
  · 운영시간·위경도는 data/Shelter/냉방매칭_결과.csv(무더위쉼터), 이동노동자전용쉼터_목록_v3.xlsx(전용 목록 추가분)에서 붙인다.
  · 없는 값은 비워 둔다(앱에서 '준비 중'). 지어내지 않는다.
- 격자: gate3_access.build_grid와 같은 서울 100m 칸(EPSG:5186, 칸 중심이 속한 구)
- 거리: gate3_access_v3의 간선 투영점 연결 방식 그대로(load_graph, project, project_shelters)
  · 쉼터마다 간선 양 끝 노드에서 거리 제한(limit) 다익스트라 → 칸까지 거리, 같은 간선 위 직접 거리 후보 포함
    (gate3_access_v3.count_within과 같은 식) → 칸마다 가장 가까운 5곳만 남긴다.
  · 보행망(walk): 칸 연결 거리 50m 초과 칸은 '연결 안 됨'(확정안 4장). 차도망(drive): 같은 방식, 같은 50m 기준.
출력(git 제외): server/data/shelters.json, server/data/nearest_walk.npz, server/data/nearest_drive.npz
실행: /opt/anaconda3/envs/gate3-review/bin/python server/scripts/build_shelter_table.py
"""
import json, os, sys, time
import numpy as np, pandas as pd, geopandas as gpd
from pyproj import Transformer

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src"))
import gate3_access as g0          # noqa: E402  (build_grid, SNAP_MAX)
import gate3_access_v2 as g2       # noqa: E402  (_min_coo)
import gate3_access_v3 as g3       # noqa: E402  (load_graph, project, project_shelters)

from scipy.sparse.csgraph import dijkstra  # noqa: E402

OUTD = os.path.join(ROOT, "server", "data")
os.makedirs(OUTD, exist_ok=True)
K = 5
LIMIT = {"walk": 3000.0, "drive": 6000.0}   # 이 거리 안의 쉼터만 후보(없으면 칸 목록이 5개보다 짧음)
CHUNK = {"walk": 16, "drive": 40}
TO_WGS = Transformer.from_crs(5186, 4326, always_xy=True)
T0 = time.time()

INDOOR = {"공공청사": "실내", "복지·문화·체육시설": "실내", "종교시설": "실내", "유통·판매·서비스시설": "실내",
          "의료시설": "실내", "특수근로자 쉼터": "실내", "스마트쉼터": "야외"}   # '기타'는 확인 불가 → None


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


def norm(s):
    return " ".join(str(s).split()) if isinstance(s, str) else ""


def shelters():
    s = pd.read_csv(os.path.join(ROOT, "output", "review", "shelters_base_v2_review.csv"))
    s = s[s["set_base"].astype(bool)].reset_index(drop=True)
    y = pd.read_csv(os.path.join(ROOT, "data", "Shelter", "냉방매칭_결과.csv"))
    y["k"] = y["쉼터명칭"].map(norm) + "|" + y["도로명주소"].map(norm)
    y = y.drop_duplicates("k").set_index("k")
    ded = pd.read_excel(os.path.join(ROOT, "data", "Shelter", "이동노동자전용쉼터_목록_v3.xlsx"), sheet_name="목록")
    ded = ded.set_index(ded["쉼터명"].astype(str).str.strip())
    lon, lat = TO_WGS.transform(s["x"].to_numpy(), s["y"].to_numpy())
    out = []
    for i, r in s.iterrows():
        k = norm(r["쉼터명칭"]) + "|" + norm(r["도로명주소"])
        days = start = end = None
        if k in y.index:
            m = y.loc[k]
            days = m["기본운영_요일"] if isinstance(m["기본운영_요일"], str) else None
            start = m["기본운영_시작시간"] if isinstance(m["기본운영_시작시간"], str) else None
            end = m["기본운영_종료시간"] if isinstance(m["기본운영_종료시간"], str) else None
        elif r["쉼터명칭"] in ded.index:   # 전용 목록에서 추가된 행
            d = ded.loc[r["쉼터명칭"]]
            days, start, end = str(d["운영 요일"]), str(d["시작"]), str(d["종료"])
        cat = str(r["시설구분2"]).replace("?", "·")
        out.append({
            "id": int(i), "name": r["쉼터명칭"],
            "kind": "mobile_worker" if bool(r["전용"]) else "heat_shelter",
            "category": cat,
            "indoor": INDOOR.get(cat),            # None = 확인 불가
            "hours": {"days": days, "start": start, "end": end} if (days or start) else None,
            "address": None if pd.isna(r["도로명주소"]) else " ".join(str(r["도로명주소"]).split()),
            "lat": round(float(lat[i]), 6), "lon": round(float(lon[i]), 6),
        })
    log(f"쉼터 {len(out)}곳, 운영시간 있음 {sum(o['hours'] is not None for o in out)}, 실내/야외 확인 {sum(o['indoor'] is not None for o in out)}")
    return s, out


def knn(kind, sh_xy, cells_xy):
    u, v, w, xy, geom = g3.load_graph(kind)
    N = len(xy)
    sd, se, sf = g3.project_shelters(geom, sh_xy)        # SHELTER_SNAP_MAX = inf → 모든 쉼터 사용(순서 유지)
    assert len(sd) == len(sh_xy)
    G = g2._min_coo(np.r_[u, v], np.r_[v, u], np.r_[w, w], (N, N))
    td, ej, fr = g3.project(geom, cells_xy)
    cu, cv = u[ej], v[ej]
    au, av = fr * w[ej], (1 - fr) * w[ej]
    cells_on = pd.Series(np.arange(len(ej))).groupby(ej).apply(np.asarray).to_dict()
    C = len(cells_xy)
    best_d = np.full((K, C), np.inf, dtype=np.float64)
    best_i = np.full((K, C), -1, dtype=np.int32)
    lim, ch = LIMIT[kind], CHUNK[kind]
    for i in range(0, len(se), ch):
        e_, f_, s_ = se[i:i + ch], sf[i:i + ch], sd[i:i + ch]
        k = len(e_)
        D = dijkstra(G, directed=True, indices=np.r_[u[e_], v[e_]], limit=lim)
        Ds = np.minimum(D[:k] + (s_ + f_ * w[e_])[:, None], D[k:] + (s_ + (1 - f_) * w[e_])[:, None])
        del D
        b = np.minimum(Ds[:, cu] + au[None, :], Ds[:, cv] + av[None, :]) + td[None, :]
        del Ds
        for j in range(k):
            c = cells_on.get(e_[j])
            if c is not None:
                b[j, c] = np.minimum(b[j, c], s_[j] + np.abs(fr[c] - f_[j]) * w[e_[j]] + td[c])
        b[b > lim + td[None, :]] = np.inf
        allD = np.vstack([best_d, b])
        allI = np.vstack([best_i, np.repeat(np.arange(i, i + k, dtype=np.int32)[:, None], C, axis=1)])
        p = np.argpartition(allD, K, axis=0)[:K]
        best_d = np.take_along_axis(allD, p, 0)
        best_i = np.take_along_axis(allI, p, 0)
        if (i // ch) % 10 == 0:
            log(f"  {kind}: 쉼터 {i + k}/{len(se)}")
    o = np.argsort(best_d, axis=0)
    best_d = np.take_along_axis(best_d, o, 0).T
    best_i = np.take_along_axis(best_i, o, 0).T
    best_i[~np.isfinite(best_d)] = -1
    return best_d.astype(np.float32), best_i, td.astype(np.float32)


def main():
    s, out = shelters()
    with open(os.path.join(OUTD, "shelters.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    gu = gpd.read_parquet(os.path.join(g0.OSMD, "seoul_gu.parquet"))
    grid = g0.build_grid(gu)
    log("격자 칸", len(grid))
    sh_xy = s[["x", "y"]].to_numpy()
    cells_xy = grid[["x", "y"]].to_numpy()
    for kind in ("walk", "drive"):
        d, idx, td = knn(kind, sh_xy, cells_xy)
        conn = td <= g0.SNAP_MAX
        np.savez_compressed(os.path.join(OUTD, f"nearest_{kind}.npz"), x=cells_xy[:, 0].astype(np.float32),
                            y=cells_xy[:, 1].astype(np.float32), gu=grid["gu"].to_numpy().astype(str),
                            dist=d, idx=idx, snap=td, connected=conn)
        log(f"{kind}: 연결 칸 {int(conn.sum())}/{len(conn)}, 1순위 거리 중앙값 {np.nanmedian(np.where(np.isfinite(d[conn,0]), d[conn,0], np.nan)):.0f}m, "
            f"5곳 모두 있는 칸 {(np.isfinite(d[conn]).sum(1) == K).mean()*100:.1f}%")
    log("끝")


if __name__ == "__main__":
    main()
