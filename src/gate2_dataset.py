"""
Gate 2 학습표 생성: 도시대기 25곳 × 예보일 D(5~9월) × 라벨 11~18.
근거: docs/Gate2_예측모델_판정기준.md v1.1 — 1.1절(문제), 1.3절(19시 발표 가용 범위), 2.1절(입력 목록)

입력(원본, 수정하지 않음)
  data/Ozone/{연도}/*.xlsx                에어코리아 확정자료 (4~9월만 읽음: D-3 계산에 4월 말 필요)
  data/ASOS/ASOS_TIM_{연도}.csv           ASOS 108 시간자료
  data/AWS/위치포함/AWS_TIM_{연도}_위치포함.csv   AWS 시간자료 + 구 (src/build_aws_location.py 산출)
출력
  output/gate2/gate2_table_2018_2024.parquet   학습(2018–2023)+검증(2024)
  output/gate2/gate2_table_2025_SEALED.parquet  2025 — 저장만 한다. 개수·비율·분포 등 어떤 통계도 출력하지 않는다.
  2026은 읽지 않는다.

시각 표기: 에어코리아 '측정일시' YYYYMMDDHH의 HH(01~24)를 그대로 라벨로 쓴다(라벨 HH = (HH-1)~HH시 평균).
  ASOS/AWS의 'HH:00' 관측은 같은 날 라벨 HH, '00:00'은 전날 라벨 24로 맞춘다(merge_and_scatter와 같은 정렬).

실행: python src/gate2_dataset.py
"""
import contextlib
import io
import glob
import os
import sys

import holidays
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import merge_and_scatter as ms          # read_csv_robust, AIR_COLS, _month_of 재사용 (수정 없음)
import gate2_common as C

MONTHS_READ = range(4, 10)               # 4~9월 (D=5/1의 D-3=4/28)
ASOS108_LATLON = (37.5714, 126.9658)    # 기상청 ASOS 108(서울, 종로구 송월동) 지점 좌표, 기상자료개방포털 지점정보
KST_OFFSET_H = 9
# v1.1 결정(2.1절): 구 안 AWS가 2곳이면 같은 시각 두 지점 평균, 종로구는 ASOS 108로 대체
JONGNO = "종로구"


# ---------------------------------------------------------------- 에어코리아
def _read_air_month(path):
    with contextlib.redirect_stdout(io.StringIO()):   # 행 수 출력 억제(2025 통계 미열람)
        df = ms._read_ozone_month(path)
    return df[df["station_type"] == "도시대기"]


def load_air(year):
    paths = [p for p in sorted(glob.glob(os.path.join(ms.ROOT, "data", "Ozone", str(year), "*.xlsx")))
             if ms._month_of(p)[1] in MONTHS_READ]
    from multiprocessing import Pool
    with Pool(4) as pool:
        frames = pool.map(_read_air_month, paths)
    a = pd.concat(frames, ignore_index=True)
    s = a["datetime"].astype(str)
    a["date"] = pd.to_datetime(s.str[:8], format="%Y%m%d")
    a["lab"] = s.str[8:10].astype(int)
    for v in ("O3", "NO2"):
        a[v] = pd.to_numeric(a[v], errors="coerce")
        a.loc[a[v] < 0, v] = np.nan                    # 음수(점검·보정 코드) → 결측 (Gate 1과 같은 규칙)
    a["station"] = a["station_code"].astype(int)
    return a[["station", "station_name", "date", "lab", "O3", "NO2"]]


def _wide(df, keys, value, labels=range(1, 25)):
    w = df.pivot_table(index=keys, columns="lab", values=value, aggfunc="mean")
    return w.reindex(columns=list(labels))


def _full_dates(year):
    return pd.date_range(f"{year}-04-01", f"{year}-09-30", freq="D")


def air_features(air, year):
    """지점×날짜 단위 대기질 입력. 모든 지연은 '달력 날짜' 기준 shift(행 순서 아님).
    shift(k) = k일 전 값 (양수 = 과거). 미래를 쓰는 음수 shift는 없다."""
    dates = _full_dates(year)
    o3 = _wide(air, ["station", "date"], "O3")
    no2 = _wide(air, ["station", "date"], "NO2")
    out = []
    for st in sorted(air["station"].unique()):
        O = o3.loc[st].reindex(dates) if st in o3.index.get_level_values(0) else pd.DataFrame(index=dates, columns=range(1, 25))
        N = no2.loc[st].reindex(dates)
        f = pd.DataFrame(index=dates)
        f.index.name = "date"
        O1 = O.shift(1)                                    # D-1 행
        for h in C.LABELS:
            f[f"o3_d1_l{h}"] = O1[h]
        dmax18 = O[list(range(1, 19))].max(axis=1, skipna=True)      # 라벨 1~18 최고 (D-1용: 19시 가용)
        dmax24 = O[list(range(1, 25))].max(axis=1, skipna=True)      # 라벨 1~24 최고 (D-2·D-3용)
        f["o3_d1_max"] = dmax18.shift(1)
        f["no2_d1_mean"] = N[C.LABELS].mean(axis=1, skipna=True).shift(1)
        f["o3_d3d1_max_mean"] = pd.concat([dmax18.shift(1), dmax24.shift(2), dmax24.shift(3)], axis=1).mean(axis=1, skipna=True)
        for h in C.LABELS:                                  # 정답(D일)
            f[f"y_l{h}"] = O[h]
        f["station"] = st
        out.append(f.reset_index())
    return pd.concat(out, ignore_index=True)


# ---------------------------------------------------------------- 기상
def _to_date_lab(dt):
    dt = pd.to_datetime(dt)
    h = dt.dt.hour
    date = dt.dt.normalize() - pd.to_timedelta((h == 0).astype(int), unit="D")
    lab = h.where(h != 0, 24)
    return date, lab


def load_asos(year):
    with contextlib.redirect_stdout(io.StringIO()):
        d, _ = ms.read_csv_robust(os.path.join(ms.ROOT, "data", "ASOS", f"ASOS_TIM_{year}.csv"))
    d = d.rename(columns={"일시": "dt", "기온(°C)": "ta", "풍속(m/s)": "ws", "습도(%)": "rh",
                          "강수량(mm)": "rn", "일사(MJ/m2)": "sr", "전운량(10분위)": "cloud"})
    for v, q in [("ta", "기온 QC플래그"), ("rh", "습도 QC플래그"), ("ws", "풍속 QC플래그"), ("sr", "일사 QC플래그")]:
        d.loc[d[q] == 1, v] = np.nan                      # QC 1 = 오류 → 결측 (merge_and_scatter와 같은 규칙)
    d["rn"] = d["rn"].fillna(0)                           # ASOS 강수량 공란 = 무강수 (merge_and_scatter와 같은 규칙)
    d["date"], d["lab"] = _to_date_lab(d["dt"])
    d = d.drop_duplicates(["date", "lab"])
    return d[["date", "lab", "ta", "ws", "rh", "rn", "sr", "cloud"]]


def load_aws_gu(year, asos):
    """구별 시간 기온·풍속·강수. 구 안 2곳 = 같은 시각 평균(결측 제외), 종로구 = ASOS 108."""
    d = pd.read_csv(os.path.join(ms.ROOT, "data", "AWS", "위치포함", f"AWS_TIM_{year}_위치포함.csv"), low_memory=False)
    d = d.rename(columns={"일시": "dt", "기온(°C)": "ta", "풍속(m/s)": "ws", "강수량(mm)": "rn"})
    d["date"], d["lab"] = _to_date_lab(d["dt"])
    d = d[d["구"] != JONGNO]                              # 종로구는 2018년 일부만 AWS(북악산) → 전 기간 ASOS 108로 통일
    g = d.groupby(["구", "date", "lab"])[["ta", "ws", "rn"]].mean().reset_index()
    j = asos[["date", "lab", "ta", "ws", "rn"]].assign(구=JONGNO)
    return pd.concat([g, j], ignore_index=True)


def haurwitz_mj(date, lab, lat=ASOS108_LATLON[0], lon=ASOS108_LATLON[1]):
    """맑은 하늘 이론 일사량 (Haurwitz 1945): GHI = 1098·cos z·exp(−0.057/cos z) [W/m²].
    태양 위치는 NOAA 일반 근사식(Spencer 급수). 라벨 HH는 (HH−0.5)시 KST의 값으로 대표, MJ/m²/h로 환산."""
    date = pd.to_datetime(date)
    doy = date.dt.day_of_year.to_numpy(float)
    t = np.asarray(lab, float) - 0.5                      # 지방표준시(KST) 시각
    g = 2 * np.pi / 365 * (doy - 1 + (t - 12) / 24)
    eqt = 229.18 * (0.000075 + 0.001868 * np.cos(g) - 0.032077 * np.sin(g)
                    - 0.014615 * np.cos(2 * g) - 0.040849 * np.sin(2 * g))
    decl = (0.006918 - 0.399912 * np.cos(g) + 0.070257 * np.sin(g) - 0.006758 * np.cos(2 * g)
            + 0.000907 * np.sin(2 * g) - 0.002697 * np.cos(3 * g) + 0.00148 * np.sin(3 * g))
    tst = t * 60 + eqt + 4 * lon - 60 * KST_OFFSET_H
    ha = np.radians(tst / 4 - 180)
    la = np.radians(lat)
    cz = np.sin(la) * np.sin(decl) + np.cos(la) * np.cos(decl) * np.cos(ha)
    with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
        ghi = np.where(cz > 0, 1098 * cz * np.exp(-0.057 / cz), 0.0)
    return ghi * 3600 / 1e6


def sky3(cloud):
    c = pd.to_numeric(cloud, errors="coerce")
    return pd.Series(np.select([c <= 5, c <= 8, c <= 10], [0, 1, 2], default=np.nan), index=c.index).where(c.notna())


# ---------------------------------------------------------------- 조립
def build_year(year, air=None, asos=None, awsg=None):
    air = load_air(year) if air is None else air
    asos = load_asos(year) if asos is None else asos
    awsg = load_aws_gu(year, asos) if awsg is None else awsg
    names = air.drop_duplicates("station").set_index("station")["station_name"]

    af = air_features(air, year)
    af = af[af["date"].dt.month.isin(C.SEASON)]
    # 넓은 표 → 라벨별 긴 표
    rows = []
    for h in C.LABELS:
        r = af[["station", "date"] + C.AIR_FEATURES].copy()
        r["label"] = h
        r["y"] = af[f"y_l{h}"].to_numpy()
        r[C.BASELINE_COL] = af[f"o3_d1_l{h}"].to_numpy()  # 기준선 = D-1 같은 라벨
        rows.append(r)
    t = pd.concat(rows, ignore_index=True)
    t["station_name"] = t["station"].map(names)
    t["gu"] = t["station_name"]                            # 도시대기 측정소명 = 구 이름 (25곳 모두)

    # 구별 AWS: 대상 라벨 값 + D일 라벨 1~24 최고기온
    ag = awsg.rename(columns={"구": "gu"})
    t = t.merge(ag.rename(columns={"lab": "label"})[["gu", "date", "label", "ta", "ws", "rn"]],
                on=["gu", "date", "label"], how="left")
    dmax = ag.groupby(["gu", "date"])["ta"].max().rename("ta_dmax").reset_index()   # 라벨 1~24 (00시 = 라벨 24)
    t = t.merge(dmax, on=["gu", "date"], how="left")
    t["rain"] = (t["rn"] > 0).astype(float).where(t["rn"].notna())

    # ASOS 108: 습도·하늘상태(대상 라벨), D-1 일사 합(라벨 1~18)
    a = asos.rename(columns={"lab": "label"})
    a = a.assign(sky3=sky3(a["cloud"]))
    t = t.merge(a[["date", "label", "rh", "sky3"]], on=["date", "label"], how="left")
    sr = asos[asos["lab"] <= 18].groupby("date")["sr"].sum(min_count=1)
    sr = sr.reindex(_full_dates(year))
    t["sr_d1_sum"] = t["date"].map(sr.shift(1))            # 1일 전(D-1) 값

    t["clearsky"] = haurwitz_mj(t["date"], t["label"])
    kr = holidays.KR(years=year)
    t["month"] = t["date"].dt.month
    doy = t["date"].dt.day_of_year
    t["doy_sin"] = np.sin(2 * np.pi * doy / 365.25)
    t["doy_cos"] = np.cos(2 * np.pi * doy / 365.25)
    t["dow"] = t["date"].dt.day_of_week
    t["holiday"] = t["date"].dt.date.map(lambda d: d in kr).astype(int)
    t["year"] = year
    t = t.drop(columns=["rn"])
    cols = (["station", "station_name", "gu", "date", "year", "label", "y", C.BASELINE_COL]
            + [c for c in C.FEATURES_A if c not in ("station", "label")])
    return t[cols].sort_values(["date", "station", "label"]).reset_index(drop=True)


def station_categories(t):
    return sorted(t["station"].unique().tolist())


def main():
    dev = pd.concat([build_year(y) for y in C.TRAIN_YEARS + [C.VAL_YEAR]], ignore_index=True)
    cats = station_categories(dev)
    assert len(cats) == 25, len(cats)
    dev.to_parquet(C.TABLE_DEV)

    # 2025: 같은 함수로 만들고 저장만 한다. 어떤 통계도 출력하지 않는다.
    test = build_year(C.TEST_YEAR)
    test.to_parquet(C.TABLE_TEST)
    del test
    print(f"저장: {os.path.relpath(C.TABLE_DEV, C.ROOT)}  /  {os.path.relpath(C.TABLE_TEST, C.ROOT)} (2025, 통계 미출력)")

    # ---- 2018–2024 요약 (2025 제외) ----
    ok = dev["y"].notna()
    s = dev[ok].groupby("year").agg(rows=("y", "size"), events=("y", lambda v: int(C.is_event(v).sum())))
    s["rate_%"] = (100 * s["events"] / s["rows"]).round(2)
    s["grid_rows"] = dev.groupby("year").size()
    print(s.to_string())
    print("입력 결측 비율(2018–2024, %):")
    print((dev[C.FEATURES_A].isna().mean() * 100).round(2).to_string())
    hol = sorted({(d.date(), n) for y in C.TRAIN_YEARS + [C.VAL_YEAR]
                  for d, n in [(pd.Timestamp(k), v) for k, v in holidays.KR(years=y).items()] if d.month in C.SEASON})
    pd.DataFrame(hol, columns=["date", "name"]).to_csv(os.path.join(C.OUT, "gate2_holidays_2018_2024.csv"),
                                                        index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
