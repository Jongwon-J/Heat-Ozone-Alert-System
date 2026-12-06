"""
Gate 2 — 2025 시험(판정) 코드. 문서 v1.1 2.2절 4·5번, 2.3절, 3.2~3.5절.

!!! 이 파일은 문서 동결 후 사용자가 지시할 때만 --open-2025로 1회 실행한다. !!!
잠금 조건(모두 충족해야 2025 파일을 연다):
  1) docs/Gate2_동결기록.txt에 '동결 상태: 동결 완료' 줄이 있다
  2) 동결 기록의 'SHA256 <해시> <경로>' 줄의 해시가 현재 파일과 모두 일치하고, gate2_freeze.targets()의 모든 대상
     (문서·코드·selection.json·일사 예측·학습표·봉인표·누수 점검 결과)이 기록에 있다
  3) output/gate2/gate2_leakcheck.csv의 모든 항목이 통과
  4) xgboost·lightgbm·catboost·holidays 설치 버전이 requirements.txt 고정값과 같다
  5) 결과 폴더 output/gate2/test2025/(와 실패 흔적 test2025.partial/)가 아직 없다(1회 실행).
     결과는 test2025.partial/에 쓰고 끝까지 성공하면 test2025/로 이름을 바꾼다.

절차(2024에서 정한 설정을 그대로 사용, 2025 결과를 본 뒤 변경 금지)
  - 기준선: D-1 같은 라벨 오존, θ = 2024 선택값
  - 모델 A(판정): 선택된 알고리즘·조합, 트리 수 = 2024 조기 종료 값, 2018–2024 전체 재학습 → 2025 예측
  - 모델 A 참고판(2.2절 5번): 같은 설정으로 2018–2023만 학습 → 2025 예측 (판정에 쓰지 않음)
  - 모델 B: 2025 일사 예측은 2018–2024로 학습한 일사 모델(2024와 같은 조합·트리 수), 학습 구간 일사 값은 기존 교차 예측값.
           모델 B 설정·트리 수·θ는 2024 선택값, 2018–2024 재학습.
  - 평가 행: 실제값과 기준선 입력이 모두 있는 행(3.2절), 세 방법 같은 행
  - 판정: ΔCSI(A−기준선) 95% CI 하한 > 0을 1일 블록·7일 이동 블록 모두에서 만족하면 통과(3.3절)
          A 통과 시에만 ΔCSI(B−A) 검사, 둘 다 하한 > 0이면 B 채택(3.4절)

--rehearsal-2024: 2025 파일을 열지 않고, 같은 코드 경로를 '시험 연도=2024, 재학습=2018–2023, 참고판=2018–2022'로
                  돌려 동작만 확인한다(θ·모델을 2024로 골랐으므로 수치는 낙관적이며 판정과 무관).
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate2_common as C
import gate2_models as M
import gate2_bootstrap as BS
import gate2_solar as S
import gate2_freeze as F

PINNED = ("xgboost", "lightgbm", "catboost", "holidays")

FREEZE = os.path.join(C.ROOT, "docs", "Gate2_동결기록.txt")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_lock(outdir):
    txt = open(FREEZE, encoding="utf-8").read()
    if not re.search(r"^동결 상태:\s*동결 완료", txt, re.M):
        sys.exit("잠금: 동결 기록에 '동결 상태: 동결 완료'가 없음 — 2025를 열 수 없습니다.")
    pairs = re.findall(r"^SHA256\s+([0-9a-f]{64})\s+(\S+)", txt, re.M)
    if not pairs:
        sys.exit("잠금: 동결 기록에 SHA256 줄이 없음")
    bad = [p for h, p in pairs if not os.path.exists(os.path.join(C.ROOT, p)) or sha256(os.path.join(C.ROOT, p)) != h]
    if bad:
        sys.exit(f"잠금: 동결 후 바뀐 파일 {bad}")
    missing = sorted(set(F.targets()) - {p for _, p in pairs})
    if missing:
        sys.exit(f"잠금: 동결 기록에 해시가 없는 대상 {missing}")
    vbad = version_mismatch()
    if vbad:
        sys.exit(f"잠금: 패키지 버전이 requirements.txt 고정값과 다름 {vbad}")
    lk = pd.read_csv(os.path.join(C.OUT, "gate2_leakcheck.csv"))
    if not lk["pass"].all():
        sys.exit(f"잠금: 누수 점검 미통과 {lk.loc[~lk['pass'], 'item'].tolist()}")
    if os.path.exists(outdir):
        sys.exit(f"잠금: {outdir}가 이미 있음 — 시험은 1회만 실행합니다.")


def package_versions():
    import importlib.metadata as md
    return {k: md.version(k) for k in ("pandas", "numpy") + PINNED}


def version_mismatch():
    req = open(os.path.join(C.ROOT, "requirements.txt"), encoding="utf-8").read()
    pins = dict(re.findall(r"^([A-Za-z0-9_-]+)==([0-9.]+)", req, re.M))
    have = package_versions()
    return {k: (have[k], pins.get(k)) for k in PINNED if have[k] != pins.get(k)}


def fit_predict(algo, params, n_trees, tr, te, features, cats):
    m, _, _ = M.fit(algo, params, M.prepare_X(tr, features, algo, cats), tr["y"], n_trees=n_trees)
    return M.predict(algo, m, M.prepare_X(te, features, algo, cats))


def run(dev, test, test_year, final_years, ref_years, outdir, label):
    final_dir = outdir
    outdir = outdir + ".partial"              # 실행 중에는 임시 폴더, 모두 끝나면 이름을 바꾼다
    if os.path.exists(outdir):
        sys.exit(f"{outdir}가 남아 있음 — 이전 실행이 중간에 실패한 흔적. 사유를 동결 기록 '개봉 후 변경'에 적은 뒤 지우고 다시 실행")
    os.makedirs(outdir)
    with open(os.path.join(C.OUT, "gate2_selection.json"), encoding="utf-8") as f:
        sel = json.load(f)
    algo = sel["model_A"]["algo"]
    ca, mb, si = sel["candidates"][algo], sel["model_B"], sel["solar_model"]
    th = {"baseline": sel["baseline"]["theta"], "A": ca["theta"], "A_ref": ca["theta"], "B": mb["theta"]}
    cats = sorted(dev["station"].unique().tolist())
    assert set(test["station"].unique()) == set(cats), "시험 연도 지점 목록이 학습 지점과 다름"

    # 평가 행(3.2절)
    common = test["y"].notna() & test[C.BASELINE_COL].notna()
    te = test[common].copy()
    excl = {"grid_rows": int(len(test)), "eval_rows": int(common.sum()), "excluded": int((~common).sum()),
            "excluded_pct": round(100 * float((~common).mean()), 2)}

    tr_final = dev[dev["year"].isin(final_years) & dev["y"].notna()]
    tr_ref = dev[dev["year"].isin(ref_years) & dev["y"].notna()]
    out = te[["station", "date", "label", "y", C.BASELINE_COL]].copy()
    out["pred_baseline"] = te[C.BASELINE_COL].to_numpy()
    out["pred_A"] = fit_predict(algo, ca["params"], ca["n_trees"], tr_final, te, C.FEATURES_A, cats)
    out["pred_A_ref"] = fit_predict(algo, ca["params"], ca["n_trees"], tr_ref, te, C.FEATURES_A, cats)

    # 모델 B: 학습 구간 일사 = 기존 교차 예측값, 시험 연도 일사 = final_years로 학습한 일사 모델
    sol_dev = pd.read_parquet(C.SOLAR_DEV)
    st_tr = S.solar_table(dev[dev["year"].isin(final_years)])
    st_te = S.solar_table(test)
    ok = st_tr["sr_obs"].notna()
    sm, _, _ = M.fit(si["algo"], si["params"], M.prepare_X(st_tr[ok], C.SOLAR_MODEL_FEATURES, si["algo"], None),
                     st_tr.loc[ok, "sr_obs"], n_trees=si["n_trees"])
    st_te["solar_pred"] = M.predict(si["algo"], sm, M.prepare_X(st_te, C.SOLAR_MODEL_FEATURES, si["algo"], None))
    trB = tr_final.merge(sol_dev[["date", "label", "solar_pred"]], on=["date", "label"], how="left")
    teB = te.merge(st_te[["date", "label", "solar_pred"]], on=["date", "label"], how="left")
    assert trB["solar_pred"].notna().all() and teB["solar_pred"].notna().all()
    assert (teB[["station", "date", "label"]].to_numpy() == te[["station", "date", "label"]].to_numpy()).all()
    out["pred_B"] = fit_predict(algo, mb["params"], mb["n_trees"], trB, teB, C.FEATURES_B, cats)

    # 점수(3.1·3.5절)
    sc = pd.DataFrame([{"method": k, **C.scores(out["y"], out[f"pred_{k}"], th[k]), "RMSE": C.rmse(out["y"], out[f"pred_{k}"])}
                       for k in ("baseline", "A", "B", "A_ref")])
    # 판정(3.3·3.4절)
    resA, passA = BS.compare(out, "pred_A", th["A"], "pred_baseline", th["baseline"], test_year)
    verdict = {"label": label, "test_year": test_year, "final_train_years": final_years, "ref_train_years": ref_years,
               "eval_rows": excl, "event_rate_%": 100 * float(C.is_event(out["y"]).mean()),
               "A_vs_baseline": resA, "A_pass": passA}
    if passA:
        resB, passB = BS.compare(out, "pred_B", th["B"], "pred_A", th["A"], test_year)
        verdict.update(B_vs_A=resB, B_adopted=passB)
    else:
        resB, _ = BS.compare(out, "pred_B", th["B"], "pred_A", th["A"], test_year)
        verdict.update(B_vs_A_reference_only=resB, B_adopted=False)

    out["month"] = out["date"].dt.month
    for by in ("month", "label", "station"):
        rows = []
        for key, d in out.groupby(by):
            for k in ("baseline", "A", "B"):
                rows.append({by: key, "method": k, **C.scores(d["y"], d[f"pred_{k}"], th[k])})
        pd.DataFrame(rows).to_csv(os.path.join(outdir, f"by_{by}.csv"), index=False, encoding="utf-8-sig")
    sc.to_csv(os.path.join(outdir, "scores.csv"), index=False, encoding="utf-8-sig")
    out.to_parquet(os.path.join(outdir, "predictions.parquet"))
    verdict["run_at"] = dt.datetime.now().isoformat(timespec="seconds")
    verdict["sha256"] = {f: sha256(os.path.join(C.ROOT, f)) for f in F.targets()}
    verdict["package_versions"] = package_versions()
    with open(os.path.join(outdir, "verdict.json"), "w", encoding="utf-8") as f:
        json.dump(verdict, f, ensure_ascii=False, indent=2, default=float)
    os.rename(outdir, final_dir)
    print(sc.round(4).to_string(index=False))
    print(json.dumps({k: verdict[k] for k in ("A_vs_baseline", "A_pass", "B_adopted")}, ensure_ascii=False, indent=1, default=float))
    return verdict


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--open-2025", action="store_true", help="동결 후 사용자 지시가 있을 때만")
    g.add_argument("--rehearsal-2024", action="store_true", help="2025를 열지 않고 2024로 코드 경로만 시험")
    a = ap.parse_args()
    dev = pd.read_parquet(C.TABLE_DEV)
    if a.rehearsal_2024:
        outdir = os.path.join(C.OUT, "rehearsal_2024")
        import shutil
        for d in (outdir, outdir + ".partial"):
            if os.path.exists(d):
                shutil.rmtree(d)
        test = dev[dev["year"] == C.VAL_YEAR].copy()
        run(dev[dev["year"] < C.VAL_YEAR], test, C.VAL_YEAR, C.TRAIN_YEARS, C.TRAIN_YEARS[:-1], outdir,
            "리허설(2024, 판정 아님)")
        return
    outdir = os.path.join(C.OUT, "test2025")
    check_lock(outdir)
    if os.path.exists(outdir + ".partial"):
        sys.exit("잠금: test2025.partial이 남아 있음 — 이전 실행 실패 흔적")
    test = pd.read_parquet(C.TABLE_TEST)
    assert set(test["year"].unique()) == {C.TEST_YEAR}
    run(dev, test, C.TEST_YEAR, C.TRAIN_YEARS + [C.VAL_YEAR], C.TRAIN_YEARS, outdir, "2025 시험(판정)")


if __name__ == "__main__":
    main()
