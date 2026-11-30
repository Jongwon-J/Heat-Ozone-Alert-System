"""
행정안전부_무더위쉼터 API(재난안전데이터공유플랫폼)에서 전국 무더위쉼터를 내려받아 저장한다.
냉방기 보유(에어컨·선풍기) 정보를 서울시 무더위쉼터 정제본과 매칭하는 데 쓴다.

필요: 프로젝트 루트 .env 에
  MOIS_SHELTER_API_KEY=발급받은키
  MOIS_SHELTER_API_URL=요청주소 (플랫폼 API 상세 페이지의 '요청주소', 물음표 앞까지)
실행: python3 src/fetch_mois_shelters.py
출력: data/Shelter/raw/mois_shelters_YYYYMMDD.json (원본 응답 전체), .csv (행 단위)
중간에 끊기면 다시 실행: data/Shelter/raw/_pages/ 에 받은 페이지는 건너뛰고 이어받음
※ 인터넷이 되는 내 컴퓨터 터미널에서 실행 (키는 출력하지 않음)
"""
import csv, json, os, sys, time, urllib.parse, urllib.request
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def load_env():
    env = {}
    with open(os.path.join(ROOT, ".env"), encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env

def find_rows(obj):
    """응답 JSON 안에서 '딕셔너리 목록'을 찾아 돌려준다 (응답 구조가 문서와 달라도 동작하도록)."""
    if isinstance(obj, list) and obj and all(isinstance(x, dict) for x in obj):
        return obj
    if isinstance(obj, dict):
        for k in ("body", "items", "item", "row", "data", "response"):
            if k in obj:
                r = find_rows(obj[k])
                if r is not None:
                    return r
        for v in obj.values():
            r = find_rows(v)
            if r is not None:
                return r
    return None

def find_total(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k.lower() == "totalcount":
                try: return int(v)
                except (TypeError, ValueError): pass
            t = find_total(v)
            if t is not None: return t
    return None

BASE = "https://www.safetydata.go.kr"

def get(url, params, tries=5):
    if url.startswith("/"):          # 플랫폼이 '/V2/api/...'처럼 경로만 보여주는 경우
        url = BASE + url
    q = url + "?" + urllib.parse.urlencode(params)
    for i in range(1, tries + 1):
        try:
            with urllib.request.urlopen(q, timeout=90) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:       # 오류 메시지에 키가 찍히지 않도록 가림
            msg = str(e).replace(params.get("serviceKey", ""), "***")
            if i == tries:
                sys.exit(f"요청 실패 ({type(e).__name__}): {msg}\n→ 다시 실행하면 받은 페이지는 건너뛰고 이어서 받습니다.")
            wait = 5 * i
            print(f"  page {params['pageNo']} 실패 ({type(e).__name__}), {wait}초 후 재시도 {i}/{tries - 1}")
            time.sleep(wait)

def main():
    env = load_env()
    key, url = env.get("MOIS_SHELTER_API_KEY"), env.get("MOIS_SHELTER_API_URL")
    if not key or not url:
        sys.exit(".env에 MOIS_SHELTER_API_KEY와 MOIS_SHELTER_API_URL이 필요합니다.")
    out = os.path.join(ROOT, "data", "Shelter", "raw")
    cache = os.path.join(out, "_pages")          # 페이지별 임시 저장 (중간에 끊겨도 이어받기)
    os.makedirs(cache, exist_ok=True)
    per, page, total = 1000, 1, None
    while True:
        fp = os.path.join(cache, f"page_{page:03d}.json")
        if os.path.exists(fp):
            with open(fp, encoding="utf-8") as f:
                data = json.load(f)
            src = "저장본"
        else:
            data = get(url, {"serviceKey": key, "returnType": "json", "pageNo": page, "numOfRows": per})
            with open(fp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            src = "받음"
            time.sleep(0.3)
        got = find_rows(data) or []
        total = total or find_total(data)
        print(f"page {page}: {len(got)}행 ({src}) / 전체 {total}")
        if page == 1 and not got:
            print("행을 찾지 못했습니다. 첫 응답 앞부분:")
            print(json.dumps(data, ensure_ascii=False)[:800])
            sys.exit(1)
        if not got or len(got) < per or (total and page * per >= total):
            last = page
            break
        page += 1
    pages, rows = [], []
    for i in range(1, last + 1):
        with open(os.path.join(cache, f"page_{i:03d}.json"), encoding="utf-8") as f:
            d = json.load(f)
        pages.append(d); rows.extend(find_rows(d) or [])
    stamp = date.today().strftime("%Y%m%d")
    with open(os.path.join(out, f"mois_shelters_{stamp}.json"), "w", encoding="utf-8") as f:
        json.dump(pages, f, ensure_ascii=False)
    cols = sorted({k for r in rows for k in r})
    with open(os.path.join(out, f"mois_shelters_{stamp}.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
    print(f"저장: data/Shelter/raw/mois_shelters_{stamp}.csv ({len(rows)}행 / 전체 {total}, 열: {', '.join(cols)})")
    if total and len(rows) != total:
        print(f"주의: 받은 행 수({len(rows)})가 전체({total})와 다릅니다.")

if __name__ == "__main__":
    main()
