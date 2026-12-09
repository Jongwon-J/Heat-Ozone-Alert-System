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
CLOSE_STRAIGHT_M = 100.0    # 구청 기준 목록에서 이 거리 안은 직선거리로
DRIVE_SNAP_MAX = 300.0      # 차도 연결 거리 허용치(m): 칸에서 차도까지 걸어 나가는 거리
KIND_LABEL = {"heat_shelter": "무더위 쉼터", "mobile_worker": "이동노동자 쉼터"}
PENDING_KINDS = {"convenience": "편의점 동행쉼터", "moto_service": "이륜차 정비센터"}


DAYS = "월화수목금토일"


def _minutes(t: Optional[str]) -> Optional[int]:
    if not t:
        return None
    m = re.search(r"(익일\s*)?(\d{1,2}):(\d{2})", t)
    if not m:
        return None
    v = int(m.group(2)) * 60 + int(m.group(3))
    return v + 1440 if m.group(1) else v


def parse_days(text: Optional[str]) -> set[int]:
    """'월,화,수,목,금' · '월~금' · '평일 월~금 (토 13:00~)' → 요일 번호(월=0). 괄호 안(다른 시간대 요일)은 뺀다."""
    if not text:
        return set()
    t = re.sub(r"\(.*?\)", "", text)
    t = re.sub(r"평일|매일|공휴일|휴일|주말|요일", " ", t)   # '평일'의 '일'을 일요일로 읽지 않게
    out: set[int] = set()
    for a, b in re.findall(r"([월화수목금토일])\s*~\s*([월화수목금토일])", t):
        i, j = DAYS.index(a), DAYS.index(b)
        out |= set(range(i, j + 1)) if i <= j else set(range(i, 7)) | set(range(0, j + 1))
    t = re.sub(r"[월화수목금토일]\s*~\s*[월화수목금토일]", "", t)
    out |= {DAYS.index(c) for c in t if c in DAYS}
    if not out and "평일" in text:
        out = set(range(5))
    if "매일" in text or "연중무휴" in text:
        out = set(range(7))
    return out


def open_now(hours: Optional[dict], now) -> Optional[bool]:
    """운영시간 자료로 지금 열었는지. 자료가 없거나 해석이 안 되면 None(공휴일은 반영 못 함)."""
    if not hours:
        return None
    days = parse_days(hours.get("days"))
    if days and "24시간" in str(hours.get("start")):
        return now.weekday() in days
    a, b = _minutes(hours.get("start")), _minutes(hours.get("end"))
    if not days or a is None or b is None:
        return None
    if b <= a:            # '22:00~06:00' 같은 표기
        b += 1440
    t = now.hour * 60 + now.minute
    wd = now.weekday()
    if wd in days and a <= t < b:
        return True
    if (wd - 1) % 7 in days and b > 1440 and t < b - 1440:   # 전날 밤부터 이어지는 운영
        return True
    return False


@dataclass
class Table:
    ix: dict
    dist: np.ndarray
    idx: np.ndarray
    snap: np.ndarray
    connected: np.ndarray
    gu: np.ndarray
    x: np.ndarray
    y: np.ndarray


def _load_table(p: Path, kind: str) -> Table:
    z = np.load(p, allow_pickle=False)
    x, y = z["x"].astype(np.float64), z["y"].astype(np.float64)
    keys = zip(np.floor(x / 100).astype(int).tolist(), np.floor(y / 100).astype(int).tolist())
    ix = {k: i for i, k in enumerate(keys)}
    snap = z["snap"]
    conn = z["connected"] if kind == "walk" else (snap <= DRIVE_SNAP_MAX)
    return Table(ix, z["dist"], z["idx"], snap, conn, z["gu"], x, y)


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
        self.index_of = {s["id"]: i for i, s in enumerate(self.shelters)}
        dp = data_dir / "cell_dong.npz"           # build_app_geo.py(없으면 동 이름 없이)
        self.dong = np.load(dp)["dong"] if dp.exists() else None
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

    def locate(self, lat: float, lon: float) -> dict:
        """현재 위치 → 서울 안인지·구·동·칸 번호. 좌표는 칸 번호로 바꾼 뒤 버린다(저장·로그 없음).
        서울 100m 격자 칸에 들어가면 서울 안. 격자 밖이어도 300m 안에 연결된 칸이 있으면(경계) 그 칸으로 본다."""
        x, y = TO_5186.transform(lon, lat)
        del lat, lon
        t = self.tables["walk"]
        exact = t.ix.get((math.floor(x / 100), math.floor(y / 100)))
        i, approx = self._cell(t, x, y)
        k = exact if exact is not None else i
        if k is None:
            return {"in_seoul": False, "gu": None, "dong": None, "cell": None}
        return {"in_seoul": True, "gu": str(t.gu[k]), "dong": (str(self.dong[k]) or None) if self.dong is not None else None,
                "cell": None if i is None else f"w{i}", "approximate": bool(approx or exact is None)}

    @staticmethod
    def to_xy(lat: float, lon: float) -> tuple[float, float]:
        """공개 좌표(구청 등)만 쓴다. 사용자 좌표에는 쓰지 않는다."""
        x, y = TO_5186.transform(lon, lat)
        return float(x), float(y)

    def cell_xy(self, cell_index: int) -> Optional[tuple[float, float]]:
        """칸 중심(EPSG:5186). 차 경로 출발점으로 실제 좌표 대신 쓴다."""
        t = self.tables["walk"]
        return (float(t.x[cell_index]), float(t.y[cell_index])) if 0 <= cell_index < len(t.x) else None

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
                kinds: Optional[list[str]] = None, n: int = 5, now=None) -> dict:
        x, y = TO_5186.transform(lon, lat)
        del lat, lon
        table = self.tables["walk" if mode == "walk" else "drive"]
        i, approx = self._cell(table, x, y)
        inside = self.tables["walk"].ix.get((math.floor(x / 100), math.floor(y / 100))) is not None or i is not None
        kinds = [k for k in (kinds or []) if k in KIND_LABEL] or None
        pending = [PENDING_KINDS[k] for k in (kinds or []) if k in PENDING_KINDS]
        res: dict = {"mode": mode, "travel": self.travel[mode], "approximate_cell": approx, "items": [],
                     "fallback_straight": False, "pending_kinds": pending, "out_of_seoul": not inside}
        if not inside:              # 서울 밖: 수십 km 직선거리를 보여 주지 않는다
            return res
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
        # 거리 순서 그대로(닫힌 곳도 자리를 지키고 화면에서 흐리게 + '닫힘'), 열림 여부만 붙인다
        res["items"] = self._order_open(res["items"][:n], now, keep_order=True)
        return res

    @staticmethod
    def _order_open(items: list[dict], now, keep_order: bool = False) -> list[dict]:
        """지금 연 곳을 앞으로(같은 무리 안에서는 거리 순서 유지). 닫힌 곳은 뒤로 보내되 빼지는 않는다.
        keep_order=True면 순서는 그대로 두고 open_now만 붙인다."""
        if now is None:
            return items
        for it in items:
            it["open_now"] = open_now(it.get("hours"), now)
        if keep_order:
            return items
        rank = {True: 0, None: 1, False: 2}
        return sorted(items, key=lambda it: rank[it["open_now"]])

    def by_gu(self, gu: str, now=None) -> list[dict]:
        xs = [self._public(s) for s in self.shelters if s["gu"] == gu]
        xs = sorted(xs, key=lambda s: (s["kind"] != "mobile_worker", s["indoor"] != "실내", s["name"]))
        return self._order_open(xs, now)

    def by_gu_from(self, gu: str, dists: Optional[np.ndarray], mode: str, now=None, origin_xy=None,
                   exact_xy=None) -> list[dict]:
        """구 쉼터를 기준점(내 칸 또는 구청 칸)에서 가까운 순으로. 거리는 보행망 거리.
        차는 같은 거리를 서울 평균 속도로 나눈 대략값(차도 거리표는 칸마다 가까운 5곳뿐이라서).
        보행망으로 닿지 않는 곳은 직선거리(straight=True)."""
        out = []
        for i, s in enumerate(self.shelters):
            if s["gu"] != gu:
                continue
            d = float(dists[i]) if dists is not None else np.inf
            if exact_xy is not None:     # 구청처럼 정확한 기준점: 100m 안은 직선거리(칸 가운데가 다른 길에 붙어 돌아가는 것 방지)
                sd = float(np.hypot(self.sx[i] - exact_xy[0], self.sy[i] - exact_xy[1]))
                if sd < CLOSE_STRAIGHT_M:
                    d = min(d, sd)
            straight = not np.isfinite(d)
            if straight and origin_xy is not None:
                d = float(np.hypot(self.sx[i] - origin_xy[0], self.sy[i] - origin_xy[1]))
            it = self._public(s) | {"distance_m": int(round(d)) if np.isfinite(d) else None, "straight": straight}
            if np.isfinite(d) and not straight:
                it |= self._minutes(mode, d)
            else:
                it |= {"minutes": None, "provisional": False}
            out.append(it)
        out.sort(key=lambda x: (x["straight"], x["distance_m"] if x["distance_m"] is not None else 1e12))
        return self._order_open(out, now, keep_order=True)

    def first_indoor(self, cell_index: int, mode: str, now=None) -> Optional[dict]:
        """알림 문구용: 칸에서 가장 가까운 실내 쉼터 하나(지금 연 곳 우선). 보행표·차도표는 같은 칸 순서."""
        table = self.tables["walk" if mode == "walk" else "drive"]
        cand = []
        for d, j in zip(table.dist[cell_index], table.idx[cell_index]):
            if j >= 0 and np.isfinite(d) and self.shelters[int(j)]["indoor"] == "실내":
                cand.append(self._public(self.shelters[int(j)]) | {"distance_m": int(round(float(d)))} | self._minutes(mode, float(d)))
        cand = self._order_open(cand, now)
        if not cand or cand[0].get("open_now") is False:
            return None
        c = cand[0]
        return {"id": c["id"], "name": c["name"], "indoor": "실내", "distance_m": c["distance_m"], "minutes": c["minutes"],
                "mode": mode, "lat": c["lat"], "lon": c["lon"]}
