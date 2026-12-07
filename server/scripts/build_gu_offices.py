"""
25개 구청 좌표 만들기(쉼터 '구청 기준 거리'용). 출력: server/config/gu_offices.json (공개 주소·좌표만, git에 넣음)

출처: 카카오 로컬 API 키워드 검색(https://dapi.kakao.com/v2/local/search/keyword.json, 분류 PO3 공공기관)에서
'○○구청' 이름이 정확히 같은 첫 결과의 도로명 주소·좌표. 키는 .env의 KAKAO_REST_API_KEY(값은 출력하지 않음).
실행: server/.venv/bin/python server/scripts/build_gu_offices.py
"""
import datetime as dt
import json
import os
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "server"))
from app.adapters.base import GU_LIST  # noqa: E402

load_dotenv(ROOT / ".env")
KEY = os.environ.get("KAKAO_REST_API_KEY", "").strip()
URL = "https://dapi.kakao.com/v2/local/search/keyword.json"


def main() -> None:
    if not KEY:
        sys.exit("KAKAO_REST_API_KEY 없음")
    out = []
    for gu in GU_LIST:
        name = f"{gu}청"
        r = httpx.get(URL, params={"query": f"서울 {name}", "category_group_code": "PO3", "size": 15},
                      headers={"Authorization": f"KakaoAK {KEY}"}, timeout=10)
        if r.status_code != 200:
            sys.exit(f"{gu}: HTTP {r.status_code}")
        all_docs = [d for d in r.json()["documents"] if gu in d["address_name"]]
        # '종로구청 본관', '서울특별시중구청'처럼 이름이 조금 다른 곳도 받는다
        docs = [d for d in all_docs if d["place_name"] in (name, f"{name} 본관", f"서울특별시{name}")]
        note = None
        if not docs:   # 청사를 새로 짓는 중이면(강북구) 검색 결과의 첫 '임시청사'
            docs = [d for d in all_docs if d["place_name"].startswith(name) and "임시청사" in d["place_name"]]
            note = docs[0]["place_name"] if docs else None
        if not docs:
            sys.exit(f"{gu}: 구청을 찾지 못함 → 직접 확인 필요")
        d = docs[0]
        out.append({"gu": gu, "name": name, "address": d["road_address_name"] or d["address_name"],
                    "lat": round(float(d["y"]), 6), "lon": round(float(d["x"]), 6)} | ({"note": note} if note else {}))
        print(gu, out[-1]["address"])
    doc = {"_설명": "구청 좌표(쉼터 목록 '구청 기준 거리'). 만든 스크립트: server/scripts/build_gu_offices.py",
           "_출처": f"카카오 로컬 API 키워드 검색(공공기관 분류), {dt.date.today()} 조회",
           "items": out}
    p = ROOT / "server" / "config" / "gu_offices.json"
    p.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(p, len(out))


if __name__ == "__main__":
    main()
