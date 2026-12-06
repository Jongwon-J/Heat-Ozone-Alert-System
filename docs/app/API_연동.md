# 공공 API 연동 안내 (실서비스 전환용)

지금 서버는 **데모 어댑터**(2024-06-14 확정자료 재생)로 동작한다. 키를 받으면 `.env`만 채우고 `APP_DATA_MODE=live`로 바꾸면 실제 어댑터(`server/app/adapters/live.py`)로 전환된다.

> **확인 수준 표시** — 아래 요청 형식은 공공데이터포털 활용가이드에 실린 형식을 기준으로 정리했다. 다만 이번 작업에서는 키가 없어 **실제 응답으로 검증하지 못했다**. 표의 "확인 필요" 항목은 활용신청 승인 후 받는 기술문서(활용가이드 docx)와 첫 실제 응답으로 확인해야 한다.

## 1. 활용신청 목록 (내가 할 일)

| # | 신청할 곳 | 서비스 이름 | 쓰는 기능(오퍼레이션) | 앱에서 쓰는 곳 | 비고 |
|---|---|---|---|---|---|
| 1 | 공공데이터포털 data.go.kr | 한국환경공단_에어코리아_대기오염정보 | `getMsrstnAcctoRltmMesureDnsty` (측정소별 실시간 측정정보) · `getMinuDustFrcstDspth` (대기질 예보통보 조회) | 구별 오존 1시간값, 내일 서울 오존 예보 등급 | 저장소에 이미 `AIRKOREA_API_KEY` 칸이 있음. 같은 서비스 안 두 기능 |
| 2 | 공공데이터포털 data.go.kr | 기상청_단기예보 ((구)_동네예보) 조회서비스 | `getVilageFcst` (단기예보) · `getUltraSrtNcst` (초단기실황) | 내일 10~18시 기온·습도 → 체감온도, 지금 기온·습도 | 공공데이터포털 키는 계정당 하나라 1번과 같은 키를 쓸 수 있음(서비스마다 활용신청은 따로) |
| 3 | 공공데이터포털 data.go.kr | 기상청_기상특보 조회서비스 | `getPwnStatus` (특보 현황) | 서울 폭염특보 여부 | 응답 문장 해석 방식 확인 필요(아래 4절) |
| 4 | (선택) Expo 계정 + EAS | 프로젝트 ID 발급(`eas init`) | Expo 원격 푸시 토큰 | 앱이 꺼져 있어도 알림 받기 | 무료. 개발 빌드가 있어야 Android 원격 푸시 가능(Expo Go는 SDK 53부터 Android 원격 푸시 미지원) |

`.env`에 넣을 변수(이름은 `.env.example`에 있음):
```
APP_DATA_MODE=live
AIRKOREA_API_KEY=<공공데이터포털 일반 인증키(Decoding)>
KMA_DATA_GO_KR_API_KEY=<비우면 AIRKOREA_API_KEY를 씀>
APP_SEND_PUSH=1
```
- 공공데이터포털 키는 "Encoding/Decoding" 두 가지가 있다. httpx가 주소를 한 번 인코딩하므로 **Decoding 키**를 넣는다(확인 필요: 첫 호출에서 `SERVICE_KEY_IS_NOT_REGISTERED_ERROR`가 나오면 다른 쪽 키로 바꿔 본다).
- 키는 `.env`에만 둔다. 서버는 httpx 요청 로그(키가 든 URL)를 끄고, 오류 로그에도 주소를 남기지 않는다(`server/app/main.py`, `adapters/live.py`).

## 2. 에어코리아 실시간 측정 (구별 오존)

| 항목 | 값 |
|---|---|
| 주소 | `https://apis.data.go.kr/B552584/ArpltnInforInqireSvc/getMsrstnAcctoRltmMesureDnsty` |
| 요청 | `serviceKey`, `returnType=json`, `numOfRows=30`, `pageNo=1`, `stationName=<측정소명>`, `dataTerm=DAILY`, `ver=1.3` |
| 측정소명 | 서울 도시대기측정소는 구 이름과 같다(예: `강서구`, `중구`). 확정자료(`data/Ozone`) 도시대기 25곳 이름과 같은지 첫 호출로 확인 |
| 쓰는 응답 | `response.body.items[].dataTime`("2024-06-14 13:00"), `o3Value`(ppm 문자열), `o3Flag`(통신장애 등 있으면 결측 처리) |
| 갱신 | 매시 측정값이 그 시간 안에 반영된다(정확한 반영 시각은 확인 필요). 서버는 5분 캐시, 푸시 판정은 10분마다(`server/config/schedule.json`) |
| 시각 정의 | `dataTime` HH:00 = (HH−1)~HH시 평균으로 가정(`output/에어코리아_시각정의_확인결과.md`, '구간 끝' 표기 가정, 미확정) |
| 미확정 자료 | 실시간 값은 확정 전 자료다. 응답 `provisional: true`와 화면 문구로 안내 |

## 3. 에어코리아 대기질 예보 (내일 서울 오존 등급)

| 항목 | 값 |
|---|---|
| 주소 | `https://apis.data.go.kr/B552584/ArpltnInforInqireSvc/getMinuDustFrcstDspth` |
| 요청 | `serviceKey`, `returnType=json`, `numOfRows=100`, `pageNo=1`, `searchDate=<오늘 YYYY-MM-DD>`, `InformCode=O3` |
| 쓰는 응답 | `informData`(예보 대상일) == 내일인 항목 중 `dataTime`(발표 시각)이 가장 늦은 것의 `informGrade`에서 `서울 : 나쁨` 부분 |
| 발표 | 하루 4회(05·11·17·23시)로 알려져 있음 → 19시 판정에는 17시 발표분을 쓴다(확인 필요) |
| 예보 기간 | 오존 예보는 여름철에만 나온다. 서버는 날짜를 고정하지 않고 **응답에 서울 오존 등급이 없으면 "예보 기간 아님"** 으로 처리(결정대기 8번) |

## 4. 기상청 단기예보·초단기실황 (체감온도)

| 항목 | 값 |
|---|---|
| 단기예보 주소 | `https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getVilageFcst` |
| 요청 | `serviceKey`, `dataType=JSON`, `numOfRows=1000`, `pageNo=1`, `base_date=YYYYMMDD`, `base_time=HHMM`, `nx=60`, `ny=127` |
| 발표 | 02·05·08·11·14·17·20·23시(base_time). 각 발표 약 10분 뒤 제공으로 알려져 있어 서버는 "지금−10분" 이전 가장 늦은 발표를 쓴다 → 19시엔 17시 발표 |
| 쓰는 값 | `fcstDate`=내일, `fcstTime` 1000~1800의 `TMP`(기온 ℃), `REH`(습도 %) → `src/apparent_temperature.py`로 체감온도 → 최고값 |
| 초단기실황 | `.../getUltraSrtNcst`, 같은 격자, base_time=매시 정각(약 40분 뒤 제공), `T1H`·`REH` → 지금 체감온도 |
| 격자 | 서울 대표 격자 (60, 127). 구별 격자로 넓히려면 기상청 격자 좌표표로 25개 구 nx·ny를 넣으면 된다(지금은 서울 1곳 값) |

## 5. 기상청 기상특보 (서울 폭염특보 여부)

| 항목 | 값 |
|---|---|
| 주소 | `https://apis.data.go.kr/1360000/WthrWrnInfoService/getPwnStatus` |
| 요청 | `serviceKey`, `dataType=JSON`, `numOfRows=10`, `pageNo=1` |
| 해석 | 특보 현황 문장(`t6`)에서 '폭염'과 '서울'이 같은 항목에 있으면 특보 중으로 본다. 서울은 4개 권역(동남·동북·서남·서북)으로 나뉘어 발령되는데 **지금은 서울 전체 하나로 단순화**(권역↔구 대응은 확인 필요) |
| 실패 시 | `known=false` → 화면 '확인 불가', 상태 판정은 특보 없음으로 계산 |

## 6. 전환 확인 순서
1. `.env` 채우기 → `APP_DATA_MODE=live` → 서버 재시작
2. `curl localhost:8000/v1/meta` 의 `mode`가 `live`인지
3. `curl "localhost:8000/v1/status?gu=강서구"` 에서 `ozone.ppm`·`label_hour`가 지금 시각 근처인지
4. `curl localhost:8000/v1/forecast/tomorrow` (겨울엔 `no_forecast`가 정상)
5. 오류가 나면 서버 로그의 "공공 API 호출 실패: <기능 이름> (<오류 종류>)" 줄로 어느 API인지 확인
