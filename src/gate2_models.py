"""
Gate 2 모델 학습 공용 함수: XGBoost·LightGBM·CatBoost 회귀 (문서 v1.1 2.2절).

- 조기 종료: 검증 RMSE 기준, 최대 2000, 인내 100, 시드 42
- 고정 트리 수 학습: 2.2절 4번(2018–2024 재학습)과 2.3절 일사 모델에서 사용
- 지점 ID(station)는 세 라이브러리 모두 범주형으로 넣는다(XGBoost enable_categorical, LightGBM pandas category,
  CatBoost cat_features). 결측은 대체하지 않고 각 라이브러리의 결측 처리에 맡긴다(대체·스케일링 기준값 없음).
- LightGBM의 subsample(bagging_fraction)은 subsample_freq > 0일 때만 작동하므로 subsample_freq=1로 둔다.
"""
import numpy as np
import pandas as pd

import gate2_common as C

STATION_CATS = None   # 학습표에서 정해 넣는다 (prepare_X 첫 호출 시)


def prepare_X(df, features, algo, station_cats):
    X = df[features].copy()
    if "station" in features:
        if algo == "catboost":
            X["station"] = X["station"].astype(int).astype(str)
        else:
            X["station"] = pd.Categorical(X["station"].astype(int), categories=station_cats)
    return X


def _make(algo, params, n_estimators, early):
    if algo == "xgboost":
        import xgboost as xgb
        return xgb.XGBRegressor(n_estimators=n_estimators, random_state=C.SEED, tree_method="hist",
                                enable_categorical=True, eval_metric="rmse",
                                early_stopping_rounds=C.PATIENCE if early else None, **params)
    if algo == "lightgbm":
        import lightgbm as lgb
        return lgb.LGBMRegressor(n_estimators=n_estimators, random_state=C.SEED, subsample_freq=1,
                                 metric="rmse", verbose=-1, deterministic=True, force_col_wise=True, **params)
    if algo == "catboost":
        from catboost import CatBoostRegressor
        kw = dict(od_type="Iter", od_wait=C.PATIENCE, use_best_model=True) if early else dict(use_best_model=False)
        return CatBoostRegressor(iterations=n_estimators, loss_function="RMSE", eval_metric="RMSE",
                                 random_seed=C.SEED, verbose=False, allow_writing_files=False, **kw, **params)
    raise ValueError(algo)


def fit(algo, params, Xtr, ytr, Xva=None, yva=None, n_trees=None, record_curve=False):
    """n_trees=None → (Xva, yva)로 조기 종료. n_trees 지정 → 그 수만큼 학습(검증은 곡선 기록용일 뿐 학습에 영향 없음).
    반환: (model, n_used, curve 또는 None)"""
    early = n_trees is None
    n = C.MAX_TREES if early else int(n_trees)
    m = _make(algo, params, n, early)
    has_val = Xva is not None
    if algo == "xgboost":
        m.fit(Xtr, ytr, eval_set=[(Xva, yva)] if has_val else None, verbose=False)
        n_used = m.best_iteration + 1 if early else n
        curve = np.array(m.evals_result()["validation_0"]["rmse"]) if (record_curve and has_val) else None
    elif algo == "lightgbm":
        import lightgbm as lgb
        cbs = [lgb.early_stopping(C.PATIENCE, first_metric_only=True, verbose=False)] if early else []
        m.fit(Xtr, ytr, eval_X=(Xva,) if has_val else None, eval_y=(yva,) if has_val else None, callbacks=cbs)
        n_used = m.best_iteration_ if early else n
        curve = np.array(m.evals_result_["valid_0"]["rmse"]) if (record_curve and has_val) else None
    else:
        cat = [c for c in Xtr.columns if c in C.CAT_FEATURES]
        m.fit(Xtr, ytr, cat_features=cat, eval_set=(Xva, yva) if has_val else None)
        n_used = m.get_best_iteration() + 1 if early else n
        curve = np.array(m.get_evals_result()["validation"]["RMSE"]) if (record_curve and has_val) else None
    return m, int(n_used), curve


def predict(algo, model, X):
    """조기 종료 모델은 최적 반복까지만 사용 (XGBoost: best_iteration 자동, LightGBM: best_iteration_ 자동,
    CatBoost: use_best_model로 이미 잘림)."""
    return np.asarray(model.predict(X), dtype=float)


def patience_best(curve, patience=C.PATIENCE):
    """곡선에 조기 종료(인내 patience) 규칙을 그대로 적용해 최적 트리 수(1부터)를 돌려준다."""
    best, best_i = np.inf, -1
    for i, v in enumerate(curve):
        if v < best:
            best, best_i = v, i
        elif i - best_i >= patience:
            break
    return best_i + 1, float(best)
