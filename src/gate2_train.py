"""
Gate 2 학습·2024 검증 (문서 v1.1 1.4·2.2·2.3·2.4·3.1·3.2·3.5절). 2025는 열지 않는다.

순서
  1) 공통 평가 행(3.2절 규칙을 2024에 적용): 실제값과 기준선 입력(D-1 같은 라벨)이 모두 있는 행
  2) 기준선(지속성 예보): θ를 2024 CSI 최대로 선택
  3) 후보 3개(XGBoost·LightGBM·CatBoost): 2018–2023 학습, 격자별 2024 RMSE 조기 종료 → 2024 RMSE 최소 조합
     → 그 조합의 θ를 2024 CSI 최대로 선택
  4) 모델 A = 2024 CSI가 가장 높은 후보 (동률이면 멈춤)
  5) 모델 B = 모델 A 알고리즘 + 예측 일사량(2.3절 교차 예측), 같은 격자·조기 종료·θ 절차
  모든 RMSE·CSI는 같은 2024 공통 평가 행으로 계산한다.

출력(output/gate2/): gate2_grid_*.csv, gate2_val2024_scores.csv, gate2_val2024_by_*.csv, gate2_selection.json,
                    gate2_val2024_predictions.parquet, gate2_theta_curves_2024.csv
실행: python src/gate2_train.py
"""
import json
import os
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate2_common as C
import gate2_models as M
import gate2_solar as S


def load_dev():
    tab = pd.read_parquet(C.TABLE_DEV)
    assert set(tab["year"].unique()) <= set(C.TRAIN_YEARS + [C.VAL_YEAR]), "학습표에 2018–2024 밖 연도가 있음"
    return tab


def split(tab):
    tr = tab[tab["year"].isin(C.TRAIN_YEARS) & tab["y"].notna()].copy()
    v_all = tab[tab["year"] == C.VAL_YEAR]
    common = v_all["y"].notna() & v_all[C.BASELINE_COL].notna()
    va = v_all[common].copy()
    excl = {"grid_rows": int(len(v_all)), "eval_rows": int(common.sum()),
            "excluded": int((~common).sum()), "excluded_pct": round(100 * float((~common).mean()), 2),
            "excluded_y_missing": int(v_all["y"].isna().sum()),
            "excluded_baseline_missing_only": int((v_all["y"].notna() & v_all[C.BASELINE_COL].isna()).sum())}
    return tr, va, excl


def tune(algo, features, tr, va, cats, tag):
    """격자 전체를 2024 RMSE 조기 종료로 학습 → RMSE 최소 조합."""
    Xtr, Xva = M.prepare_X(tr, features, algo, cats), M.prepare_X(va, features, algo, cats)
    rows, preds = [], {}
    for gi, params in enumerate(C.GRIDS[algo]):
        t0 = time.time()
        m, n_used, _ = M.fit(algo, params, Xtr, tr["y"], Xva, va["y"])
        p = M.predict(algo, m, Xva)
        r = C.rmse(va["y"], p)
        rows.append({"grid_id": gi, **params, "n_trees": n_used, "rmse_2024": r, "sec": round(time.time() - t0, 1)})
        preds[gi] = p
        print(f"  [{tag}] {gi:2d} {params} → 트리 {n_used}, RMSE {r:.6f} ({time.time() - t0:.0f}s)", flush=True)
    g = pd.DataFrame(rows)
    g.to_csv(os.path.join(C.OUT, f"gate2_grid_{tag}.csv"), index=False, encoding="utf-8-sig")
    best = g["rmse_2024"].min()
    if (g["rmse_2024"] == best).sum() > 1:
        raise C.TieError(f"{tag} RMSE 동률: {g[g['rmse_2024'] == best]}")
    gi = int(g.loc[g["rmse_2024"].idxmin(), "grid_id"])
    return {"algo": algo, "grid_id": gi, "params": C.GRIDS[algo][gi],
            "n_trees": int(g.loc[gi, "n_trees"]), "rmse_2024": float(best)}, preds[gi]


def breakdown(va, preds, thetas, by):
    rows = []
    for key, d in va.groupby(by):
        for name, col in preds.items():
            s = C.scores(d["y"], d[col], thetas[name])
            rows.append({by: key, "method": name, **s, "event_rate_%": 100 * float(C.is_event(d["y"]).mean())})
    return pd.DataFrame(rows)


def main():
    tab = load_dev()
    cats = sorted(tab["station"].unique().tolist())
    tr, va, excl = split(tab)
    print(f"학습 행(2018–2023, 정답 있음): {len(tr):,} / 2024 공통 평가 행: {excl['eval_rows']:,} (제외 {excl['excluded']:,}, {excl['excluded_pct']}%)")

    sel = {"eval_rows_2024": excl, "train_rows": int(len(tr)), "theta_grid": [float(C.THETAS[0]), float(C.THETAS[-1]), 0.001]}
    out = va[["station", "date", "label", "y", C.BASELINE_COL]].copy()
    curves = {"theta": C.THETAS}

    # ---- 기준선 ----
    th, csi, cv = C.pick_theta(va["y"], va[C.BASELINE_COL])
    sel["baseline"] = {"theta": th, "CSI_2024": csi}
    out["pred_baseline"] = va[C.BASELINE_COL].to_numpy()
    curves["baseline"] = cv
    print(f"기준선: θ={th:.3f}, CSI={csi:.4f}")

    # ---- 후보 3개 ----
    sel["candidates"] = {}
    for algo in C.ALGOS:
        info, p = tune(algo, C.FEATURES_A, tr, va, cats, algo)
        th, csi, cv = C.pick_theta(va["y"], p)
        info.update(theta=th, CSI_2024=csi)
        sel["candidates"][algo] = info
        out[f"pred_{algo}"] = p
        curves[algo] = cv
        print(f"{algo}: 조합 {info['grid_id']} 트리 {info['n_trees']} RMSE {info['rmse_2024']:.6f} θ={th:.3f} CSI={csi:.4f}", flush=True)

    csis = {a: sel["candidates"][a]["CSI_2024"] for a in C.ALGOS}
    top = max(csis.values())
    if sum(v == top for v in csis.values()) > 1:
        raise C.TieError(f"모델 A 선택 동률: {csis}")
    algo_a = max(csis, key=csis.get)
    sel["model_A"] = {"algo": algo_a, "rule": "2024 CSI 최대 후보 (v1.1 1.4·2.2절)", "CSI_by_algo": csis}
    print(f"모델 A = {algo_a}")

    # ---- 모델 B: 일사 교차 예측 → 같은 알고리즘 ----
    solar, sinfo = S.run(tab, algo_a)
    sel["solar_model"] = sinfo
    tabB = tab.merge(solar[["date", "label", "solar_pred"]], on=["date", "label"], how="left")
    assert tabB["solar_pred"].notna().all(), "일사 예측 누락 행"
    trB, vaB, _ = split(tabB)
    assert (vaB[["station", "date", "label"]].to_numpy() == va[["station", "date", "label"]].to_numpy()).all(), "모델 B 평가 행이 다름"
    info, p = tune(algo_a, C.FEATURES_B, trB, vaB, cats, f"modelB_{algo_a}")
    th, csi, cv = C.pick_theta(vaB["y"], p)
    info.update(theta=th, CSI_2024=csi)
    sel["model_B"] = info
    out["pred_modelB"] = p
    curves["modelB"] = cv
    print(f"모델 B: 조합 {info['grid_id']} 트리 {info['n_trees']} RMSE {info['rmse_2024']:.6f} θ={th:.3f} CSI={csi:.4f}")

    # ---- 점수표 (모두 같은 2024 공통 평가 행) ----
    thetas = {"baseline": sel["baseline"]["theta"], **{a: sel["candidates"][a]["theta"] for a in C.ALGOS},
              "modelB": sel["model_B"]["theta"]}
    pcols = {"baseline": "pred_baseline", **{a: f"pred_{a}" for a in C.ALGOS}, "modelB": "pred_modelB"}
    rows = []
    for name, col in pcols.items():
        rows.append({"method": name, **C.scores(out["y"], out[col], thetas[name]),
                     "RMSE": C.rmse(out["y"], out[col])})
    sc = pd.DataFrame(rows)
    sc.to_csv(os.path.join(C.OUT, "gate2_val2024_scores.csv"), index=False, encoding="utf-8-sig")
    print(sc.round(4).to_string(index=False))
    out["month"] = out["date"].dt.month
    keep = {"baseline": "pred_baseline", algo_a: f"pred_{algo_a}", "modelB": "pred_modelB"}
    for by in ("month", "label", "station"):
        breakdown(out, keep, thetas, by).to_csv(os.path.join(C.OUT, f"gate2_val2024_by_{by}.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(curves).to_csv(os.path.join(C.OUT, "gate2_theta_curves_2024.csv"), index=False, encoding="utf-8-sig")
    out.to_parquet(os.path.join(C.OUT, "gate2_val2024_predictions.parquet"))
    sel["eval_event_rate_2024_%"] = 100 * float(C.is_event(out["y"]).mean())
    with open(os.path.join(C.OUT, "gate2_selection.json"), "w", encoding="utf-8") as f:
        json.dump(sel, f, ensure_ascii=False, indent=2, default=float)
    print("저장 완료")


if __name__ == "__main__":
    main()
