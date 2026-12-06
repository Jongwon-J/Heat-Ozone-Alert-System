"""
모델 B용 D일 시간별 일사량 예측 (문서 v1.1 2.3절).

- 대상: ASOS 108 일사(MJ/m², 라벨 11~18). 입력: 하늘상태·맑은 하늘 이론 일사·D-1 관측 일사 합·달력.
- 알고리즘: 모델 A와 같은 알고리즘, 같은 격자(v1.1 결정).
- 조합·트리 수: 2018–2023 연도별 교차검증(6겹, 한 해씩 빼고 학습 → 뺀 해 RMSE)의 평균 RMSE 곡선에
  인내 100 조기 종료 규칙을 적용해 한 번 정한다. 2024는 쓰지 않는다.
- 교차 예측: 2018–2023 각 연도 Y는 Y를 뺀 2018–2023으로 학습한 모델이 예측.
  2024는 2018–2023으로 학습한 모델이 예측. (2025는 2018–2024로 학습 — gate2_test2025.py)
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate2_common as C
import gate2_dataset as D
import gate2_models as M


def solar_table(tab):
    """학습표의 (날짜, 라벨) 단위 일사 입력 + ASOS 108 관측 일사(정답)."""
    s = tab.drop_duplicates(["date", "label"])[["date", "year", "label"] + [c for c in C.SOLAR_MODEL_FEATURES if c != "label"]]
    obs = []
    for y in sorted(s["year"].unique()):
        a = D.load_asos(int(y))
        obs.append(a[["date", "lab", "sr"]].rename(columns={"lab": "label", "sr": "sr_obs"}))
    s = s.merge(pd.concat(obs), on=["date", "label"], how="left")
    return s.sort_values(["date", "label"]).reset_index(drop=True)


def select_config(s, algo, years):
    """연도별 교차검증 평균 RMSE 곡선 → (조합, 트리 수)."""
    rows, curves = [], {}
    tr_all = s[s["year"].isin(years) & s["sr_obs"].notna()]
    for gi, params in enumerate(C.GRIDS[algo]):
        cs = []
        for y in years:
            tr, va = tr_all[tr_all["year"] != y], tr_all[tr_all["year"] == y]
            Xtr = M.prepare_X(tr, C.SOLAR_MODEL_FEATURES, algo, None)
            Xva = M.prepare_X(va, C.SOLAR_MODEL_FEATURES, algo, None)
            _, _, curve = M.fit(algo, params, Xtr, tr["sr_obs"], Xva, va["sr_obs"], n_trees=C.MAX_TREES, record_curve=True)
            cs.append(curve)
        mean_curve = np.mean(np.vstack(cs), axis=0)
        n_best, r = M.patience_best(mean_curve)
        rows.append({"grid_id": gi, **params, "cv_mean_rmse": r, "n_trees": n_best})
        print(f"  [일사 {algo}] {gi:2d} {params} → CV RMSE {r:.5f}, 트리 {n_best}", flush=True)
    g = pd.DataFrame(rows)
    best = g["cv_mean_rmse"].min()
    if (g["cv_mean_rmse"] == best).sum() > 1:
        raise C.TieError(f"일사 모델 조합 동률: {g[g['cv_mean_rmse'] == best]}")
    return g, g.loc[g["cv_mean_rmse"].idxmin()]


def cross_predict(s, algo, params, n_trees, cv_years, target_year=None):
    """cv_years 각 해: 나머지 cv_years로 학습한 모델이 예측. target_year: cv_years 전체로 학습한 모델이 예측."""
    out, meta = [], []
    ok = s["sr_obs"].notna()
    for y in cv_years:
        tr = s[s["year"].isin(cv_years) & (s["year"] != y) & ok]
        pr = s[s["year"] == y]
        m, _, _ = M.fit(algo, params, M.prepare_X(tr, C.SOLAR_MODEL_FEATURES, algo, None), tr["sr_obs"], n_trees=n_trees)
        out.append(pr[["date", "label"]].assign(solar_pred=M.predict(algo, m, M.prepare_X(pr, C.SOLAR_MODEL_FEATURES, algo, None))))
        meta.append({"pred_year": int(y), "train_years": sorted(int(v) for v in tr["year"].unique())})
    if target_year is not None:
        tr = s[s["year"].isin(cv_years) & ok]
        pr = s[s["year"] == target_year]
        m, _, _ = M.fit(algo, params, M.prepare_X(tr, C.SOLAR_MODEL_FEATURES, algo, None), tr["sr_obs"], n_trees=n_trees)
        out.append(pr[["date", "label"]].assign(solar_pred=M.predict(algo, m, M.prepare_X(pr, C.SOLAR_MODEL_FEATURES, algo, None))))
        meta.append({"pred_year": int(target_year), "train_years": sorted(int(v) for v in tr["year"].unique())})
    return pd.concat(out, ignore_index=True), meta


def run(tab, algo):
    s = solar_table(tab)
    g, best = select_config(s, algo, C.TRAIN_YEARS)
    params = C.GRIDS[algo][int(best["grid_id"])]
    n_trees = int(best["n_trees"])
    pred, meta = cross_predict(s, algo, params, n_trees, C.TRAIN_YEARS, target_year=C.VAL_YEAR)
    pred = pred.merge(s[["date", "label", "year", "sr_obs"]], on=["date", "label"])
    g.to_csv(os.path.join(C.OUT, f"gate2_solar_grid_{algo}.csv"), index=False, encoding="utf-8-sig")
    pred.to_parquet(C.SOLAR_DEV)
    info = {"algo": algo, "params": params, "n_trees": n_trees, "cv_mean_rmse": float(best["cv_mean_rmse"]),
            "folds": meta}
    ok = pred["sr_obs"].notna()
    info["rmse_by_year"] = {int(y): C.rmse(d["sr_obs"], d["solar_pred"]) for y, d in pred[ok].groupby("year")}
    with open(os.path.join(C.OUT, "gate2_solar_info.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=2)
    return pred, info
