"""
Gate 2 사후 분석 (판정과 무관) — 문서 v1.1 7장 결과 해설.

판정(모델 A 불통과)·θ·모델·하이퍼파라미터는 바꾸지 않는다. 판정 결과 파일(output/gate2/test2025/)은 읽기만 한다.
"다르게 했다면"은 '만약 ~했다면(참고)' 표로만 낸다.

1) SHAP: 2025 판정 모델 A(CatBoost, 2018–2024 재학습, 고정 트리 수)를 같은 코드로 다시 학습 → 판정 예측과 같은지 확인 →
   CatBoost 내장 ShapValues(정확한 TreeSHAP)로 2025 평가 행의 기여도. 상위 변수, 라벨별·월별 평균 |SHAP|.
2) 고농도 시작일·종료일: 지점-날짜 단위 '고농도일' = 그날 라벨 11~18 중 하나라도 ≥0.091.
   시작일 = 고농도일 & 전날 비고농도일, 종료일 = 비고농도일 & 전날 고농도일, 지속일 = 고농도일 & 전날 고농도일.
   (전날 관측이 하나도 없으면 분류하지 않음, 5/1은 전날이 표 밖이라 제외) 행 단위 적중·놓침·헛경보.
3) 헛경보: 월별·라벨별 빈도편향, 7월 날짜별 헛경보 상위 5일의 기상(25개 구 평균)·실제 오존.
4) θ 이전 편향: 2018–2023판(pred_A_ref)과 2018–2024판(pred_A)의 2025 예측 분포, 같은 θ에서 경보 빈도.
   만약(참고): 2025 고농도 빈도에 맞춘 θ, 2025 CSI 최대 θ(사후 최적, 판정에 쓸 수 없음).
5) 표본 크기: 2024·2025 사건 수, 사건 일수, 날짜 블록 수, 부트스트랩 ΔCSI 분포·구간 폭.
6) 대표 사례 4일: 시간별 오존 곡선(25개 구 평균)과 그날 날씨.
출력: output/gate2/posthoc/   실행: python src/gate2_posthoc.py
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate2_common as C
import gate2_models as M
import gate2_bootstrap as BS
import gate2_dataset as D

OUT = os.path.join(C.OUT, "posthoc")
os.makedirs(OUT, exist_ok=True)
TAG = "사후 분석(판정과 무관)"
plt.rcParams["font.family"] = "AppleGothic"
plt.rcParams["axes.unicode_minus"] = False

FEAT_KO = {
    "o3_d1_max": "D-1 일최고 오존", "o3_d3d1_max_mean": "D-3~D-1 일최고 오존 평균", "no2_d1_mean": "D-1 NO₂ 평균",
    "ta": "D일 기온(대상 시각)", "ta_dmax": "D일 최고기온", "sky3": "D일 하늘상태", "ws": "D일 풍속", "rh": "D일 습도",
    "rain": "D일 강수 여부", "clearsky": "맑은 하늘 이론 일사", "sr_d1_sum": "D-1 관측 일사 합", "month": "월",
    "doy_sin": "연중일 sin", "doy_cos": "연중일 cos", "dow": "요일", "holiday": "공휴일", "label": "시간 라벨", "station": "지점",
    **{f"o3_d1_l{h}": f"D-1 라벨 {h} 오존" for h in C.LABELS},
}
RES = {}


def save(df, name):
    df.to_csv(os.path.join(OUT, name), index=False, encoding="utf-8-sig")


def savefig(fig, name):
    fig.savefig(os.path.join(OUT, name), dpi=150, bbox_inches="tight")
    plt.close(fig)


def load():
    sel = json.load(open(os.path.join(C.OUT, "gate2_selection.json"), encoding="utf-8"))
    verdict = json.load(open(os.path.join(C.OUT, "test2025", "verdict.json"), encoding="utf-8"))
    dev = pd.read_parquet(C.TABLE_DEV)
    test = pd.read_parquet(C.TABLE_TEST)
    pred = pd.read_parquet(os.path.join(C.OUT, "test2025", "predictions.parquet"))
    te = pred.merge(test.drop(columns=["y", C.BASELINE_COL, "month"]), on=["station", "date", "label"], how="left", validate="1:1")
    th = {"baseline": sel["baseline"]["theta"], "A": sel["candidates"]["catboost"]["theta"], "B": sel["model_B"]["theta"]}
    return sel, verdict, dev, test, te, th


# ------------------------------------------------------------------ 1. SHAP
def shap_part(sel, dev, te):
    from catboost import Pool
    ca = sel["candidates"][sel["model_A"]["algo"]]
    cats = sorted(dev["station"].unique().tolist())
    tr = dev[dev["year"].isin(C.TRAIN_YEARS + [C.VAL_YEAR]) & dev["y"].notna()]
    m, _, _ = M.fit("catboost", ca["params"], M.prepare_X(tr, C.FEATURES_A, "catboost", cats), tr["y"], n_trees=ca["n_trees"])
    X = M.prepare_X(te, C.FEATURES_A, "catboost", cats)
    p = M.predict("catboost", m, X)
    RES["shap_refit_max_abs_diff_vs_verdict_pred"] = float(np.max(np.abs(p - te["pred_A"].to_numpy())))
    sv = m.get_feature_importance(Pool(X, cat_features=["station"]), type="ShapValues")
    S = pd.DataFrame(sv[:, :-1], columns=C.FEATURES_A)
    RES["shap_additivity_max_err"] = float(np.max(np.abs(sv.sum(axis=1) - p)))
    imp = S.abs().mean().sort_values(ascending=False)
    t = pd.DataFrame({"feature": imp.index, "이름": [FEAT_KO[f] for f in imp.index], "mean_abs_shap_ppm": imp.values})
    t["share_%"] = 100 * t["mean_abs_shap_ppm"] / t["mean_abs_shap_ppm"].sum()
    save(t, "shap_importance_2025.csv")
    top = imp.index[:10].tolist()
    for by in ("label", "month"):
        g = S.abs()[top].groupby(te[by].to_numpy()).mean()
        g.index.name = f"by_{by}"
        g.reset_index().to_csv(os.path.join(OUT, f"shap_by_{by}_2025.csv"), index=False, encoding="utf-8-sig")
    # 고농도 예보 행에서의 평균 SHAP(부호 포함): 무엇이 예측을 θ 위로 올렸나
    fc = C.is_forecast(p, sel["candidates"]["catboost"]["theta"])
    ev = C.is_event(te["y"])
    signed = pd.DataFrame({
        "feature": top, "이름": [FEAT_KO[f] for f in top],
        "적중행_평균SHAP": S.loc[fc & ev, top].mean().values, "헛경보행_평균SHAP": S.loc[fc & ~ev, top].mean().values,
        "놓침행_평균SHAP": S.loc[~fc & ev, top].mean().values})
    save(signed, "shap_signed_by_outcome_2025.csv")

    fig, ax = plt.subplots(figsize=(8, 6))
    t15 = t.head(15).iloc[::-1]
    ax.barh(t15["이름"], t15["mean_abs_shap_ppm"] * 1000, color="#3b6ea8")
    ax.set_xlabel("평균 |SHAP| (ppb)")
    ax.set_title(f"[{TAG}] 모델 A 변수 기여도 상위 15 (2025 평가 행)")
    savefig(fig, "fig1_shap_top15.png")

    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    for ax, by in zip(axes, ("label", "month")):
        g = pd.read_csv(os.path.join(OUT, f"shap_by_{by}_2025.csv")).set_index(f"by_{by}")
        im = ax.imshow(g.T.to_numpy() * 1000, aspect="auto", cmap="Blues")
        ax.set_yticks(range(len(top)), [FEAT_KO[f] for f in top])
        ax.set_xticks(range(len(g)), [int(v) for v in g.index])
        ax.set_xlabel({"label": "시간 라벨", "month": "월"}[by])
        fig.colorbar(im, ax=ax, label="평균 |SHAP| (ppb)")
    fig.suptitle(f"[{TAG}] 상위 10개 변수의 시간 라벨별·월별 기여도 (2025)")
    savefig(fig, "fig2_shap_by_label_month.png")
    return imp


# ------------------------------------------------------------------ 2. 시작일·종료일
def episode_part(test, te, th):
    full = test[test["y"].notna()]
    hi = full.groupby(["station", "date"])["y"].apply(lambda v: bool(C.is_event(v).any())).rename("hi").reset_index()
    hi = hi.sort_values(["station", "date"])
    prev = hi.assign(date=hi["date"] + pd.Timedelta(days=1)).rename(columns={"hi": "hi_prev"})
    hi = hi.merge(prev, on=["station", "date"], how="left")
    def kind(r):
        if pd.isna(r.hi_prev):
            return "분류 불가(전날 관측 없음)"
        if r.hi and not r.hi_prev:
            return "시작일"
        if r.hi and r.hi_prev:
            return "지속일"
        if not r.hi and r.hi_prev:
            return "종료일"
        return "비고농도 지속"
    hi["kind"] = hi.apply(kind, axis=1)
    x = te.merge(hi[["station", "date", "kind"]], on=["station", "date"], how="left")
    obs = C.is_event(x["y"])
    rows = []
    for k in ["시작일", "지속일", "종료일", "비고농도 지속", "분류 불가(전날 관측 없음)"]:
        mk = (x["kind"] == k).to_numpy()
        n_sd = int(hi["kind"].eq(k).sum())
        for meth, col in (("기준선", "pred_baseline"), ("모델 A", "pred_A")):
            f = C.is_forecast(x[col], th["baseline" if meth == "기준선" else "A"])
            a, b, c = C.contingency(obs[mk], f[mk])
            rows.append({"구분": k, "지점-날짜 수": n_sd, "평가 행": int(mk.sum()), "방법": meth,
                         "적중": a, "놓침": b, "헛경보": c, "CSI": C.csi_from(a, b, c)})
    t = pd.DataFrame(rows)
    save(t, "episode_start_end_2025.csv")
    piv = t.pivot(index="구분", columns="방법", values=["적중", "놓침", "헛경보"]).loc[["시작일", "지속일", "종료일", "비고농도 지속"]]
    fig, axes = plt.subplots(1, 4, figsize=(18, 4.5), sharey=False)
    for ax, k in zip(axes, ["시작일", "지속일", "종료일", "비고농도 지속"]):
        v = piv.loc[k]
        idx = np.arange(3)
        ax.bar(idx - 0.2, [v[("적중", "기준선")], v[("놓침", "기준선")], v[("헛경보", "기준선")]], 0.4, label="지속성(기준선)", color="#999999")
        ax.bar(idx + 0.2, [v[("적중", "모델 A")], v[("놓침", "모델 A")], v[("헛경보", "모델 A")]], 0.4, label="모델 A", color="#3b6ea8")
        ax.set_xticks(idx, ["적중", "놓침", "헛경보"])
        ax.set_title(k + (" (전날·오늘 모두 고농도 없음)" if k == "비고농도 지속" else ""))
    axes[0].set_ylabel("행 수 (지점 × 라벨)")
    axes[0].legend()
    fig.suptitle(f"[{TAG}] 날의 종류별 적중·놓침·헛경보 — 모델 A는 시작·종료일에 이기고 비고농도일 헛경보로 잃음 (2025)")
    savefig(fig, "fig3_episode_start_end.png")
    return x


# ------------------------------------------------------------------ 3. 헛경보
def false_alarm_part(te, th):
    rows = []
    for by in ("month", "label"):
        for k, d in te.groupby(by):
            for meth, col, t in (("기준선", "pred_baseline", th["baseline"]), ("모델 A", "pred_A", th["A"]),
                                 ("모델 A 2018–2023판(참고)", "pred_A_ref", th["A"])):
                s = C.scores(d["y"], d[col], t)
                rows.append({"기준": by, "값": int(k), "방법": meth, "빈도편향": s["freq_bias"], "헛경보": s["false_alarms"],
                             "적중": s["hits"], "놓침": s["misses"], "사건 비율 %": 100 * float(C.is_event(d["y"]).mean())})
    save(pd.DataFrame(rows), "freq_bias_by_month_label_2025.csv")

    asos = D.load_asos(C.TEST_YEAR).rename(columns={"lab": "label"})[["date", "label", "sr", "cloud"]]
    x = te.merge(asos, on=["date", "label"], how="left")
    x["fa_A"] = (~C.is_event(x["y"]) & C.is_forecast(x["pred_A"], th["A"])).astype(int)
    x["hit_A"] = (C.is_event(x["y"]) & C.is_forecast(x["pred_A"], th["A"])).astype(int)
    x["ev"] = C.is_event(x["y"]).astype(int)
    x["fc_A"] = C.is_forecast(x["pred_A"], th["A"]).astype(int)
    day = x.groupby("date").agg(
        헛경보=("fa_A", "sum"), 적중=("hit_A", "sum"), 사건=("ev", "sum"), 예보=("fc_A", "sum"),
        실제오존_평균=("y", "mean"), 실제오존_최고=("y", "max"), 예측오존_평균=("pred_A", "mean"),
        D1오존_평균=(C.BASELINE_COL, "mean"), 기온_평균=("ta", "mean"), 최고기온_평균=("ta_dmax", "mean"),
        전운량_평균=("cloud", "mean"), 하늘상태_평균=("sky3", "mean"), 일사_관측_평균=("sr", "mean"),
        이론일사_평균=("clearsky", "mean"), 풍속_평균=("ws", "mean"), 습도_평균=("rh", "mean"), 강수시간비율=("rain", "mean"),
        NO2_D1=("no2_d1_mean", "mean")).reset_index()
    day["month"] = day["date"].dt.month
    save(day, "daily_summary_2025.csv")
    jul = day[day["month"] == 7].sort_values("헛경보", ascending=False)
    top5 = jul.head(5)
    save(top5, "july_top5_false_alarm_days.csv")
    groups = {
        "7월 헛경보 상위 5일": top5,
        "7월 적중 있는 날(헛경보 상위 5일 제외)": jul.iloc[5:][jul.iloc[5:]["적중"] > 0],
        "7월 예보·사건 모두 없는 날": jul[(jul["예보"] == 0) & (jul["사건"] == 0)],
    }
    cols = ["헛경보", "적중", "사건", "예보", "실제오존_평균", "실제오존_최고", "예측오존_평균", "D1오존_평균", "기온_평균", "최고기온_평균",
            "전운량_평균", "일사_관측_평균", "이론일사_평균", "풍속_평균", "습도_평균", "강수시간비율", "NO2_D1"]
    cmp_ = pd.DataFrame({k: g[cols].mean() for k, g in groups.items()}).T
    cmp_.insert(0, "날짜 수", [len(g) for g in groups.values()])
    cmp_.reset_index(names="구분").to_csv(os.path.join(OUT, "july_fa_weather_compare.csv"), index=False, encoding="utf-8-sig")
    RES["july_fa_share_top5_%"] = float(100 * top5["헛경보"].sum() / jul["헛경보"].sum())

    fig, ax = plt.subplots(figsize=(12, 4.5))
    ax.bar(jul.sort_values("date")["date"].dt.day, jul.sort_values("date")["헛경보"], color="#d9822b", label="모델 A 헛경보 행")
    ax.bar(jul.sort_values("date")["date"].dt.day, jul.sort_values("date")["적중"], bottom=jul.sort_values("date")["헛경보"],
           color="#3b6ea8", label="모델 A 적중 행")
    ax2 = ax.twinx()
    js = jul.sort_values("date")
    ax2.plot(js["date"].dt.day, js["실제오존_최고"] * 1000, "k.-", label="실제 오존 최고(ppb)")
    ax2.axhline(91, color="red", ls="--", lw=1)
    ax.set_xlabel("7월 일")
    ax.set_ylabel("행 수 (25개 구 × 8라벨)")
    ax2.set_ylabel("실제 오존 최고 (ppb)")
    ax.legend(loc="upper left")
    ax2.legend(loc="upper right")
    ax.set_title(f"[{TAG}] 2025년 7월 날짜별 모델 A 헛경보·적중과 실제 오존 최고")
    savefig(fig, "fig4_july_false_alarms.png")
    return x, day


# ------------------------------------------------------------------ 4. θ 이전 편향
def theta_part(te, th, dev):
    val = pd.read_parquet(os.path.join(C.OUT, "gate2_val2024_predictions.parquet"))
    q = [0.5, 0.75, 0.9, 0.95, 0.99]
    rows = []
    for name, v in (("2018–2023판 → 2024 예측(θ 선택에 쓴 분포)", val["pred_catboost"]),
                    ("2018–2023판 → 2025 예측(참고판)", te["pred_A_ref"]),
                    ("2018–2024판 → 2025 예측(판정)", te["pred_A"])):
        r = {"분포": name, "평균": v.mean(), **{f"{int(k*100)}%": v.quantile(k) for k in q},
             "θ=0.076 이상 비율 %": 100 * float(C.is_forecast(v, th["A"]).mean())}
        rows.append(r)
    rows.append({"분포": "실제 2024 고농도 비율 %(참고)", "θ=0.076 이상 비율 %": 100 * float(C.is_event(val["y"]).mean())})
    rows.append({"분포": "실제 2025 고농도 비율 %(참고)", "θ=0.076 이상 비율 %": 100 * float(C.is_event(te["y"]).mean())})
    save(pd.DataFrame(rows), "theta_transfer_distribution.csv")
    d = te["pred_A"] - te["pred_A_ref"]
    bym = te.assign(diff=d).groupby("month").agg(평균차_ppm=("diff", "mean"),
                                                판정판_경보율=("pred_A", lambda v: 100 * C.is_forecast(v, th["A"]).mean()),
                                                참고판_경보율=("pred_A_ref", lambda v: 100 * C.is_forecast(v, th["A"]).mean()),
                                                사건비율=("y", lambda v: 100 * C.is_event(v).mean())).reset_index()
    save(bym, "theta_transfer_by_month.csv")
    RES["pred_A_minus_ref_mean_ppm"] = float(d.mean())
    # 2024 학습 자료의 고농도 비율이 학습 정답에 미친 영향
    tr = dev[dev["y"].notna()]
    RES["train_event_rate_2018_2023_%"] = float(100 * C.is_event(tr[tr["year"] <= 2023]["y"]).mean())
    RES["train_event_rate_2018_2024_%"] = float(100 * C.is_event(tr["y"]).mean())

    # 만약(참고) 표
    ev_rate = float(C.is_event(te["y"]).mean())
    def theta_for_bias1(v):
        b = np.array([C.is_forecast(v, t).mean() / ev_rate for t in C.THETAS])
        return float(C.THETAS[np.argmin(np.abs(b - 1))])
    rows = []
    for meth, col, t_judge in (("기준선", "pred_baseline", th["baseline"]), ("모델 A(판정판)", "pred_A", th["A"]),
                               ("모델 A 2018–2023판", "pred_A_ref", th["A"])):
        curve = C.csi_curve(te["y"], te[col])
        t_bias = theta_for_bias1(te[col])
        t_best = float(C.THETAS[np.nanargmax(curve)])
        for lab, t in (("판정 θ(2024 선택값)", t_judge), ("만약: 2025 빈도편향≈1 θ(참고)", t_bias), ("만약: 2025 CSI 최대 θ(사후 최적, 참고)", t_best)):
            s = C.scores(te["y"], te[col], t)
            rows.append({"방법": meth, "θ 종류": lab, "θ": t, "CSI": s["CSI"], "빈도편향": s["freq_bias"], "POD": s["POD"], "FAR": s["FAR"]})
    w = pd.DataFrame(rows)
    save(w, "whatif_theta_REFERENCE_ONLY.csv")
    # 만약(참고): 같은 θ 종류끼리의 ΔCSI 점추정과 부트스트랩 구간
    rows = []
    for lab in w["θ 종류"].unique():
        tb = float(w[(w["방법"] == "기준선") & (w["θ 종류"] == lab)]["θ"].iloc[0])
        ta = float(w[(w["방법"] == "모델 A(판정판)") & (w["θ 종류"] == lab)]["θ"].iloc[0])
        res, ok = BS.compare(te, "pred_A", ta, "pred_baseline", tb, C.TEST_YEAR)
        for r in res:
            rows.append({"θ 종류": lab, "θ_A": ta, "θ_기준선": tb, "블록": r["scheme"], "ΔCSI": r["delta_CSI"],
                         "CI 하한": r["ci_low"], "CI 상한": r["ci_high"], "하한>0(참고, 판정 아님)": r["pass_low_gt_0"]})
    save(pd.DataFrame(rows), "whatif_delta_REFERENCE_ONLY.csv")

    fig, ax = plt.subplots(figsize=(9, 5))
    bins = np.linspace(0, 0.16, 81)
    ax.hist(val["pred_catboost"], bins=bins, histtype="step", lw=1.5, density=True, label="2018–2023판 → 2024 (θ 선택)")
    ax.hist(te["pred_A_ref"], bins=bins, histtype="step", lw=1.5, density=True, label="2018–2023판 → 2025 (참고판)")
    ax.hist(te["pred_A"], bins=bins, histtype="step", lw=2, density=True, label="2018–2024판 → 2025 (판정)")
    ax.axvline(th["A"], color="red", ls="--", label=f"θ = {th['A']:.3f}")
    ax.axvline(C.EVENT_PPM, color="k", ls=":", label="사건 0.091")
    ax.set_xlabel("예측 오존 (ppm)")
    ax.set_ylabel("밀도")
    ax.set_xlim(0.02, 0.14)
    ax.legend()
    ax.set_title(f"[{TAG}] 모델 A 예측 분포와 θ (2024 선택 시점 vs 2025)")
    savefig(fig, "fig5_theta_transfer_distribution.png")


# ------------------------------------------------------------------ 5. 표본 크기
def sample_part(te, th, verdict):
    val = pd.read_parquet(os.path.join(C.OUT, "gate2_val2024_predictions.parquet"))
    dry = pd.read_csv(os.path.join(C.OUT, "gate2_bootstrap_dryrun_2024.csv"))
    rows = []
    for yr, d, ca, cb, res in ((2024, val, "pred_catboost", "pred_baseline", dry[dry["comparison"] == "A_vs_baseline"].to_dict("records")),
                               (2025, te, "pred_A", "pred_baseline", verdict["A_vs_baseline"])):
        ev = C.is_event(d["y"])
        for r in res:
            rows.append({"연도": yr, "평가 행": len(d), "사건 수": int(ev.sum()), "사건 비율 %": 100 * float(ev.mean()),
                         "사건 있는 날(지점 무관)": int(d[ev]["date"].nunique()), "시즌 일수": 153,
                         "7일 블록 수": int(np.ceil(153 / 7)), "블록": r["scheme"], "ΔCSI": r["delta_CSI"],
                         "CI 하한": r["ci_low"], "CI 상한": r["ci_high"], "CI 폭": r["ci_high"] - r["ci_low"],
                         "비고": "2024는 θ·모델 선택에 쓴 해(동작 시험, 낙관적)" if yr == 2024 else "판정"})
    t = pd.DataFrame(rows)
    # 재표본 ΔCSI 분포(판정과 같은 시드·코드) — 0 이하 비율
    dists = {}
    for s in ("day1", "mbb7"):
        c1, _ = BS.daily_counts(te, "pred_A", th["A"], C.TEST_YEAR)
        c0, _ = BS.daily_counts(te, "pred_baseline", th["baseline"], C.TEST_YEAR)
        r, dd = BS.delta_ci(c1, c0, s)
        assert abs(r["ci_low"] - [x for x in verdict["A_vs_baseline"] if x["scheme"] == s][0]["ci_low"]) < 1e-15
        dists[s] = dd
        t.loc[(t["연도"] == 2025) & (t["블록"] == s), "재표본 중 ΔCSI≤0 비율 %"] = 100 * float((dd <= 0).mean())
    # 날짜별 기여: 하루 단위 ΔCSI 기여가 얼마나 들쭉날쭉한가
    c1, days = BS.daily_counts(te, "pred_A", th["A"], C.TEST_YEAR)
    c0, _ = BS.daily_counts(te, "pred_baseline", th["baseline"], C.TEST_YEAR)
    dayd = pd.DataFrame({"date": days, "A_적중": c1[:, 0], "A_놓침": c1[:, 1], "A_헛경보": c1[:, 2],
                         "기준선_적중": c0[:, 0], "기준선_놓침": c0[:, 1], "기준선_헛경보": c0[:, 2]})
    save(dayd, "daily_contingency_2025.csv")
    # 점추정·구간 폭이 그대로라면 몇 시즌이면 하한이 0을 넘었을까(참고, √n 근사)
    for s in ("day1", "mbb7"):
        r = [x for x in verdict["A_vs_baseline"] if x["scheme"] == s][0]
        half = (r["ci_high"] - r["ci_low"]) / 2
        t.loc[(t["연도"] == 2025) & (t["블록"] == s), "참고: 같은 효과가 유지될 때 하한>0에 필요한 시즌 수(√n 근사)"] = (half / r["delta_CSI"]) ** 2
    save(t, "sample_size_ci.csv")

    fig, ax = plt.subplots(figsize=(9, 4.5))
    for s, col, lab in (("day1", "#3b6ea8", "1일 블록"), ("mbb7", "#d9822b", "7일 이동 블록")):
        ax.hist(dists[s], bins=60, alpha=0.5, color=col, label=f"{lab} (≤0: {100 * (dists[s] <= 0).mean():.1f}%)")
        r = [x for x in verdict["A_vs_baseline"] if x["scheme"] == s][0]
        ax.axvline(r["ci_low"], color=col, ls="--")
    ax.axvline(0, color="k", lw=1.5)
    ax.axvline(verdict["A_vs_baseline"][0]["delta_CSI"], color="green", lw=1.5, label="점추정 +0.0645")
    ax.set_xlabel("ΔCSI = CSI(모델 A) - CSI(지속성)")
    ax.set_ylabel("재표본 수 (B = 2000)")
    ax.legend()
    ax.set_title(f"[{TAG}] 2025 ΔCSI 블록 부트스트랩 분포 — 점선 = 95% 구간 하한")
    savefig(fig, "fig6_bootstrap_delta_2025.png")


# ------------------------------------------------------------------ 6. 대표 사례
def cases_part(x, day, th):
    asos = D.load_asos(C.TEST_YEAR).rename(columns={"lab": "label"})
    dd = x.assign(hb=(C.is_event(x["y"]) & C.is_forecast(x["pred_baseline"], th["baseline"])).astype(int),
                  ha=(C.is_event(x["y"]) & C.is_forecast(x["pred_A"], th["A"])).astype(int),
                  ma=(C.is_event(x["y"]) & ~C.is_forecast(x["pred_A"], th["A"])).astype(int),
                  fa=(~C.is_event(x["y"]) & C.is_forecast(x["pred_A"], th["A"])).astype(int),
                  fb=(~C.is_event(x["y"]) & C.is_forecast(x["pred_baseline"], th["baseline"])).astype(int))
    g = dd.groupby("date")[["hb", "ha", "ma", "fa", "fb"]].sum()
    picks = {
        "모델 A가 맞히고 지속성이 놓친 날": (g["ha"] - g["hb"]).idxmax(),
        "모델 A가 가장 많이 놓친 날": g["ma"].idxmax(),
        "모델 A 헛경보가 가장 많은 날(7월)": g[g.index.month == 7]["fa"].idxmax(),
        "지속성 헛경보, 모델 A는 조용했던 날": (g["fb"] - g["fa"]).idxmax(),
    }
    rows = []
    for k, d0 in picks.items():
        r = g.loc[d0]
        rows.append({"사례": k, "날짜": str(d0.date()), "모델 A 적중": int(r.ha), "모델 A 놓침": int(r.ma), "모델 A 헛경보": int(r.fa),
                     "지속성 적중": int(r.hb), "지속성 헛경보": int(r.fb),
                     **day.set_index("date").loc[d0, ["실제오존_최고", "기온_평균", "최고기온_평균", "전운량_평균", "일사_관측_평균", "풍속_평균"]].to_dict()})
    save(pd.DataFrame(rows), "case_days.csv")

    fig, axes = plt.subplots(2, 4, figsize=(20, 8), gridspec_kw={"height_ratios": [2, 1]})
    for j, (k, d0) in enumerate(picks.items()):
        s = x[x["date"] == d0].groupby("label")[["y", "pred_A", "pred_baseline"]].mean() * 1000
        nev = x[x["date"] == d0].groupby("label")["y"].apply(lambda v: int(C.is_event(v).sum()))
        ax = axes[0, j]
        ax.plot(s.index, s["y"], "k-o", label="실제(25개 구 평균)")
        ax.plot(s.index, s["pred_A"], "-s", color="#3b6ea8", label="모델 A 예측")
        ax.plot(s.index, s["pred_baseline"], "--^", color="#999999", label="지속성(D-1 같은 시각)")
        ax.axhline(th["A"] * 1000, color="#3b6ea8", ls=":", lw=1, label=f"θ_A {th['A']*1000:.0f}")
        ax.axhline(th["baseline"] * 1000, color="#999999", ls=":", lw=1, label=f"θ_지속성 {th['baseline']*1000:.0f}")
        ax.axhline(91, color="red", ls="--", lw=1, label="사건 91")
        for h, n in nev.items():
            ax.annotate(str(n), (h, s.loc[h, "y"]), textcoords="offset points", xytext=(0, 6), ha="center", fontsize=7)
        ax.set_title(f"{k}\n{d0.date()}", fontsize=10)
        ax.set_ylabel("오존 (ppb)")
        if j == 0:
            ax.legend(fontsize=7)
        w = x[x["date"] == d0].groupby("label")[["ta"]].mean().join(
            asos[asos["date"] == d0].set_index("label")[["sr", "cloud", "ws"]])
        ax2 = axes[1, j]
        ax2.plot(w.index, w["ta"], "r-o", label="기온 ℃(구 평균)")
        ax2.set_ylabel("기온 ℃")
        ax3 = ax2.twinx()
        ax3.bar(w.index - 0.2, w["sr"], 0.4, color="#f2b134", label="일사 MJ/m²")
        ax3.bar(w.index + 0.2, w["cloud"] / 10 * 3.5, 0.4, color="#9db4c0", label="전운량(0~10, 3.5배율)")
        ax3.set_ylim(0, 4)
        ax2.set_xlabel("시간 라벨")
        if j == 0:
            ax2.legend(loc="upper left", fontsize=7)
            ax3.legend(loc="upper right", fontsize=7)
    fig.suptitle(f"[{TAG}] 대표 사례 4일: 시간별 오존 곡선(숫자 = 사건 지점 수)과 날씨 (2025)", fontsize=13)
    fig.tight_layout()
    savefig(fig, "fig7_case_days.png")


def main():
    sel, verdict, dev, test, te, th = load()
    assert not verdict["A_pass"], "판정 결과와 다른 상태"
    imp = shap_part(sel, dev, te)
    x = episode_part(test, te, th)
    x, day = false_alarm_part(x, th)
    theta_part(te, th, dev)
    sample_part(te, th, verdict)
    cases_part(x, day, th)
    RES["note"] = TAG + " — 판정(모델 A 불통과)·θ·모델·하이퍼파라미터 변경 없음"
    json.dump(RES, open(os.path.join(OUT, "posthoc_summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps(RES, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
