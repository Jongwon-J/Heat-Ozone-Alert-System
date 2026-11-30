"""
검토 C: gate3_access.py 거리 계산 점검.
 C1 좌표계·노드 id↔좌표 대응   C2 격자   C3 근무 가능 칸(자동차전용도로 제외)   C4 최대 연결 덩어리
 C5 가상 출발점·중복 합산      C6 networkx 독립 검증(300칸) + 하한 검사(전 칸)   C7 10분 내 쉼터 수(50칸)
 C8 차도망 방향(진단)          C9 보행망에서 motorroad=yes 간선 제외(진단)
출력: output/review/C_distance_review.txt, output/review/C6_networkx_300_review.csv, output/review/C7_count50_review.csv,
      output/review/C4_unconnected_by_gu_review.csv
"""
import os, sys, time
import numpy as np, pandas as pd, geopandas as gpd, networkx as nx
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra, connected_components
from scipy.spatial import cKDTree
from scipy.stats import spearmanr
from shapely import STRtree, points

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate3_access as g0
import gate3_access_v2 as g2
from review_gate3_common import OSMD, SH, REV, OUT, SEED, seoul_gu_from_geojson

L, T0 = [], time.time()


def say(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); L.append(s)


def top5(s):
    return set(s.sort_values(ascending=False).index[:5])


def main():
    pd.set_option("display.width", 250)
    gu = gpd.read_parquet(os.path.join(OSMD, "seoul_gu.parquet"))
    sh = pd.read_csv(os.path.join(SH, "shelters_base.csv"))
    shb = sh[sh["set_base"]]
    cells_v0 = pd.read_parquet(os.path.join(REV, "grid_cells_review.parquet"))        # 원본 코드 재실행 결과
    cells_fx = pd.read_parquet(os.path.join(REV, "grid_cells_v2code_review.parquet"))  # 그래프 수정만(같은 쉼터)

    # ---------------- C1 ----------------
    say("## C1 좌표계")
    say("seoul_gu CRS:", gu.crs.to_epsg(), "| 노드·간선 CRS:", gpd.read_parquet(os.path.join(OSMD, "seoul_walk_nodes.parquet")).crs.to_epsg())
    n = gpd.read_parquet(os.path.join(OSMD, "seoul_walk_nodes.parquet"))
    e = gpd.read_parquet(os.path.join(OSMD, "seoul_walk_edges.parquet"))
    say("노드 id 중복:", int(n["id"].duplicated().sum()), "| 간선 u·v가 노드표에 없는 행:", int((~e["u"].isin(n["id"]) | ~e["v"].isin(n["id"])).sum()))
    pos = pd.Series(range(len(n)), index=n["id"])
    nx_, ny_ = n.geometry.x.to_numpy(), n.geometry.y.to_numpy()
    sub = e.sample(20000, random_state=SEED)
    st = np.array([g.coords[0] for g in sub.geometry]); en = np.array([g.coords[-1] for g in sub.geometry])
    iu, iv = pos[sub["u"]].to_numpy(), pos[sub["v"]].to_numpy()
    du = np.hypot(st[:, 0] - nx_[iu], st[:, 1] - ny_[iu]); dv = np.hypot(en[:, 0] - nx_[iv], en[:, 1] - ny_[iv])
    say(f"간선 2만 개 표본: 시작점↔u 노드 최대 {du.max():.3f}m, 끝점↔v 노드 최대 {dv.max():.3f}m (id↔좌표 대응 확인)")
    r = (e["length"] / e.geometry.length)
    say(f"OSM length / EPSG:5186 기하 길이: 중앙값 {r.median():.4f}, 0.1~99.9% {r.quantile(.001):.4f}~{r.quantile(.999):.4f} (단위 m 확인)")
    say(f"노드 x 범위 {nx_.min():.0f}~{nx_.max():.0f}, y 범위 {ny_.min():.0f}~{ny_.max():.0f} (x=동향, y=북향)")

    # ---------------- C2 ----------------
    say("\n## C2 격자")
    grid = g0.build_grid(gu)
    say("격자 칸:", len(grid), "| 좌표 중복:", int(grid.duplicated(["x", "y"]).sum()))
    say("격자 좌표가 100m 칸 중심(…50)인가:", bool(((grid["x"] % 100) == 50).all() and ((grid["y"] % 100) == 50).all()))
    gi = seoul_gu_from_geojson()
    pts = points(grid["x"].to_numpy(), grid["y"].to_numpy())
    tr = STRtree(gi.geometry.values)
    pi, gi_idx = tr.query(pts, predicate="within")
    asg = pd.Series(gi["gu"].to_numpy()[gi_idx], index=pi)
    say("geojson에서 다시 만든 구 경계로 배정: 칸별 구 수 최대", int(asg.index.value_counts().max()),
        "| 배정 불일치:", int((asg.reindex(range(len(grid))).to_numpy() != grid["gu"].to_numpy()).sum()))
    xmin, ymin, xmax, ymax = gu.total_bounds
    xs = np.arange(np.floor(xmin / 100) * 100 + 50, xmax, 100); ys = np.arange(np.floor(ymin / 100) * 100 + 50, ymax, 100)
    X, Y = np.meshgrid(xs, ys)
    allp = points(X.ravel(), Y.ravel())
    un = gu.union_all()
    inU = STRtree([un]).query(allp, predicate="within")[0]
    say("서울 합집합 안 칸 중심:", len(inU), "→ 구에 배정 안 된 칸(구 경계 틈):", len(inU) - len(grid))
    say("서울 밖 칸:", int((~np.isin(np.arange(len(allp)), inU)).sum()) - (len(allp) - len(inU)), "(격자 안에서 0이어야 함)")

    # ---------------- C3 ----------------
    say("\n## C3 근무 가능 칸")
    de = gpd.read_parquet(os.path.join(OSMD, "seoul_drive_edges.parquet"))
    say("차도 highway 값 형식:", de["highway"].map(lambda v: type(v).__name__).value_counts().to_dict(),
        "| 리스트·괄호 문자열:", int(de["highway"].astype(str).str.contains(r"[\[,]").sum()))
    say("motorroad 값:", de["motorroad"].astype(str).value_counts().to_dict())
    hw = de["highway"].astype(str)
    is_mw = hw.str.strip().str.lower().isin(["motorway", "motorway_link"])
    is_mr = de["motorroad"].astype(str).str.strip().str.lower().eq("yes")
    say(f"자동차전용 간선: motorway/link {int(is_mw.sum())}, motorroad=yes {int(is_mr.sum())}, 합집합 {int((is_mw | is_mr).sum())} / {len(de)}")
    say("원본 코드 제외 조건과 대소문자·공백 무시 조건의 차이:", int(((hw.isin(['motorway', 'motorway_link'])) != is_mw).sum()))
    keep = de[~(is_mw | is_mr)]
    w50 = g0.workable(grid, 50); w100 = g0.workable(grid, 100)
    # 독립 계산: 가장 가까운 일반 차도까지 거리
    t2 = STRtree(keep.geometry.values)
    _, dist = t2.query_nearest(points(grid["x"].to_numpy(), grid["y"].to_numpy()), return_distance=True, all_matches=False)
    dmin = np.full(len(grid), np.inf)
    dmin[_[0]] = dist
    say(f"근무 칸 50m: 원본 함수 {int(w50.sum())}, 독립(최근접 거리≤50) {int((dmin <= 50).sum())}, 불일치 {int((w50 != (dmin <= 50)).sum())}")
    say(f"근무 칸 100m: 원본 함수 {int(w100.sum())}, 독립 {int((dmin <= 100).sum())}, 불일치 {int((w100 != (dmin <= 100)).sum())}")
    t3 = STRtree(de.geometry.values)
    allw = np.zeros(len(grid), bool); allw[np.unique(t3.query(points(grid['x'].to_numpy(), grid['y'].to_numpy()), predicate='dwithin', distance=50)[0])] = True
    rm = allw & ~w50
    say(f"자동차전용도로만 50m 안에 있어 빠진 칸: {int(rm.sum())} (제외가 실제로 동작함). 구별 상위:",
        pd.Series(grid.loc[rm, 'gu']).value_counts().head(6).to_dict())

    # ---------------- C4 ----------------
    say("\n## C4 최대 연결 덩어리")
    ids = n["id"].to_numpy()
    u = pos[e["u"]].to_numpy(); v = pos[e["v"]].to_numpy()
    G = coo_matrix((np.ones(len(u)), (u, v)), shape=(len(n), len(n)))
    ncomp, lab = connected_components(G, directed=False)
    big = np.bincount(lab).argmax(); keepn = lab == big
    sizes = np.sort(np.bincount(lab))[::-1]
    say(f"보행망 덩어리 {ncomp:,}개, 최대 {keepn.sum():,}/{len(keepn):,} ({keepn.mean()*100:.2f}%), 버린 노드 {(~keepn).sum():,} ({(~keepn).mean()*100:.2f}%), 2·3번째 덩어리 {sizes[1]:,}·{sizes[2]:,}")
    c = grid[w50].reset_index(drop=True)
    cxy = c[["x", "y"]].to_numpy()
    d_all, i_all = cKDTree(np.c_[nx_, ny_]).query(cxy)
    d_big, _ = cKDTree(np.c_[nx_, ny_][keepn]).query(cxy)
    unc = d_big > 50
    by_prune = unc & (d_all <= 50)
    moved = (~unc) & (~keepn[i_all])
    tab = pd.DataFrame({"gu": c["gu"], "근무칸": 1, "연결안됨": unc, "덩어리제거때문": by_prune, "작은덩어리대신먼본망노드": moved}).groupby("gu").sum()
    tab["연결안됨비율%"] = (tab["연결안됨"] / tab["근무칸"] * 100).round(1)
    tab = tab.sort_values("연결안됨비율%", ascending=False)
    tab.to_csv(os.path.join(REV, "C4_unconnected_by_gu_review.csv"), encoding="utf-8-sig")
    say(f"연결 안 된 칸 {int(unc.sum())} / {len(c)} ({unc.mean()*100:.2f}%), 그중 덩어리 제거 때문 {int(by_prune.sum())}, 원래 보행망 50m 밖 {int((d_all > 50).sum())}")
    say(tab.head(8).to_string())
    say(f"구별 연결 안 된 칸 비율 범위 {tab['연결안됨비율%'].min()}~{tab['연결안됨비율%'].max()}%, 5% 넘는 구 {int((tab['연결안됨비율%'] > 5).sum())}곳")
    rho = spearmanr(tab["연결안됨비율%"], pd.read_csv(os.path.join(OUT, "gate3_access_by_gu.csv"), index_col=0).reindex(tab.index)["평균거리m"]).statistic
    say(f"구별 연결 안 된 칸 비율 vs 평균거리 스피어만 ρ = {rho:.3f}")

    # ---------------- C5 ----------------
    say("\n## C5 가상 출발점·다익스트라")
    wu, wv, ww, wxy = g0.load_graph("walk")
    S = len(wxy)
    sd, sn = cKDTree(wxy).query(shb[["x", "y"]].to_numpy())
    say(f"쉼터 연결 거리(기준 {len(shb)}곳): 중앙값 {np.median(sd):.1f}m, 최대 {sd.max():.1f}m, 50m 초과 {int((sd > 50).sum())}곳 (쉼터 쪽 50m 제한은 규칙에 없음)")
    Gs = coo_matrix((np.r_[ww, ww, sd], (np.r_[wu, wv, np.full(len(sn), S)], np.r_[wv, wu, sn])), shape=(S + 1, S + 1)).tocsr()
    vc = pd.Series(sn).value_counts()
    multi = vc[vc > 1]
    row = Gs.getrow(S).toarray().ravel()
    mins = pd.Series(sd).groupby(sn).min()
    over = row[mins.index.to_numpy()] - mins.to_numpy()
    say(f"같은 보행망 노드에 붙은 쉼터 2곳 이상: {len(multi)}개 노드({int(multi.sum())}곳). tocsr() 뒤 가상 간선 = 연결 거리 합 → "
        f"최솟값보다 길어진 노드 {int((over > 1e-9).sum())}개, 늘어난 길이 최대 {over.max():.1f}m")
    pr = pd.DataFrame({"a": np.minimum(wu, wv), "b": np.maximum(wu, wv), "w": ww})
    grp = pr.groupby(["a", "b"])["w"].agg(["size", "min", "sum"])
    dupe = grp[grp["size"] > 1]
    say(f"같은 두 노드를 잇는 간선이 2개 이상인 쌍(본망): {len(dupe)}쌍 → 합산으로 늘어난 길이 중앙값 {(dupe['sum'] - dupe['min']).median():.1f}m, 최대 {(dupe['sum'] - dupe['min']).max():.1f}m")
    say("칸 쪽: 거리 = td(칸 연결) + dist[tn], dist는 가상 출발점→쉼터 연결(sd)→망 거리 → 양쪽 연결 거리 모두 더해짐 (코드 66행). 무방향: 간선을 (u,v),(v,u) 양쪽으로 넣음 (61~63행)")
    a0 = cells_v0.loc[cells_v0["work50"], "dist_base"]; a1 = cells_fx.loc[cells_fx["work50"], "dist_base"]
    df = (a0 - a1).dropna()
    say(f"합산 버그 영향(같은 쉼터 1,052곳): 거리가 바뀐 칸 {int((df.abs() > 1e-6).sum())} / {len(df)}, 차이 중앙값(바뀐 칸) {df[df.abs()>1e-6].median():.1f}m, 최대 {df.max():.1f}m, 음수(수정 후 더 길어짐) {int((df < -1e-6).sum())}")

    # ---------------- C6 ----------------
    say("\n## C6 networkx 독립 검증")
    t = time.time()
    # 원본 간선을 그대로 읽어 networkx 무방향 그래프로 (같은 쌍은 최솟값), 최대 연결 덩어리도 networkx로 다시 구함
    NG = nx.Graph()
    ed = pd.DataFrame({"u": e["u"].to_numpy(), "v": e["v"].to_numpy(), "w": e["length"].astype(float).to_numpy()})
    ed["a"] = np.minimum(ed.u, ed.v); ed["b"] = np.maximum(ed.u, ed.v)
    ed = ed.groupby(["a", "b"], as_index=False)["w"].min()
    NG.add_weighted_edges_from(ed[["a", "b", "w"]].itertuples(index=False, name=None))
    comp = max(nx.connected_components(NG), key=len)
    NG = NG.subgraph(comp).copy()
    say(f"networkx 그래프: 최대 덩어리 노드 {NG.number_of_nodes():,}, 간선 {NG.number_of_edges():,} (scipy 본망 노드 {len(wxy):,}) ({time.time()-t:.0f}s)")
    cid = np.fromiter(NG.nodes, dtype=np.int64)
    cx = pd.Series(nx_, index=ids)[cid].to_numpy(); cy = pd.Series(ny_, index=ids)[cid].to_numpy()

    def snap_brute(P):
        out_d, out_i = np.empty(len(P)), np.empty(len(P), dtype=np.int64)
        for k in range(0, len(P), 25):
            p = P[k:k + 25]
            D = (cx[None, :] - p[:, :1]) ** 2 + (cy[None, :] - p[:, 1:2]) ** 2
            j = D.argmin(axis=1); out_i[k:k + 25] = cid[j]; out_d[k:k + 25] = np.sqrt(D[np.arange(len(p)), j])
        return out_d, out_i

    ssd, ssn = snap_brute(shb[["x", "y"]].to_numpy())
    best_sd = pd.Series(ssd).groupby(ssn).min()          # 노드별 가장 가까운 쉼터 연결 거리
    rng = np.random.default_rng(SEED)
    cc = cells_v0[cells_v0["work50"] & cells_v0["dist_base"].notna()]
    pick = cc.iloc[np.sort(rng.choice(len(cc), 300, replace=False))]
    ctd, ctn = snap_brute(pick[["x", "y"]].to_numpy())
    say(f"칸 연결 거리: scipy KD-tree와 brute-force 최근접 일치 여부 → 최대 차 {np.abs(ctd - cKDTree(wxy).query(pick[['x','y']].to_numpy())[0]).max():.2e}m")
    res = []
    for k in range(len(pick)):
        code = float(pick["dist_base"].iloc[k]); fx = float(cells_fx.loc[pick.index[k], "dist_base"])
        cut = code + 600
        Ld = nx.single_source_dijkstra_path_length(NG, int(ctn[k]), cutoff=cut)
        nodes = np.fromiter((x for x in best_sd.index if x in Ld), dtype=np.int64)
        val = ctd[k] + min((Ld[x] + best_sd[x] for x in nodes), default=np.inf)
        if not np.isfinite(val):
            Ld = nx.single_source_dijkstra_path_length(NG, int(ctn[k]))
            val = ctd[k] + min(Ld[x] + best_sd[x] for x in best_sd.index if x in Ld)
        res.append({"x": pick["x"].iloc[k], "y": pick["y"].iloc[k], "gu": pick["gu"].iloc[k], "원본코드m": code, "그래프수정m": fx, "networkx_m": val})
    R = pd.DataFrame(res)
    R["원본-nx"] = R["원본코드m"] - R["networkx_m"]; R["수정-nx"] = R["그래프수정m"] - R["networkx_m"]
    R.to_csv(os.path.join(REV, "C6_networkx_300_review.csv"), index=False, encoding="utf-8-sig")
    q = lambda s: f"평균 {s.mean():.3f}, 중앙값 {s.median():.3f}, 최소 {s.min():.3f}, 최대 {s.max():.3f}, |차|>0.01m {int((s.abs() > 0.01).sum())}칸, >1m {int((s.abs() > 1).sum())}칸"
    say("300칸 (시드 %d): 원본 코드 − networkx: %s" % (SEED, q(R["원본-nx"])))
    say("300칸: 그래프 수정본 − networkx: " + q(R["수정-nx"]))
    say(f"  ({time.time()-t:.0f}s)")
    # 하한 검사 (전 칸)
    cv = cells_v0[cells_v0["work50"]].copy()
    dl, di = cKDTree(shb[["x", "y"]].to_numpy()).query(cv[["x", "y"]].to_numpy())
    td_all, _ = cKDTree(wxy).query(cv[["x", "y"]].to_numpy())
    sdn = sd[di]
    ok = cv["dist_base"].notna().to_numpy()
    dd = cv["dist_base"].to_numpy()
    say(f"하한 검사 (연결된 칸 {ok.sum()}): 보행거리 ≥ 직선거리 − (칸 연결 + 쉼터 연결) 위반 {int((dd[ok] < dl[ok] - (td_all[ok] + sdn[ok]) - 1e-6).sum())}칸")
    say(f"  더 강한 조건 보행거리 ≥ 직선거리×0.997 (삼각부등식, OSM 길이/투영 길이 0.9976 반영) 위반 {int((dd[ok] < dl[ok] * 0.997).sum())}칸, "
        f"보행/직선 비 중앙값 {np.median(dd[ok] / np.maximum(dl[ok], 1)):.2f}")

    # ---------------- C7 ----------------
    say("\n## C7 10분 안 쉼터 수 (50칸)")
    pick50 = pick.iloc[np.sort(rng.choice(len(pick), 50, replace=False))]
    cnt0 = g0.count_within(wu, wv, ww, wxy, shb[["x", "y"]].to_numpy(), pick50[["x", "y"]].to_numpy())
    g2.FIX = True
    cnt1 = g2.count_within(wu, wv, ww, wxy, shb[["x", "y"]].to_numpy(), pick50[["x", "y"]].to_numpy())
    ctd50, ctn50 = snap_brute(pick50[["x", "y"]].to_numpy())
    cnx = []
    for k in range(len(pick50)):
        Ld = nx.single_source_dijkstra_path_length(NG, int(ctn50[k]), cutoff=g0.BANDS[10])
        cnx.append(int(sum(1 for a, b in zip(ssn, ssd) if a in Ld and ctd50[k] + Ld[a] + b <= g0.BANDS[10])))
    C7 = pd.DataFrame({"x": pick50["x"].to_numpy(), "y": pick50["y"].to_numpy(), "원본코드": cnt0, "그래프수정": cnt1, "networkx": cnx})
    C7.to_csv(os.path.join(REV, "C7_count50_review.csv"), index=False, encoding="utf-8-sig")
    say(f"원본 코드 = networkx {int((C7['원본코드'] == C7['networkx']).sum())}/50, 그래프 수정 = networkx {int((C7['그래프수정'] == C7['networkx']).sum())}/50, "
        f"원본−nx 범위 {int((C7['원본코드'] - C7['networkx']).min())}~{int((C7['원본코드'] - C7['networkx']).max())}")
    if (C7["원본코드"] != C7["networkx"]).any():
        say(C7[C7["원본코드"] != C7["networkx"]].to_string())

    # ---------------- C8 ----------------
    say("\n## C8 차도망 방향 (진단)")
    dn = gpd.read_parquet(os.path.join(OSMD, "seoul_drive_nodes.parquet"))
    dpos = pd.Series(range(len(dn)), index=dn["id"])
    du_, dv_ = dpos[de["u"]].to_numpy(), dpos[de["v"]].to_numpy(); dw = de["length"].astype(float).to_numpy()
    ow = de["oneway"].astype(str).str.lower()
    fwd = ~ow.eq("-1").to_numpy(); bwd = ~ow.isin(["yes", "true", "1"]).to_numpy()
    dxy = np.c_[dn.geometry.x.to_numpy(), dn.geometry.y.to_numpy()]
    _, dlab = connected_components(coo_matrix((np.ones(len(du_)), (du_, dv_)), shape=(len(dn), len(dn))), directed=False)
    kb = dlab == np.bincount(dlab).argmax()
    newi = -np.ones(len(dn), dtype=np.int64); newi[kb] = np.arange(kb.sum())
    okk = kb[du_] & kb[dv_]
    # 노동자는 칸 → 쉼터로 이동: 방향 그래프를 뒤집어(쉼터에서 거꾸로) 다중 출발점 다익스트라
    rr = np.r_[newi[dv_][okk & fwd], newi[du_][okk & bwd]]; cc_ = np.r_[newi[du_][okk & fwd], newi[dv_][okk & bwd]]; ww_ = np.r_[dw[okk & fwd], dw[okk & bwd]]
    xyk = dxy[kb]; N = len(xyk)
    sdd, snn = cKDTree(xyk).query(shb[["x", "y"]].to_numpy())
    tdd, tnn = cKDTree(xyk).query(c[["x", "y"]].to_numpy())
    df_ = pd.DataFrame({"r": np.r_[rr, np.full(len(snn), N)], "c": np.r_[cc_, snn], "w": np.r_[ww_, sdd]}).groupby(["r", "c"])["w"].min().reset_index()
    GR = coo_matrix((df_.w, (df_.r, df_.c)), shape=(N + 1, N + 1)).tocsr()
    dist = dijkstra(GR, directed=True, indices=N)
    ddir = tdd + dist[tnn]
    conn = tdd <= 50
    fin = np.isfinite(ddir)
    say(f"방향 그래프: 차도 연결된 칸 {int(conn.sum())}, 그중 쉼터에 닿지 못하는 칸(일방통행 막힘) {int((conn & ~fin).sum())}")
    gdir = pd.DataFrame({"gu": c["gu"], "d": ddir})[conn & fin].groupby("gu")["d"].mean()
    base = pd.read_csv(os.path.join(OUT, "gate3_access_by_gu.csv"), index_col=0)
    g2u = base["차도거리m(G2)"]
    say(f"G2 방향 있음 vs 양방향: 구 평균 차이 평균 {(gdir - g2u).mean():+.1f}m, 최대 {(gdir - g2u).abs().max():.1f}m")
    say(f"방향 있는 G2 상위 5: {sorted(top5(gdir))}, 본값 상위5와 겹침 {len(top5(gdir) & top5(base['평균거리m']))}/5, ρ(본값) {spearmanr(base['평균거리m'], gdir.reindex(base.index)).statistic:.3f}")
    pd.DataFrame({"G2_양방향": g2u, "G2_방향": gdir.reindex(base.index)}).to_csv(os.path.join(REV, "C8_drive_directed_review.csv"), encoding="utf-8-sig")

    # ---------------- C9 ----------------
    say("\n## C9 보행망 motorroad=yes 간선 (진단)")
    mr = e["motorroad"].astype(str).str.lower().eq("yes")
    say(f"보행망 간선 중 motorroad=yes {int(mr.sum())}개 (highway: {e.loc[mr, 'highway'].value_counts().head(5).to_dict()})")
    e2 = e[~mr]
    u2 = pos[e2["u"]].to_numpy(); v2 = pos[e2["v"]].to_numpy(); w2 = e2["length"].astype(float).to_numpy()
    _, lab2 = connected_components(coo_matrix((np.ones(len(u2)), (u2, v2)), shape=(len(n), len(n))), directed=False)
    k2 = lab2 == np.bincount(lab2).argmax(); ni = -np.ones(len(n), dtype=np.int64); ni[k2] = np.arange(k2.sum())
    o2 = k2[u2] & k2[v2]
    g2.FIX = True
    d9, td9, _ = g2.nearest_dist(ni[u2[o2]], ni[v2[o2]], w2[o2], np.c_[nx_, ny_][k2], shb[["x", "y"]].to_numpy(), c[["x", "y"]].to_numpy())
    m9 = pd.DataFrame({"gu": c["gu"], "d": d9})[td9 <= 50].groupby("gu")["d"].mean()
    fxm = pd.read_csv(os.path.join(OUT, "gate3_access_by_gu_v2code_review.csv"), index_col=0)["평균거리m"]
    say(f"motorroad 제외 보행망: 구 평균 변화(그래프 수정본 대비) 평균 {(m9 - fxm).mean():+.1f}m, 최대 {(m9 - fxm).abs().max():.1f}m, "
        f"상위5 {sorted(top5(m9))} 겹침 {len(top5(m9) & top5(fxm))}/5, ρ {spearmanr(fxm, m9.reindex(fxm.index)).statistic:.3f}")
    say(f"\n(전체 {time.time()-T0:.0f}s)")
    with open(os.path.join(REV, "C_distance_review.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
