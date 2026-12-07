"""
데모 어댑터용 '과거 자료 재생' 묶음 만들기. 원본 data/·src/는 읽기만 한다.

입력(모두 확정자료)
- 에어코리아 확정자료 도시대기 25곳 시간값 (src/gate1_analysis.load_ozone_cached, 측정일시 = 구간 끝 표기)
- 기상청 ASOS 서울(108) 시간 기온·습도 → 체감온도 (src/apparent_temperature.py)
- 폭염특보: 실제 특보 이력 자료가 저장소에 없어서 Gate 1 재현 규칙(src/gate1_analysis.heatwave_days:
  일 최고 체감온도 33℃ 이상 2일 연속)으로 대신한다. 화면·응답에 '재현값'으로 표시한다.
- 전날 예보: 과거 예보 원문이 저장소에 없어서, 데모에서는 '다음날 확정 관측'으로 대신한다(재현용 근사, 화면에 표시).
  · 오존 등급 = 다음날 서울 도시대기 25곳 평균의 1시간 최고값을 대기질 예보 등급 구간(좋음 ~0.030 / 보통 ~0.090 /
    나쁨 ~0.150 / 매우나쁨 0.151~)에 넣은 값
  · 최고 체감온도 = 다음날 10~18시 ASOS 체감온도 최고값
출력(git 제외): server/data/demo/<날짜>.json
실행: /opt/anaconda3/envs/gate3-review/bin/python server/scripts/build_demo_bundle.py [--date 2024-06-14]
데모 B(2025-07-28): 기상청 API허브 특보자료로 확인한 실제 특보를 넣는다(재현 규칙 대신).
  ... --date 2025-07-28 --warning "0:경보" --warning-prev 경보 \
      --warning-method "기상청 API허브 특보자료(wrn_met_data.php, wrn=H, 서울 4개 특보구역): 7/24 10:00 주의보→경보 변경, 8/3 16:30 해제. 7/27~28 하루 종일 폭염경보"
"""
import argparse, json, os, sys
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src"))
import gate1_analysis as g  # noqa: E402

OUTD = os.path.join(ROOT, "server", "data", "demo")


def grade(v):
    if v is None or pd.isna(v):
        return None
    if v <= 0.030:
        return "좋음"
    if v <= 0.090 + 1e-9:
        return "보통"
    if v <= 0.150 + 1e-9:
        return "나쁨"
    return "매우나쁨"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="2024-06-14")
    ap.add_argument("--warning", help="시각별 특보 '시:종류,…'(예: 0:경보 또는 0:주의보,16:경보). 없으면 Gate 1 재현 규칙")
    ap.add_argument("--warning-prev", help="전날 특보 종류(있으면 전날도 특보 중)")
    ap.add_argument("--warning-method", default="")
    a = ap.parse_args()
    day = pd.Timestamp(a.date)
    prev = day - pd.Timedelta(days=1)
    oz = g.load_ozone_cached()
    oz = oz[oz["station_type"] == "도시대기"].copy()
    asos = g.load_asos_with_at()
    raw = g.ms.load_asos().set_index("datetime")
    dmax, hot, warn = g.heatwave_days(asos)

    def ozone_day(d):
        x = oz[(oz["datetime"] > d) & (oz["datetime"] <= d + pd.Timedelta(days=1))]   # 라벨 01~24
        out = {}
        for gu, s in x.groupby("station_name"):
            hours = {}
            for t, v in zip(s["datetime"], s["O3"]):
                lab = 24 if t.hour == 0 else t.hour
                hours[str(lab)] = None if pd.isna(v) else round(float(v), 4)
            out[gu] = {"station": f"{gu} 도시대기측정소", "station_code": int(s["station_code"].iloc[0]), "o3": hours}
        return out

    def weather_day(d):
        w = {}
        for h in range(1, 25):
            t = d + pd.Timedelta(hours=h)
            if t in raw.index:
                ta, rh = raw.loc[t, "Ta"], raw.loc[t, "RH"]
                at = asos.loc[asos["datetime"] == t, "AT"]
                w[str(h)] = {"ta": None if pd.isna(ta) else float(ta), "rh": None if pd.isna(rh) else float(rh),
                             "at": None if at.empty else round(float(at.iloc[0]), 2)}
        return w

    oz_day = ozone_day(day)
    wx = weather_day(day)
    city = pd.DataFrame({gu: pd.Series(v["o3"]) for gu, v in oz_day.items()}).astype(float).mean(axis=1)
    at_work = [wx[str(h)]["at"] for h in range(10, 19) if str(h) in wx and wx[str(h)]["at"] is not None]
    bundle = {
        "date": str(day.date()), "prev_date": str(prev.date()),
        "ozone": oz_day, "weather": wx,
        "heat_warning": {"value": bool(warn.get(day, False)), "prev": bool(warn.get(prev, False)), "method": "재현값(일 최고 체감온도 33℃ 이상 2일 연속, Gate 1 규칙)"},
        "forecast_for_date": {
            "ozone_grade": grade(city.max()), "ozone_city_max_ppm": round(float(city.max()), 4),
            "at_max_10_18": round(max(at_work), 1) if at_work else None,
            "method": "재현용 근사: 실제 예보가 아니라 다음날 확정 관측값(서울 25곳 평균 1시간 최고 / ASOS 10~18시 체감온도 최고)",
        },
        "sources": ["에어코리아 확정자료(도시대기 25곳)", "기상청 ASOS 서울(108) 시간자료"],
    }
    if a.warning:
        tl = [{"from": int(h), "level": lv} for h, lv in (x.split(":") for x in a.warning.split(","))]
        bundle["heat_warning"] = {"value": True, "prev": bool(a.warning_prev), "prev_level": a.warning_prev,
                                  "timeline": tl, "method": a.warning_method or "보도로 확인한 특보"}
    os.makedirs(OUTD, exist_ok=True)
    p = os.path.join(OUTD, f"{bundle['date']}.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(bundle, f, ensure_ascii=False)
    print(p, "구", len(oz_day), "특보(재현)", bundle["heat_warning"], "예보근사", bundle["forecast_for_date"])
    hi = {gu: [h for h, v in d["o3"].items() if v is not None and v >= 0.091 - 1e-9 and 10 <= int(h) <= 18] for gu, d in oz_day.items()}
    for gu in sorted(hi, key=lambda k: (len(hi[k]) == 0, k)):
        print(f"  {gu}: 고농도 라벨 {hi[gu]}")


if __name__ == "__main__":
    main()
