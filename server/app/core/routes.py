"""지도 위에 그릴 경로.

- 도보: Gate 3 보행망을 줄인 server/data/walk_graph.npz(build_app_geo.py)로 다익스트라. 칸(100m) 중심 → 쉼터.
  그래프(미리 만든 CSR)는 처음 요청 때 한 번만 읽는다. 계산이 안 되면 None → 앱이 점선 직선으로 대신 그린다.
- 차: 카카오모빌리티 길찾기 REST(KAKAO_REST_API_KEY). 출발점은 실제 좌표가 아니라 칸 중심(100m)만 보낸다.
  키가 없거나 실패하면 None → 앱은 경로 없이 '카카오맵에서 보기'만.
좌표·키는 로그에 남기지 않는다.
"""
from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Optional

import httpx
import numpy as np
from pyproj import Transformer
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

log = logging.getLogger("app.routes")
TO_WGS = Transformer.from_crs(5186, 4326, always_xy=True)
WALK_LIMIT_M = 8000.0
DIST_LIMIT_M = 15000.0      # 구 목록 거리: 구청에서 구 끝까지(서울 구 하나는 대부분 10km 안)
KAKAO_DIRECTIONS = "https://apis-navi.kakaomobility.com/v1/directions"


def _latlon(xy: np.ndarray) -> list[list[float]]:
    lon, lat = TO_WGS.transform(xy[:, 0], xy[:, 1])
    return [[round(float(a), 6), round(float(b), 6)] for a, b in zip(lat, lon)]


class WalkRouter:
    def __init__(self, path: Path, m_per_min: float):
        self.path = path
        self.m_per_min = m_per_min
        self._g = None
        self._lock = threading.Lock()

    @property
    def available(self) -> bool:
        return self.path.exists()

    def _load(self):
        with self._lock:
            if self._g is None:
                z = np.load(self.path)
                g = {k: z[k] for k in z.files}
                n = len(g["xy"])
                g["G"] = csr_matrix((g.pop("data"), g.pop("indices"), g.pop("indptr")), shape=(n, n))
                self._g = g
        return self._g

    def route(self, cell: int, shelter_index: int) -> Optional[dict]:
        if not self.available:
            return None
        g = self._load()
        xy, u, v, w = g["xy"], g["u"], g["v"], g["w"]
        if not (0 <= cell < len(g["cell_edge"]) and 0 <= shelter_index < len(g["sh_edge"])):
            return None
        ce, cf, cs = int(g["cell_edge"][cell]), float(g["cell_frac"][cell]), float(g["cell_snap"][cell])
        se, sf, ss = int(g["sh_edge"][shelter_index]), float(g["sh_frac"][shelter_index]), float(g["sh_snap"][shelter_index])
        # 출발: 칸 투영점에서 간선 양 끝 노드로(비율만큼), 도착: 쉼터 간선 양 끝 노드에서 투영점으로
        starts = [(int(u[ce]), cf * float(w[ce])), (int(v[ce]), (1 - cf) * float(w[ce]))]
        ends = [(int(u[se]), sf * float(w[se])), (int(v[se]), (1 - sf) * float(w[se]))]
        dist, pred = dijkstra(g["G"], directed=True, indices=[a for a, _ in starts], limit=WALK_LIMIT_M, return_predecessors=True)
        best, pick = np.inf, None
        for i, (_, a_off) in enumerate(starts):
            for b, b_off in ends:
                d = a_off + float(dist[i, b]) + b_off
                if d < best:
                    best, pick = d, (i, b)
        direct = abs(cf - sf) * float(w[ce]) if ce == se else np.inf     # 같은 간선 위면 바로
        if not np.isfinite(best) and not np.isfinite(direct):
            return None

        def point_on(e: int, f: float) -> np.ndarray:
            return xy[u[e]] + f * (xy[v[e]] - xy[u[e]])

        cpt, spt = point_on(ce, cf), point_on(se, sf)
        if direct <= best:
            chain, net = [cpt, spt], direct
        else:
            i, k = pick
            nodes = []
            while k >= 0:
                nodes.append(k)
                k = int(pred[i, k])
            nodes.reverse()
            chain, net = [cpt] + [xy[j] for j in nodes] + [spt], best
        pts = np.vstack([g["cell_xy"][cell], *chain, g["sh_xy"][shelter_index]])
        total = net + cs + ss
        return {"mode": "walk", "coords": _latlon(pts), "distance_m": int(round(total)),
                "minutes": max(1, round(total / self.m_per_min)), "provisional": False, "source": "보행망(Gate 3) 최단경로"}


    def distances(self, cell: int) -> Optional[np.ndarray]:
        """칸 → 모든 쉼터 보행망 거리(m). 닿지 않으면 inf. 구 목록 '거리 순'에 쓴다(같은 칸은 기억해 둔다)."""
        if not self.available:
            return None
        cache = self.__dict__.setdefault("_dcache", {})
        if cell in cache:
            return cache[cell]
        g = self._load()
        if not 0 <= cell < len(g["cell_edge"]):
            return None
        u, v, w = g["u"], g["v"], g["w"]
        ce, cf, cs = int(g["cell_edge"][cell]), float(g["cell_frac"][cell]), float(g["cell_snap"][cell])
        starts = [(int(u[ce]), cf * float(w[ce])), (int(v[ce]), (1 - cf) * float(w[ce]))]
        dist = dijkstra(g["G"], directed=True, indices=[a for a, _ in starts], limit=DIST_LIMIT_M)
        se, sf = g["sh_edge"].astype(int), g["sh_frac"].astype(float)
        sw = w[se].astype(float)
        best = np.full(len(se), np.inf)
        for i, (_, off) in enumerate(starts):
            best = np.minimum(best, off + dist[i, u[se]] + sf * sw)
            best = np.minimum(best, off + dist[i, v[se]] + (1 - sf) * sw)
        same = se == ce                                   # 같은 간선 위
        best[same] = np.minimum(best[same], np.abs(cf - sf[same]) * sw[same])
        out = best + cs + g["sh_snap"].astype(float)
        if len(cache) > 64:
            cache.clear()
        cache[cell] = out
        return out


class CarRouter:
    def __init__(self, key: str, m_per_min: Optional[float]):
        self.key = key
        self.m_per_min = m_per_min

    @property
    def available(self) -> bool:
        return bool(self.key)

    def route(self, origin_xy: tuple[float, float], dest: dict) -> Optional[dict]:
        if not self.key:
            return None
        lon, lat = TO_WGS.transform(origin_xy[0], origin_xy[1])
        try:
            r = httpx.get(KAKAO_DIRECTIONS, timeout=8.0, headers={"Authorization": f"KakaoAK {self.key}"},
                          params={"origin": f"{lon:.5f},{lat:.5f}", "destination": f"{dest['lon']:.6f},{dest['lat']:.6f}", "priority": "RECOMMEND"})
            r.raise_for_status()
            js = r.json()
            rt = js["routes"][0]
            if rt.get("result_code") != 0:
                log.warning("차 경로 없음: 결과 코드 %s", rt.get("result_code"))
                return None
            coords: list[list[float]] = []
            for sec in rt.get("sections", []):
                for road in sec.get("roads", []):
                    vx = road.get("vertexes", [])
                    coords += [[round(vx[i + 1], 6), round(vx[i], 6)] for i in range(0, len(vx) - 1, 2)]
            dist = int(rt["summary"]["distance"])
        except Exception as e:  # 키·네트워크·형식 오류 — 주소·키·좌표는 남기지 않는다
            log.warning("차 경로 호출 실패 (%s)", type(e).__name__)
            return None
        mins = max(1, round(dist / self.m_per_min)) if self.m_per_min else None
        return {"mode": "car", "coords": coords, "distance_m": dist, "minutes": mins, "provisional": True,
                "source": "카카오모빌리티 길찾기(경로), 시간은 서울 평균 속도 기준 대략값"}
