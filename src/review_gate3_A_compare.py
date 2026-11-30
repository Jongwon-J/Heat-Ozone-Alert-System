"""
검토 A-2: 재실행 결과(output/*_review.csv)와 기존 결과(output/gate3_*.csv)를 구별로 비교.
출력: output/review/A_compare_review.txt
"""
import os, sys
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from review_gate3_common import OUT, REV, SH

L = []


def say(*a):
    s = " ".join(str(x) for x in a); print(s); L.append(s)


def rd(name, rev=False, **k):
    return pd.read_csv(os.path.join(OUT, f"{name}{'_review' if rev else ''}.csv"), **k)


def main():
    pd.set_option("display.width", 250)
    say("## A-2 재현 비교 (기존 = Python 3.13/pandas 3.0.5, 재실행 = Python 3.11.18/pandas 3.1.1/scipy 1.17.1/pyproj 3.7.2)")
    a0 = pd.read_csv(os.path.join(SH, "shelters_base.csv")); a1 = pd.read_csv(os.path.join(REV, "shelters_base_review.csv"))
    num = a0.select_dtypes("number").columns
    say("shelters_base: 행", len(a0), "vs", len(a1), "| 문자열 열 동일:", a0.drop(columns=num).fillna("").equals(a1.drop(columns=num).fillna("")),
        "| 좌표 최대 차 m:", float(np.nanmax(np.abs(a0[["x", "y"]].to_numpy() - a1[["x", "y"]].to_numpy()))))
    o, r = rd("gate3_access_by_gu", index_col=0), rd("gate3_access_by_gu", True, index_col=0)
    r = r.reindex(o.index)
    d = (r - o)
    say("\n### gate3_access_by_gu: 열별 최대 절대 차이")
    say(d.abs().max().to_string())
    say("순위 차이가 있는 구:", int((d["순위"] != 0).sum()))
    o, r = rd("gate3_gate3"), rd("gate3_gate3", True)
    say("\n### gate3_gate3"); say(pd.concat([o.add_suffix("_기존"), r[["상위5_겹침", "스피어만ρ", "통과(4곳 이상)"]].add_suffix("_재실행")], axis=1).to_string())
    o, r = rd("gate3_scenarios"), rd("gate3_scenarios", True)
    say("\n### gate3_scenarios"); say(pd.concat([o, r.drop(columns="시나리오").add_suffix("_재실행")], axis=1).to_string())
    o, r = rd("gate3_scenarios_by_gu", index_col=0), rd("gate3_scenarios_by_gu", True, index_col=0)
    say("gate3_scenarios_by_gu 최대 절대 차이(m):", float((r.reindex(o.index) - o).abs().max().max()))
    o, r = rd("gate3_friedman"), rd("gate3_friedman", True)
    say("\n### gate3_friedman"); say(pd.concat([o.T, r.T], axis=1, keys=["기존", "재실행"]).to_string())
    o, r = rd("gate3_구별_사각지대_연도별", index_col=0), rd("gate3_구별_사각지대_연도별", True, index_col=0)
    say("구별 사각지대 연도표 동일:", o.equals(r), "| 최대 차:", float((o - r).abs().max().max()))
    with open(os.path.join(REV, "A_compare_review.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
