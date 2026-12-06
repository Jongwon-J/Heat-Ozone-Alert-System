"""
Gate 2 동결 기록용 SHA-256 계산 (문서 v1.1 6장 2번).
대상: 판정 기준 문서, src/gate2_*.py, requirements.txt
  python src/gate2_freeze.py           → 해시 줄 출력만
  python src/gate2_freeze.py --write   → docs/Gate2_동결기록.txt의 'SHA256 …' 줄과 '해시 계산 시각'을 현재 값으로 교체
동결 상태 줄('동결 상태: …')은 바꾸지 않는다. 동결 완료 표시는 사용자 확인 후 직접 한다.
"""
import datetime as dt
import glob
import hashlib
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECORD = os.path.join(ROOT, "docs", "Gate2_동결기록.txt")


def targets():
    """문서·코드 + 시험 코드가 실행 중 읽는 산출물(θ·조합·트리 수, 일사, 학습표, 봉인표, 누수 점검 결과).
    봉인표(2025)는 바이트 해시만 계산한다 — 내용을 해석하거나 통계를 내지 않는다."""
    fs = ["docs/Gate2_예측모델_판정기준.md", "requirements.txt",
          "src/merge_and_scatter.py", "src/apparent_temperature.py", "src/build_aws_location.py"]
    fs += sorted(os.path.relpath(p, ROOT) for p in glob.glob(os.path.join(ROOT, "src", "gate2_*.py")))
    fs += ["output/gate2/gate2_selection.json", "output/gate2/gate2_solar_info.json",
           "output/gate2/gate2_solar_pred_2018_2024.parquet", "output/gate2/gate2_table_2018_2024.parquet",
           "output/gate2/gate2_table_2025_SEALED.parquet", "output/gate2/gate2_leakcheck.csv"]
    return fs


def lines():
    out = []
    for f in targets():
        with open(os.path.join(ROOT, f), "rb") as fh:
            out.append(f"SHA256  {hashlib.sha256(fh.read()).hexdigest()}  {f}")
    return out


def main():
    ls = lines()
    print("\n".join(ls))
    if "--write" in sys.argv:
        txt = open(RECORD, encoding="utf-8").read()
        txt = re.sub(r"(?m)^SHA256 .*\n?", "", txt)
        stamp = dt.datetime.now().isoformat(timespec="seconds")
        txt = re.sub(r"(?m)^해시 계산 시각:.*$", f"해시 계산 시각: {stamp}", txt)
        txt = txt.replace("[해시]\n", "[해시]\n" + "\n".join(ls) + "\n")
        open(RECORD, "w", encoding="utf-8").write(txt)
        print(f"갱신: {os.path.relpath(RECORD, ROOT)}")


if __name__ == "__main__":
    main()
