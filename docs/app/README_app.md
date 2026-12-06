# 앱 실행 방법 (초안 — 리뷰 3라운드 전)

## 서버
```bash
cd server
/opt/anaconda3/envs/gate3-review/bin/python -m venv .venv && .venv/bin/pip install -r requirements.txt
# 처음 한 번: 거리표·데모 자료 생성(git 제외, data/ 읽기만)
/opt/anaconda3/envs/gate3-review/bin/python scripts/build_shelter_table.py
/opt/anaconda3/envs/gate3-review/bin/python scripts/build_demo_bundle.py --date 2024-06-14
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --no-access-log
.venv/bin/pytest -q      # 29 passed
```
## 폰에서 보기 (Expo Go)
```bash
cd mobile && npm install && npx expo start      # 같은 와이파이에서 Expo Go로 QR 스캔
```
서버 주소는 자동(개발 PC IP:8000). 안 되면 설정 > 서버 연결에 `http://<PC IP>:8000` 입력.
## 데모 모드
설정 > 데모 모드 > 재생 시작 (2024-06-14, 1시간=20초). 특정 시각으로: `curl -X POST localhost:8000/v1/demo/seek -H 'Content-Type: application/json' -d '{"time":"13:00"}'`. 시연 구는 강서구 권장(13시 발령 → 17시 해제).
## 실제 API로 전환
`docs/app/API_연동.md` 참고. `.env`에 키 + `APP_DATA_MODE=live`.
## 남은 한계
- 알림톡 미지원, 실시간 자료는 미확정 자료
- 오토바이 경로는 자동차 경로로 대체, 오토바이 속도 근거 없음(거리만)
- Android Expo Go는 원격 푸시 불가 → 데모는 로컬 알림, 실서비스는 EAS 개발 빌드 필요
- 체감온도·폭염특보는 서울 1곳 기준(구별 아님)
- 실제 API 어댑터는 키가 없어 실제 응답으로 검증 안 됨
