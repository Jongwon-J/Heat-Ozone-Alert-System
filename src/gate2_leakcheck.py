"""
Gate 2 누수 점검표(문서 v1.1 5장) 코드 검사. 2025 자료는 읽지 않는다(L8은 파일 이름·코드 참조만 검사).

L1 D일 에어코리아 값이 입력에 없다            → 입력 목록 검사 + L2 교란 시험
L2 모든 대기질 입력의 최신 시각 ≤ D-1 라벨 18  → 교란 시험: D-1 라벨 19 이후의 O3·NO2 원자료를 난수로 바꿔도
                                               D일 대기질 입력이 그대로인지(대조: D-1 라벨 18을 바꾸면 달라지는지)
L3 지연 변수 shift 방향                       → 원자료 직접 조회로 무작위 행 재계산·대조(행 순서가 아닌 날짜로 찾음)
L4 결측 대체·스케일링 기준값                  → 모델 코드에 대체·스케일러 없음(정적 검사), 학습 행렬에 결측 그대로 전달
L5 연도 단위 분할·섞지 않음                   → 학습/검증 연도 집합, 날짜 겹침 없음, 무작위 분할 함수 미사용
L6 모델 B 일사 = 연도 교차 예측               → 각 예측 연도가 그 학습 연도에 없음
L7 하이퍼파라미터·θ를 2024에서만              → 선택 기록·평가 행 연도 검사, 학습 코드가 2025 파일을 읽지 않음
L8 2025 통계 열람 기록 없음                   → 2025 파일을 읽는 코드는 시험 코드(잠금)뿐, 산출물에 2025 날짜 없음
L9 해시·날짜 동결 기록                        → docs/Gate2_동결기록.txt 존재·해시 형식 검사(동결 자체는 사용자 단계)
실행: python src/gate2_leakcheck.py   → output/gate2/gate2_leakcheck.csv
"""
import glob
import json
import os
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate2_common as C
import gate2_dataset as D

RES = []


def rec(item, ok, detail):
    RES.append({"item": item, "pass": bool(ok), "detail": detail})
    print(f"[{'통과' if ok else '실패'}] {item}: {detail}", flush=True)


def _eq(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return bool(np.all((a == b) | (np.isnan(a) & np.isnan(b))))


def L1():
    bad = [f for f in C.FEATURES_B if f in ("y",) or re.search(r"(o3|no2|pm)", f) and not re.search(r"_d1|_d3d1", f)]
    rec("L1 D일 에어코리아 값 없음(목록)", not bad and all(f.startswith(("o3_d1", "no2_d1", "o3_d3d1")) for f in C.AIR_FEATURES),
        f"대기질 입력 {C.AIR_FEATURES}; 금지 후보 {bad}")


def L2(n_dates_per_year=5, seed=7):
    rng = np.random.default_rng(seed)
    n_ok = n_ctrl = n = 0
    fails = []
    for year in C.TRAIN_YEARS + [C.VAL_YEAR]:
        air = D.load_air(year)
        base = D.air_features(air, year).set_index(["station", "date"])
        dates = pd.date_range(f"{year}-05-01", f"{year}-09-30")
        for d in rng.choice(dates, n_dates_per_year, replace=False):
            d = pd.Timestamp(d)
            d1 = d - pd.Timedelta(days=1)
            after = (air["date"] > d1) | ((air["date"] == d1) & (air["lab"] > 18))
            bad = air.copy()
            bad.loc[after, ["O3", "NO2"]] = rng.uniform(0.2, 0.5, size=(int(after.sum()), 2))
            f = D.air_features(bad, year).set_index(["station", "date"])
            same = _eq(f.xs(d, level="date")[C.AIR_FEATURES], base.xs(d, level="date")[C.AIR_FEATURES])
            changed_y = not _eq(f.xs(d, level="date")["y_l14"], base.xs(d, level="date")["y_l14"])
            # 대조군: D-1 라벨 18 값을 바꾸면 o3_d1_l18이 바뀌어야 시험이 민감한 것
            ctrl = air.copy()
            m18 = (ctrl["date"] == d1) & (ctrl["lab"] == 18)
            ctrl.loc[m18, "O3"] = 0.4
            fc = D.air_features(ctrl, year).set_index(["station", "date"])
            ctrl_changed = not _eq(fc.xs(d, level="date")["o3_d1_l18"], base.xs(d, level="date")["o3_d1_l18"])
            n += 1
            n_ok += same and changed_y
            n_ctrl += ctrl_changed
            if not (same and changed_y and ctrl_changed):
                fails.append(str(d.date()))
    rec("L2 대기질 입력 최신 시각 ≤ D-1 라벨 18 (교란 시험)", n_ok == n and n_ctrl == n,
        f"{n}개 날짜(7년×{n_dates_per_year}): D-1 라벨 19 이후 O3·NO2를 난수로 바꿔도 입력 불변 {n_ok}/{n}, "
        f"D-1 라벨 18 변경 시 o3_d1_l18 변함(대조) {n_ctrl}/{n}; 실패 {fails}")


def L3(n_rows=2000, seed=11):
    tab = pd.read_parquet(C.TABLE_DEV)
    rng = np.random.default_rng(seed)
    smp = tab.iloc[rng.choice(len(tab), n_rows, replace=False)]
    mism = {}
    for year, g in smp.groupby("year"):
        air = D.load_air(int(year))
        o3 = {(r.station, r.date, r.lab): r.O3 for r in air.itertuples()}
        no2 = {(r.station, r.date, r.lab): r.NO2 for r in air.itertuples()}
        asos = D.load_asos(int(year))
        sr = {(r.date, r.lab): r.sr for r in asos.itertuples()}
        for r in g.itertuples():
            st, d = r.station, r.date
            day = lambda k: d - pd.Timedelta(days=k)
            get = lambda dct, k, h: dct.get((st, day(k), h), np.nan)
            exp = {f"o3_d1_l{h}": get(o3, 1, h) for h in C.LABELS}
            exp[C.BASELINE_COL] = get(o3, 1, r.label)
            exp["y"] = get(o3, 0, r.label)
            v1 = [get(o3, 1, h) for h in range(1, 19)]
            exp["o3_d1_max"] = np.nanmax(v1) if np.isfinite(v1).any() else np.nan
            v2 = [get(o3, 2, h) for h in range(1, 25)]
            v3 = [get(o3, 3, h) for h in range(1, 25)]
            mx = [np.nanmax(v) if np.isfinite(v).any() else np.nan for v in (v1, v2, v3)]
            exp["o3_d3d1_max_mean"] = np.nanmean(mx) if np.isfinite(mx).any() else np.nan
            n2 = [get(no2, 1, h) for h in C.LABELS]
            exp["no2_d1_mean"] = np.nanmean(n2) if np.isfinite(n2).any() else np.nan
            s = [sr.get((day(1), h), np.nan) for h in range(1, 19)]
            exp["sr_d1_sum"] = np.nansum(s) if np.isfinite(s).any() else np.nan
            for k, v in exp.items():
                got = getattr(r, k)
                if not (np.isclose(got, v, rtol=0, atol=1e-12) or (np.isnan(got) and np.isnan(v))):
                    mism.setdefault(k, 0)
                    mism[k] += 1
    rec("L3 지연 변수 shift 방향(원자료 직접 조회 대조)", not mism,
        f"무작위 {n_rows}행 × 대기질 11개·기준선·정답·D-1 일사합 대조, 불일치 {mism or 0}")
    # 선언된 출처 시각 표
    decl = pd.DataFrame(
        [(f"o3_d1_l{h}", "D-1", h) for h in C.LABELS]
        + [("o3_d1_max", "D-1", 18), ("no2_d1_mean", "D-1", 18), ("o3_d3d1_max_mean", "D-3~D-1", 18), (C.BASELINE_COL, "D-1", 18)],
        columns=["feature", "days", "latest_label_on_D-1"])
    decl.to_csv(os.path.join(C.OUT, "gate2_air_feature_sources.csv"), index=False, encoding="utf-8-sig")


def L4():
    src = "".join(open(os.path.join(C.ROOT, "src", f), encoding="utf-8").read()
                  for f in ("gate2_models.py", "gate2_train.py", "gate2_solar.py", "gate2_test2025.py"))
    hits = re.findall(r"(fillna|SimpleImputer|IterativeImputer|KNNImputer|StandardScaler|MinMaxScaler|RobustScaler|interpolate)", src)
    tab = pd.read_parquet(C.TABLE_DEV)
    tr = tab[tab["year"].isin(C.TRAIN_YEARS)]
    import gate2_models as M
    X = M.prepare_X(tr, C.FEATURES_A, "xgboost", sorted(tab["station"].unique()))
    nan_kept = int(X.isna().sum().sum()) == int(tr[C.FEATURES_A].isna().sum().sum()) > 0
    rec("L4 결측 대체·스케일링 기준값 없음", not hits and nan_kept,
        f"모델 코드의 대체·스케일러 호출 {hits or '없음'}; 학습 행렬 결측 {int(X.isna().sum().sum()):,}개 그대로 전달(트리 모델 자체 처리). "
        "자료 단계 규칙(ASOS 강수 공란=0mm, 음수 농도=결측, QC1=결측)은 연도와 무관한 고정 규칙")


def L5():
    tab = pd.read_parquet(C.TABLE_DEV)
    import gate2_train as T
    tr, va, _ = T.split(tab)
    ty, vy = set(tr["year"]), set(va["year"])
    overlap = set(tr["date"]) & set(va["date"])
    src = "".join(open(os.path.join(C.ROOT, "src", f), encoding="utf-8").read() for f in ("gate2_train.py", "gate2_models.py", "gate2_solar.py"))
    shuffle = re.findall(r"(train_test_split|KFold\(|shuffle=True|\.sample\()", src)
    rec("L5 연도 단위 분할·섞지 않음", ty == set(C.TRAIN_YEARS) and vy == {C.VAL_YEAR} and not overlap and not shuffle,
        f"학습 연도 {sorted(ty)}, 검증 연도 {sorted(vy)}, 날짜 겹침 {len(overlap)}, 무작위 분할 호출 {shuffle or '없음'}")


def L6():
    with open(os.path.join(C.OUT, "gate2_solar_info.json"), encoding="utf-8") as f:
        info = json.load(f)
    ok = all(fd["pred_year"] not in fd["train_years"] for fd in info["folds"])
    f24 = [fd for fd in info["folds"] if fd["pred_year"] == C.VAL_YEAR]
    ok &= len(f24) == 1 and set(f24[0]["train_years"]) == set(C.TRAIN_YEARS)
    cv = [fd for fd in info["folds"] if fd["pred_year"] in C.TRAIN_YEARS]
    ok &= len(cv) == 6 and all(set(fd["train_years"]) == set(C.TRAIN_YEARS) - {fd["pred_year"]} for fd in cv)
    sol = pd.read_parquet(C.SOLAR_DEV)
    rec("L6 모델 B 일사 = 연도 교차 예측", ok and sol["year"].max() == C.VAL_YEAR,
        "; ".join(f"{fd['pred_year']}←{fd['train_years']}" for fd in info["folds"]))


def L7():
    with open(os.path.join(C.OUT, "gate2_selection.json"), encoding="utf-8") as f:
        sel = json.load(f)
    p = pd.read_parquet(os.path.join(C.OUT, "gate2_val2024_predictions.parquet"))
    yrs = set(p["date"].dt.year)
    grids = glob.glob(os.path.join(C.OUT, "gate2_grid_*.csv"))
    cols_ok = all("rmse_2024" in pd.read_csv(g).columns for g in grids)
    src = open(os.path.join(C.ROOT, "src", "gate2_train.py"), encoding="utf-8").read()
    reads_test = "TABLE_TEST" in src or "2025" in re.sub(r"#.*", "", src.split('"""', 2)[-1])
    rec("L7 하이퍼파라미터·θ를 2024에서만", yrs == {C.VAL_YEAR} and cols_ok and not reads_test
        and len(p) == sel["eval_rows_2024"]["eval_rows"],
        f"선택·θ 평가 행 연도 {sorted(yrs)} ({len(p):,}행), 격자 파일 {len(grids)}개 모두 2024 RMSE, 학습 코드의 2025 참조 {reads_test}")


def L8():
    """gate2 코드 중 2025를 가리키는 코드(주석·문서 문자열 제외)와, output/gate2 아래 모든 파일(하위 폴더·로그 포함)의 2025 날짜."""
    pat = re.compile(r"(TABLE_TEST|TEST_YEAR|2025_SEALED|[_/'\"]2025\b)")
    refs = []
    for f in sorted(glob.glob(os.path.join(C.ROOT, "src", "gate2_*.py"))):
        code = re.sub(r'"""[\s\S]*?"""', "", open(f, encoding="utf-8").read())
        code = re.sub(r"#.*", "", code)
        if pat.search(code):
            refs.append(os.path.basename(f))
    allowed = {"gate2_common.py", "gate2_dataset.py", "gate2_test2025.py", "gate2_leakcheck.py", "gate2_freeze.py"}
    bad_files = []
    for f in glob.glob(os.path.join(C.OUT, "**", "*"), recursive=True):
        if "SEALED" in f or os.path.isdir(f) or os.path.basename(f) == "gate2_leakcheck.csv":
            continue
        if f.endswith(".parquet"):
            d = pd.read_parquet(f)
            if "date" in d.columns and (pd.to_datetime(d["date"]).dt.year >= C.TEST_YEAR).any():
                bad_files.append(os.path.relpath(f, C.OUT))
        elif f.endswith((".csv", ".json", ".txt", ".md")):
            if re.search(r"2025-\d\d-\d\d", open(f, encoding="utf-8-sig", errors="ignore").read()):
                bad_files.append(os.path.relpath(f, C.OUT))
    test_dir = os.path.join(C.OUT, "test2025")
    ok = set(refs) <= allowed and not bad_files and not os.path.exists(test_dir) and not os.path.exists(test_dir + ".partial")
    rec("L8 2025 통계 열람 기록 없음", ok,
        f"2025를 가리키는 gate2 코드 {refs} (허용: 생성 dataset·잠금 시험 test2025·해시 freeze·설정 common·이 점검), "
        f"2025 날짜가 든 산출물(하위 폴더·로그 포함) {bad_files or '없음'}, 시험 결과 폴더 {'있음' if os.path.exists(test_dir) else '없음'}")


def L10(n_rows=2000, seed=13):
    """날씨 입력 시각 정렬: 원본 CSV에서 독립 구현(관측 시각 −1시간의 날짜, 라벨 = 그 시각+1)으로 재계산해 대조."""
    tab = pd.read_parquet(C.TABLE_DEV)
    smp = tab.iloc[np.random.default_rng(seed).choice(len(tab), n_rows, replace=False)]
    mism = {}
    for year, g in smp.groupby("year"):
        aws = pd.read_csv(os.path.join(C.ROOT, "data", "AWS", "위치포함", f"AWS_TIM_{int(year)}_위치포함.csv"), low_memory=False)
        t = pd.to_datetime(aws["일시"]) - pd.Timedelta(hours=1)
        aws["date"], aws["lab"] = t.dt.normalize(), t.dt.hour + 1
        aws = aws[aws["구"] != D.JONGNO]
        asos = D.load_asos(int(year))
        a = asos.set_index(["date", "lab"])
        gm = aws.groupby(["구", "date", "lab"])[["기온(°C)", "풍속(m/s)", "강수량(mm)"]].mean()
        for r in g.itertuples():
            k = (r.date, r.label)
            if r.gu == D.JONGNO:
                ta, ws, rn = (a.loc[k, "ta"], a.loc[k, "ws"], a.loc[k, "rn"]) if k in a.index else (np.nan,) * 3
            else:
                kk = (r.gu,) + k
                ta, ws, rn = gm.loc[kk].tolist() if kk in gm.index else (np.nan,) * 3
            cl = a.loc[k, "cloud"] if k in a.index else np.nan
            exp = {"ta": ta, "ws": ws, "rain": (float(rn > 0) if not pd.isna(rn) else np.nan),
                   "rh": a.loc[k, "rh"] if k in a.index else np.nan,
                   "sky3": np.nan if pd.isna(cl) else (0.0 if cl <= 5 else 1.0 if cl <= 8 else 2.0)}
            for c, v in exp.items():
                got = getattr(r, c)
                if not (np.isclose(got, v, rtol=0, atol=1e-9) or (pd.isna(got) and pd.isna(v))):
                    mism[c] = mism.get(c, 0) + 1
    rec("L10 날씨 입력 시각 정렬(독립 재계산)", not mism,
        f"무작위 {n_rows}행 × ta·ws·rain·rh·sky3를 원본 CSV에서 다른 시각 변환식으로 재계산, 불일치 {mism or 0}")


def L9():
    p = os.path.join(C.ROOT, "docs", "Gate2_동결기록.txt")
    ok = os.path.exists(p) and len(re.findall(r"\b[0-9a-f]{64}\b", open(p, encoding="utf-8").read())) >= 2
    rec("L9 동결 기록(해시·날짜) 초안", ok, f"{os.path.relpath(p, C.ROOT)} 존재·SHA-256 기재 {ok} (동결 확정은 사용자 확인 후)")


def main():
    for f in (L1, L2, L3, L4, L5, L6, L7, L8, L9, L10):
        f()
    pd.DataFrame(RES).to_csv(os.path.join(C.OUT, "gate2_leakcheck.csv"), index=False, encoding="utf-8-sig")
    print(f"통과 {sum(r['pass'] for r in RES)}/{len(RES)}")


if __name__ == "__main__":
    main()
