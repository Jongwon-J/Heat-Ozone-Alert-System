# 공공 API 연동 안내 (실서비스 전환용)

서버 기본값은 **데모 어댑터**(2024-06-14 확정자료 재생)다. 키를 받으면 `.env`만 채우고 `APP_DATA_MODE=live`로 바꾸면 실제 어댑터(`server/app/adapters/live.py`)로 전환된다.

> **확인 수준 표시** — 2026-12-06 키 발급 후 네 서비스 모두 실제 응답으로 확인했다(결과는 7절). 아래 2~5절은 처음 정리한 형식이고, 실제와 달랐던 점은 7절과 `server/app/adapters/live.py`에 반영했다.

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

## 7. 실제 응답 확인 결과 (2026-12-06 22:30 KST, 겨울)

키 값은 출력·기록하지 않았다. 확인 스크립트는 응답의 헤더·건수·첫 항목만 보고, 키·요청 주소는 출력하지 않았다.

| 기능 | 결과 | 실제 형식 / 어댑터 조치 |
|---|---|---|
| 에어코리아 측정소별 실시간 `getMsrstnAcctoRltmMesureDnsty` | 정상(`resultCode 00`, 강서구 23건) | `dataTime "2026-12-06 22:00"`, `o3Value "0.030"`, `o3Flag null` — 예상과 같음. 서울 측정소 목록에 25개 구 이름이 모두 있음(도로변 측정소도 섞여 있어 구 이름으로 부르는 방식 유지) |
| 에어코리아 대기질 예보 `getMinuDustFrcstDspth` | 정상 | **다름**: 파라미터 `InformCode`(대문자)는 무시되고 PM10·PM25 예보가 섞여 옴 → 그대로면 미세먼지 등급을 오존으로 읽음. **소문자 `informCode` + 응답의 `informCode == "O3"` 다시 거르기로 수정**. 등급 문장은 `"서울 : 좋음,제주 : 좋음,…"`, 발표 시각은 `"2026-12-06 17시 발표"` 형식 |
| 오존 예보(겨울) | `informCode=O3` → 0건 | 앱은 `no_forecast` "오존 예보 기간이 아니에요"로 표시(정상). 지난 날짜(2026-08·09) 조회도 0건이라 과거 오존 예보는 이 API로 받을 수 없음 |
| 기상청 단기예보 `getVilageFcst` | 정상(`NORMAL_SERVICE`) | `TMP`·`REH`, `fcstDate "20261207"`, `fcstTime "1400"` — 예상과 같음. 전체 1,016건이라 `numOfRows` 1000 → 1500 |
| 기상청 초단기실황 `getUltraSrtNcst` | 정상 | `T1H 12`, `REH 67` 등 8개 항목 — 예상과 같음 |
| 기상특보 현황 `getPwnStatus` | 정상 | `t6`(발효 특보)가 `"o 강풍주의보 : 울릉도.독도\r\no 풍랑주의보 : …"` 처럼 줄마다 한 특보. **줄 단위로 나눠 "폭염주의보/경보 : …서울…"인 줄만 특보로 보도록 정리**(다른 특보 줄의 '서울'을 잘못 세지 않게). 겨울이라 폭염 줄의 실례는 아직 못 봄 → 여름 첫 특보 때 다시 확인 |
| 특보 이력 `getWthrWrnList`·`getWthrWrnMsg`·`getPwnCd` | `resultCode 99` | "최대 조회 기간은 오늘 기준으로 6일 전까지"(앞 둘), "60일 전까지"(`getPwnCd`) → 2024-06-14 이력은 조회 불가(결정대기 14번) |

서버 확인(6절 순서): `/v1/health` → `mode: live`, `/v1/status` 25개 구 모두 22시 오존값(0.023~0.039ppm, 모두 안전), 폭염 특보 없음(`known: true`), 체감 13.1℃, `/v1/forecast/tomorrow` → `no_forecast` "오존 예보 기간이 아니에요". 서버 로그에 오류·키 없음.

주의할 점
- (2026-12-07 변경) 25개 구 오존은 **시도별 실시간 `getCtprvnRltmMesureDnsty`(sidoName=서울) 한 번**으로 받는다. 응답 40개 측정소 중 구 이름과 같은 도시대기 측정소 25곳만 쓰고 도로변(한강대로·공항대로 등)은 뺀다.
  - 시도별 조회는 측정소마다 최신 1시간값만 주므로, 오늘 값을 서버 메모리에 시간별로 쌓는다(발령·해제 판정에 필요).
  - 응답에 없는 구만 측정소별 조회로 보충하고, 그래도 없으면 '측정값 없음'. 서버를 낮에 처음 켜면 앞 시간을 채우려고 구마다 한 번(25번) 측정소별 조회를 한다. 그 뒤로는 5분마다 1번.
  - 지도·홈(내 구)·알림 판정이 같은 5분 저장값을 쓴다. 같은 시각 동시 요청도 한 번만 호출.
  - 비교(2026-12-06 하루, 라벨 2~24): 예전 방식(측정소별 25번)과 25개 구 최신값·하루 시간값 모두 일치. 다음 갱신은 1번 호출, 0.3초(예전 25번, 5~8초).
  - 자정~01시대엔 오늘 측정값이 아직 없어 모든 구가 '측정값 없음'으로 보인다(근무시간 11~18 판정과는 무관, 예전 방식도 같음).
- 경계값: 22시 강서구 0.030ppm에 에어코리아 `o3Grade`는 2(보통)였고, 앱은 0.030 이하를 '좋음'으로 표시한다. 발령 기준(0.091ppm)과는 무관.
