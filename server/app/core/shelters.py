"""가까운 쉼터 (설계안 2절). 미리 계산한 100m 칸 표(nearest_walk/drive.npz)에서 찾는다.

좌표는 이 모듈 안에서 칸 번호로 바꾼 뒤 바로 버린다. 저장·로그하지 않는다.
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import numpy as np
from pyproj import Transformer

TO_5186 = Transformer.from_crs(4326, 5186, always_xy=True)
NEIGHBOR_MAX = 3            # 이웃 칸 탐색 반경(칸) = 300m  (결정대기 18번)
DRIVE_SNAP_MAX = 300.0      # 차도 연결 거리 허용치(m): 칸에서 차도까지 걸어 나가는 거리
KIND_LABEL = {"heat_shelter": "무더위쉼터", "mobile_worker": "이동노동자 쉼터"}
PENDING_KINDS = {"convenience": "편의점 동행쉼터", "moto_service": "이륜차 정비센터"}


@dataclass
class Table:
    ix: dict
    dist: np.ndarray
    idx: np.ndarray
    snap: np.ndarray
    connected: np.ndarray
    gu: np.ndarray


def _load_table(p: Path, kind: str) -> Table:
    z = np.load(p, allow_pickle=False)
    x, y = z["x"].astype(np.float64), z["y"].astype(np.float64)
    keys = zip(np.floor(x / 100).astype(int).tolist(), np.floor(y / 100).astype(int).tolist())
    ix = {k: i for i, k in enumerate(keys)}
    snap = z["snap"]
    conn = z["connected"] if kind == "walk" else (snap <= DRIVE_SNAP_MAX)
    return Table(ix, z["dist"], z["idx"], snap, conn, z["gu"])


class ShelterIndex:
    def __init__(self, data_dir: Path, travel: dict):
        with open(data_dir / "shelters.json", encoding="utf-8") as f:
            self.shelters: list[dict] = json.load(f)
        self.tables = {"walk": _load_table(data_dir / "nearest_walk.npz", "walk"),
                       "drive": _load_table(data_dir / "nearest_drive.npz", "drive")}
        self.travel = travel
        lon = np.array([s["lon"] for s in self.shelters])
        lat = np.array([s["lat"] for s in self.shelters])
        self.sx, self.sy = TO_5186.transform(lon, lat)
        for s in self.shelters:
            m = re.search(r"서울(?:특별시)?\s*(\S+구)", s.get("address") or "")
            s["gu"] = m.group(1) if m else None
        t = self.tables["walk"]
        for i, s in enumerate(self.shelters):     # 주소에 구가 없으면 좌표가 속한 칸의 구
            if not s["gu"]:
                k = (math.floor(self.sx[i] / 100), math.floor(self.sy[i] / 100))
                s["gu"] = str(t.gu[t.ix[k]]) if k in t.ix else None

    # ---------- 위치 → 칸 ----------
    def _cell(self, table: Table, x: float, y: float) -> tuple[Optional[int], bool]:
        cx, cy = math.floor(x / 100), math.floor(y / 100)
        i = table.ix.get((cx, cy))
        if i is not None and table.connected[i]:
            return i, False
        best, bd = None, 1e18
        for dx in range(-NEIGHBOR_MAX, NEIGHBOR_MAX + 1):
            for dy in range(-NEIGHBOR_MAX, NEIGHBOR_MAX + 1):
                j = table.ix.get((cx + dx, cy + dy))
                if j is not None and table.connected[j]:
                    d = dx * dx + dy * dy
                    if d < bd:
                        best, bd = j, d
        return best, best is not None

    def cell_id(self, lat: float, lon: float) -> Optional[str]:
        """위치 공유용 칸 번호(좌표 대신). '보행표 행 번호' 문자열."""
        x, y = TO_5186.transform(lon, lat)
        i, _ = self._cell(self.tables["walk"], x, y)
        return None if i is None else f"w{i}"

    # ---------- 결과 만들기 ----------
    def _minutes(self, mode: str, meters: float) -> dict:
        t = self.travel[mode]
        if t.get("m_per_min"):
            return {"minutes": max(1, round(meters / t["m_per_min"])), "provisional": bool(t["provisional"])}
        return {"minutes": None, "provisional": bool(t["provisional"])}

    def _public(self, s: dict) -> dict:
        return {k: s[k] for k in ("id", "name", "kind", "category", "indoor", "hours", "address", "lat", "lon", "gu")} | {
            "kind_label": KIND_LABEL[s["kind"]]}

    @staticmethod
    def _match(s: dict, indoor_only: bool, kinds: Optional[list[str]]) -> bool:
        if indoor_only and s["indoor"] != "실내":
            return False
        return not kinds or s["kind"] in kinds

    def nearest(self, lat: float, lon: float, mode: str, indoor_only: bool = False,
                kinds: Optional[list[str]] = None, n: int = 5) -> dict:
        x, y = TO_5186.transform(lon, lat)
        del lat, lon
        table = self.tables["walk" if mode == "walk" else "drive"]
        i, approx = self._cell(table, x, y)
        kinds = [k for k in (kinds or []) if k in KIND_LABEL] or None
        pending = [PENDING_KINDS[k] for k in (kinds or []) if k in PENDING_KINDS]
        res: dict = {"mode": mode, "travel": self.travel[mode], "approximate_cell": approx, "items": [],
                     "fallback_straight": False, "pending_kinds": pending}
        if i is not None:
            for d, j in zip(table.dist[i], table.idx[i]):
                if j < 0 or not np.isfinite(d):
                    continue
                s = self.shelters[int(j)]
                if self._match(s, indoor_only, kinds):
                    res["items"].append(self._public(s) | {"distance_m": int(round(float(d)))} | self._minutes(mode, float(d)))
        if not res["items"]:
            # 경로 표에 조건 맞는 곳이 없으면 직선거리 가까운 곳(경로 거리 아님을 표시)
            ok = np.array([self._match(s, indoor_only, kinds) for s in self.shelters])
            dd = np.hypot(self.sx - x, self.sy - y)
            dd[~ok] = np.inf
            for j in np.argsort(dd)[:3]:
                if np.isfinite(dd[j]):
                    res["items"].append(self._public(self.shelters[int(j)]) | {"distance_m": int(round(float(dd[j]))),
                                                                              "minutes": None, "provisional": False})
            res["fallback_straight"] = bool(res["items"])
        res["items"] = res["items"][:n]
        return res

    def by_gu(self, gu: str) -> list[dict]:
        xs = [self._public(s) for s in self.shelters if s["gu"] == gu]
        return sorted(xs, key=lambda s: (s["kind"] != "mobile_worker", s["indoor"] != "실내", s["name"]))
