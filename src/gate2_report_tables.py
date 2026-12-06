"""
Gate 2 2024 검증 보고서용 표 생성(산출물 → 마크다운). 손으로 옮겨 적는 오류를 막기 위함.
입력: output/gate2/ 의 selection·scores·grid·by_*·bootstrap·leakcheck·solar 파일 (2024 이하만)
출력: output/gate2/gate2_report_tables.md
"""
import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate2_common as C

NAMES = {"baseline": "기준선(지속성)", "xgboost": "XGBoost", "lightgbm": "LightGBM", "catboost": "CatBoost", "modelB": "모델 B"}


def md(df):
    cols = list(df.columns)
    out = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        out.append("| " + " | ".join(str(r[c]) for c in cols) + " |")
    return "\n".join(out)


def main():
    o = C.OUT
    sel = json.load(open(os.path.join(o, "gate2_selection.json"), encoding="utf-8"))
    A = sel["model_A"]["algo"]
    parts = []

    sc = pd.read_csv(os.path.join(o, "gate2_val2024_scores.csv"))
    t = pd.DataFrame({
        "방법": [NAMES[m] + (" ← 모델 A" if m == A else "") for m in sc["method"]],
        "θ (ppm)": sc["theta"].map("{:.3f}".format),
        "CSI": sc["CSI"].map("{:.4f}".format), "POD": sc["POD"].map("{:.4f}".format),
        "FAR": sc["FAR"].map("{:.4f}".format), "빈도편향": sc["freq_bias"].map("{:.3f}".format),
        "MAE (ppm)": sc["MAE"].map("{:.5f}".format), "RMSE (ppm)": sc["RMSE"].map("{:.5f}".format),
        "적중/놓침/헛경보": [f"{a:,}/{b:,}/{c:,}" for a, b, c in zip(sc["hits"], sc["misses"], sc["false_alarms"])],
    })
    parts.append("## 점수표 (2024 공통 평가 행)\n\n" + md(t))

    rows = []
    for a in C.ALGOS:
        c = sel["candidates"][a]
        rows.append({"후보": NAMES[a], "선택 조합": json.dumps(c["params"], ensure_ascii=False), "트리 수": c["n_trees"],
                     "2024 RMSE": f"{c['rmse_2024']:.6f}", "θ": f"{c['theta']:.3f}", "2024 CSI": f"{c['CSI_2024']:.4f}"})
    b = sel["model_B"]
    rows.append({"후보": f"모델 B ({NAMES[A]})", "선택 조합": json.dumps(b["params"], ensure_ascii=False), "트리 수": b["n_trees"],
                 "2024 RMSE": f"{b['rmse_2024']:.6f}", "θ": f"{b['theta']:.3f}", "2024 CSI": f"{b['CSI_2024']:.4f}"})
    parts.append("## 선택 결과\n\n" + md(pd.DataFrame(rows)))

    for a in C.ALGOS + [f"modelB_{A}"]:
        g = pd.read_csv(os.path.join(o, f"gate2_grid_{a}.csv"))
        g = g.drop(columns=[c for c in ("sec", "subsample", "colsample_bytree") if c in g.columns])
        g["rmse_2024"] = g["rmse_2024"].map("{:.6f}".format)
        parts.append(f"## 격자: {a}\n\n" + md(g))

    s = sel["solar_model"]
    parts.append("## 일사 모델\n\n" + f"- 알고리즘 {s['algo']}, 조합 {s['params']}, 트리 {s['n_trees']}, CV 평균 RMSE {s['cv_mean_rmse']:.4f} MJ/m²/h\n"
                 + "- 연도별 교차 예측 RMSE: " + ", ".join(f"{y} {v:.4f}" for y, v in s["rmse_by_year"].items()) + "\n"
                 + "- 학습 연도: " + "; ".join(f"{f['pred_year']}←{f['train_years']}" for f in s["folds"]))

    for by in ("month", "label"):
        d = pd.read_csv(os.path.join(o, f"gate2_val2024_by_{by}.csv"))
        p = d.pivot(index=by, columns="method", values="CSI").round(4)
        r = d.drop_duplicates(by).set_index(by)["event_rate_%"].round(2)
        p.insert(0, "사건 비율 %", r)
        parts.append(f"## {by}별 CSI (2024)\n\n" + md(p.reset_index()))

    bp = os.path.join(o, "gate2_bootstrap_dryrun_2024.csv")
    if os.path.exists(bp):
        d = pd.read_csv(bp)
        for c in ("delta_CSI", "ci_low", "ci_high"):
            d[c] = d[c].map("{:+.4f}".format)
        parts.append("## 부트스트랩 동작 시험 (2024, 판정 아님)\n\n" + md(d[["comparison", "scheme", "B", "seed", "n_days", "delta_CSI", "ci_low", "ci_high", "n_nan"]]))
    lp = os.path.join(o, "gate2_leakcheck.csv")
    if os.path.exists(lp):
        parts.append("## 누수 점검\n\n" + md(pd.read_csv(lp)))
    ex = sel["eval_rows_2024"]
    parts.insert(0, f"# Gate 2 2024 표 (자동 생성)\n\n- 2024 평가 행: {ex['eval_rows']:,} / 격자 {ex['grid_rows']:,} "
                    f"(제외 {ex['excluded']:,} = {ex['excluded_pct']}%: 정답 결측 {ex['excluded_y_missing']:,}, 정답은 있으나 기준선 입력 결측 {ex['excluded_baseline_missing_only']:,})\n"
                    f"- 평가 행 사건 비율: {sel['eval_event_rate_2024_%']:.2f}%\n- 학습 행(2018–2023): {sel['train_rows']:,}")
    open(os.path.join(o, "gate2_report_tables.md"), "w", encoding="utf-8").write("\n\n".join(parts) + "\n")
    print("저장: output/gate2/gate2_report_tables.md")


if __name__ == "__main__":
    main()
