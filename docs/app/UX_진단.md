# 쉼표 앱 UX 진단 — 디자인 시스템 드리프트(drift, 토큰에서 벗어난 직접 값) 감사

- 날짜: 2026-12-09
- 방법: `expo-design-system` 스킬의 감사 절차(`references/audit.md`)를 따라 `mobile/src`를 grep으로 검사했다. **아직 고치지 않았다.**
- 기준: 이 앱이 이미 가진 토큰 `mobile/src/theme/`(색 `colors.ts`, 간격·모서리·아이콘·그림자 `spacing.ts`, 글자 `typography.ts`)이다. 스킬 예시 값이 아니라 이 앱의 토큰과 비교했다.
- 범위: `src/app`, `src/components`, `src/logic`의 `.ts`·`.tsx`이고 `src/theme`와 `__tests__`는 뺐다. 이 범위의 소스는 3,763줄이다.
- 스타일 라이브러리(NativeWind·Tamagui 등)는 없다. 쓰는 방식은 `StyleSheet`, `useTheme()`, `Txt` 컴포넌트다.

## 기준 토큰 (요약)

| 분류 | 토큰 |
|---|---|
| 색 | `neutral`(bg, card, surface, text, textSub, line, lineStrong, accent, accentSoft, onAccent, disabled, onSolidCircle), `status.{safe,heat,blind,compound,unknown}.{fg,solid,onSolid,onSolidSub,soft}`, `mapFill`, `mapFillOpacity` |
| 간격 | `space` = xs 4, sm 8, md 12, lg 16, xl 24, xxl 32, xxxl 48 / `screenPad` 20, `cardPad` 20 / `touch` 48 |
| 모서리 | `radii` = card 22, control 14, pill 999 (`radius` = 14) |
| 글자 | `type` = hero 30, num 26, title 24, heading 19, bodyLg 17, body 16, bodyStrong 16(600), label 15(600), caption 13 |
| 아이콘 | `iconSize` = sm 18, md 22, lg 28, xl 36 / `iconStroke` 1.75 |
| 선 | `stroke` = divider 1, control 1, focus 1.5 |
| 그림자 | `shadow`(shadowColor·shadowOpacity·shadowRadius·shadowOffset·elevation 한 단계) |

## 요약

| 분류 | 직접 값(줄 수) | 100줄당 | 판정(스킬 기준) | 가장 많은 곳 |
|---|---|---|---|---|
| 색(hex·rgba) | 16 | 0.4 | 양호 | `logic/mapHtml.ts` 13줄(지도 WebView CSS) |
| 간격 — 눈금 밖 숫자 | 16 | 0.4 | 양호 | `gap: 2` 9곳 |
| 간격 — 토큰 산술(`space.xs + 2` 등) | 12 | 0.3 | 양호 | `space.xs + 2` 4곳, `space.lg + 4` 3곳 |
| 간격 — 토큰과 같은 숫자를 직접 씀(4) | 5 | 0.1 | 양호 | `shelters.tsx`, `Segmented.tsx` |
| 글자 크기(`fontSize`) | 3 | 0.1 | 양호 | `_layout.tsx` 헤더 17, `mapHtml.ts` 12px·13px |
| 글자 굵기 덮어쓰기(`fontWeight: '700'`) | 3 | 0.1 | 양호 | `Button`, `NearbyMap`, `DemoBanner` |
| 모서리(`borderRadius` 숫자·산술) | 6 | 0.2 | 양호 | 999 직접 2곳 |
| 아이콘 크기·선 두께 숫자 | 32 | 0.9 | **드리프트 중** | `size={20}` 9곳(토큰에 20 없음) |
| 크기(`width`·`height`·`minHeight` 숫자) | 28 | 0.7 | **드리프트 중** | 터치 영역 48 미만 5곳 |

판정 기준은 스킬의 '100줄당 0.5 미만 양호, 0.5~2.0 드리프트 중, 2.0 초과 체계적'이다.

**한 줄 결론**: 화면은 거의 모두 `useTheme()`과 토큰을 쓴다. 토큰을 아예 안 쓰는 파일은 `KakaoMap.tsx`·`KakaoMap.web.tsx` 두 개이고, 둘 다 스타일 값이 없다.

드리프트는 세 곳에 몰려 있다.
1. **아이콘 크기**: 토큰에 20·16이 없어서 숫자를 직접 쓴다.
2. **2·6처럼 눈금 사이의 작은 보정값**: `gap: 2`, `space.xs + 2`.
3. **지도 WebView 안의 CSS**: 색 토큰 값을 문자열로 복사해 두었다.

## 화면별 상세

### 홈 — `src/app/(tabs)/index.tsx` (+ `NearbyMap`, `PlaceBar`, `EventBanner`)

| 위치 | 직접 값 | 토큰과의 관계 |
|---|---|---|
| `index.tsx:148`, `:190`, `:266` | `gap: 2` | 눈금 밖(4 미만) |
| `index.tsx:268` | `gap: 3` | 눈금 밖 |
| `index.tsx:272` | `gap: space.xs + 2` (=6) | 토큰 산술 |
| `index.tsx:273` | `borderRadius: 999` | `radii.pill`과 같은 값을 직접 씀 |
| `index.tsx:273` | `paddingVertical: space.xs + 1` (=5), `borderWidth: 1` | 토큰 산술 / `stroke.control`과 같은 값 |
| `index.tsx:147` | IconCircle `size={40}` | 아이콘 토큰에 없음 |
| `index.tsx:189` | IconCircle `size={52}` (상태 카드 아이콘) | 아이콘 토큰에 없음 |
| `index.tsx:173`, `:213`, `:227` | Icon `size={20}`, `{18}`, `{18}` | 20은 토큰에 없음, 18은 `iconSize.sm`과 같은 값을 직접 씀 |
| `NearbyMap.tsx:110`, `:114`, `:117` | `space.lg + 4` (=20) | `cardPad`·`screenPad`(20)가 있는데 산술로 만듦 |
| `NearbyMap.tsx:111` | `gap: 2`, `minHeight: 44` | 눈금 밖 / `touch`(48)보다 작음 |
| `NearbyMap.tsx:112` | `height: 200` | 지도 높이, 한 곳만 씀(로컬 값으로 둘 만함) |
| `NearbyMap.tsx:116` | `width: 22, height: 22, borderRadius: 11` | 번호 원. 22는 `iconSize.md`와 같은 값 |
| `NearbyMap.tsx:90` | `fontWeight: '700'` (caption 위) | 글자 스케일에 '굵은 caption'이 없음 |
| `NearbyMap.tsx:65` | Icon `size={18}` | `iconSize.sm`과 같은 값을 직접 씀 |
| `PlaceBar.tsx:55` | `gap: space.xs + 2` | 토큰 산술 |
| `PlaceBar.tsx:32` | Icon `size={20}` | 토큰에 없음 |
| `EventBanner.tsx:36` | `gap: 2` | 눈금 밖 |
| `EventBanner.tsx:34`, `:43`, `:46` | Icon `size={20}` ×3 | 토큰에 없음 |

### 지도 — `src/app/(tabs)/map.tsx` (+ `logic/mapLayer.ts`, `logic/mapHtml.ts`, `SvgGuMap`)

| 위치 | 직접 값 | 토큰과의 관계 |
|---|---|---|
| `map.tsx:209` | Icon `color="#FFFFFF" size={12} strokeWidth={2.4}` | `#FFFFFF`는 `status.*.onSolid`·`neutral.onAccent`와 같은 값. 12와 2.4는 토큰에 없음 |
| `map.tsx:212` | `borderWidth: 1.5` | `stroke.focus`와 같은 값을 직접 씀 |
| `map.tsx:284` | `minHeight: 360` | 지도 높이(로컬 값으로 둘 만함) |
| `map.tsx:286` | `minHeight: 22` | 범례 줄 높이 |
| `map.tsx:287` | `width: 18, height: 18, borderRadius: 5` | 범례 색칸. 5는 모서리 토큰에 없음 |
| `map.tsx:290` | `close: width 36, height 36` | 닫기 버튼이 `touch`(48)보다 작음 |
| `map.tsx:292` | `minHeight: 44`, `borderBottomWidth: 1` | 48보다 작음 / `stroke.divider`와 같은 값 |
| `map.tsx:180`, `:230`, `:236`, `:264` | Icon `size={18}`, `{40}`, `{20}`, `{22}` | 18·22는 토큰과 같은 값을 직접 씀, 20·40은 토큰에 없음 |
| `mapLayer.ts:26` | `stroke: '#7D8794'` (정보 없음 점선) | 색 토큰에 없는 회색 |
| `mapLayer.ts:27` | `stroke: '#9AA4B1'` (안전 구 선) | 색 토큰에 없는 회색 |
| `mapHtml.ts:53~63` | `#EDF1F6`, `#1F5FD6`, `#8A94A3`, `#141A24`, `#556170`, `#C3CCD7`, `#fff`, `rgba(31,95,214,.18)`, `rgba(20,26,36,.25/.3)` | WebView 안 CSS 문자열. 각각 `surface`·`accent`·`disabled`·`text`·`textSub`·`lineStrong`·`card` 값을 복사해 둠 → 토큰을 바꾸면 지도만 옛 색으로 남는다 |
| `mapHtml.ts:58`, `:63`, `:94` | `font-size:12px`, `fontSize:'13px'`, `padding:4px 9px`, `border-radius:8px` 등 | 핀 태그·묶음 원의 글자·간격. 13은 `type.caption`과 같은 값 |
| `mapHtml.ts:102~103` | `'#141A24'`(선택 구 테두리), `'#ffffff'` | `neutral.text`·`neutral.card`와 같은 값 |
| `SvgGuMap.tsx:40`, `:42`, `:49`, `:50` | `strokeWidth={4}`, `{2.2}`, `{12}`, `{6}` | 웹용 SVG 지도의 선 두께(로컬 값으로 둘 만함) |

### 쉼터 — `src/app/(tabs)/shelters.tsx`

| 위치 | 직접 값 | 토큰과의 관계 |
|---|---|---|
| `shelters.tsx:285` | `gap: 4` | `space.xs`와 같은 값을 직접 씀 |
| `shelters.tsx:316` | `gap: 4`, `minHeight: 36`, `borderWidth: 1` | `space.xs`와 같은 값 / 새로고침 버튼이 48보다 작음 / `stroke.control`과 같은 값 |
| `shelters.tsx:323` | `minWidth: 72` | 시간 칸 폭(로컬 값으로 둘 만함) |
| `shelters.tsx:325` | `moreBtn: width 40, height 40` | 더보기 버튼이 48보다 작음 |
| `shelters.tsx:188`, `:196`, `:305` | Icon `size={18}`, `{16}`, `{20}` | 16·20은 토큰에 없음 |

### 설정·부가 화면 — `settings.tsx`, `licenses.tsx`, `dev.tsx`, `onboarding.tsx`

| 위치 | 직접 값 | 토큰과의 관계 |
|---|---|---|
| `settings.tsx:115`, `:130` | `gap: 2` | 눈금 밖 |
| `settings.tsx:140` | `minHeight: 56`, `paddingHorizontal: space.lg + 2` (=18) | 18은 눈금 밖(토큰 산술) |
| `settings.tsx:120` | Icon `size={20}` | 토큰에 없음 |
| `licenses.tsx:25` | `paddingHorizontal: space.lg + 2`, `gap: 2`, `borderBottomWidth: 1` | 설정과 같은 18 / 눈금 밖 / `stroke.divider`와 같은 값 |
| `dev.tsx:146` | `gap: 4`, `borderWidth: 1` | 토큰과 같은 값을 직접 씀 |
| `dev.tsx:147` | `marginTop: 2` | 눈금 밖 |
| `dev.tsx:54`, `:112` | Icon `size={20}`, `{18}` | — |
| `onboarding.tsx:94` | `gap: 6` | 눈금 밖 |
| `onboarding.tsx:95` | `height: 8` | 진행 점(로컬 값으로 둘 만함) |
| `onboarding.tsx:59`, `:73` | IconCircle `size={64}` ×2 | 아이콘 토큰에 없음 |

### 공통 틀·공용 컴포넌트

| 위치 | 직접 값 | 토큰과의 관계 |
|---|---|---|
| `app/_layout.tsx:16` | 헤더 제목 `fontSize: 17`, `fontFamily: 'Pretendard-SemiBold'` | `type`을 안 거침. 17은 `bodyLg` 크기, 굵기는 600 |
| `app/(tabs)/_layout.tsx:31~32` | 탭바 `minHeight: 68`, 항목 `minHeight: 56` | 로컬 값 |
| `app/(tabs)/_layout.tsx:46` | 탭 글자 `marginTop: 2` | 눈금 밖(글자 크기는 `type.caption` 값을 씀) |
| `Screen.tsx:46` | `paddingVertical: space.xs + 2` | 토큰 산술 |
| `Button.tsx:51` | `gap: space.xs + 2` | 토큰 산술 |
| `Button.tsx:44` | 큰 버튼 `fontWeight: '700'` (bodyLg 위) | 글자 스케일에 없는 굵기 |
| `Toggle.tsx:31` | `minHeight: 40`, `paddingHorizontal: space.md + 2` (=14) | 40은 48보다 작음(`hitSlop` 4로 위아래를 보충), 14는 눈금 밖 |
| `Segmented.tsx:35` | `padding: 4, gap: 4` | `space.xs`와 같은 값을 직접 씀 |
| `Segmented.tsx:37` | `borderRadius: radii.control - 3` (=11) | 안쪽 모서리 맞춤(산술은 의도된 것으로 보임) |
| `Section.tsx:38` | `paddingVertical: 2` | 눈금 밖 |
| `Section.tsx:24` | `minHeight: 48` | `touch`와 같은 값을 직접 씀 |
| `Notice.tsx:47` | `borderRadius: 999` | `radii.pill`과 같은 값을 직접 씀 |
| `DemoBanner.tsx:57` | `paddingHorizontal: 7, paddingVertical: 1` | 눈금 밖 |
| `DemoBanner.tsx:58` | `fontWeight: '700'` | 글자 스케일에 없는 굵기 |
| `DemoBanner.tsx:55` | `minHeight: 44` | 48보다 작음 |
| `DemoBanner.tsx:60` | `btn: width 38, height 38, borderRadius 19` | 재생·다음 버튼이 48보다 작음 |
| `GuPicker.tsx:62` | `gap: 2` | 눈금 밖 |
| `GuPicker.tsx:28`, `Toggle.tsx:24` | Icon `size={16}` | 토큰에 없음 |
| `Screen.tsx:19`, `DemoBanner.tsx:43`, `Segmented.tsx:25` | Icon `size={18}` | `iconSize.sm`과 같은 값을 직접 씀 |

## 시스템 쪽 발견

1. **아이콘 크기 토큰과 실제 사용이 어긋난다.** 토큰은 18·22·28·36인데 실제로는 20(9곳)·16(3곳)·40·52·64를 쓴다. 18도 `iconSize.sm`이 아니라 숫자로 쓴다. 토큰이 쓰는 값을 담지 못하고 있다.
2. **2·6·18·20이 반복되는데 이름이 없다.**
   - `gap: 2`·`marginTop: 2`·`paddingVertical: 2`가 12곳이다(제목-부제 사이 간격).
   - `space.xs + 2`(6)가 4곳, `space.lg + 2`(18)가 2곳이다.
   - `space.lg + 4`(20)가 3곳인데, 20은 이미 `screenPad`·`cardPad`가 있다.
3. **지도 WebView CSS(`mapHtml.ts`)가 색 토큰 값을 복사해서 쓴다.** 토큰과 따로 놀 위험이 가장 크다. `mapLayer.ts`의 회색 두 개(`#7D8794`, `#9AA4B1`)는 토큰에 아예 없다.
4. **굵은 caption·굵은 bodyLg가 필요한 곳이 3곳이다.** 지금은 `fontWeight: '700'`로 덮어쓴다. `Txt`가 굵기를 글꼴 이름으로 바꾸므로 동작은 한다. 다만 글자 스케일 밖의 값이다.
5. **그림자 토큰이 옛 방식이다.** `shadow`가 `shadowColor`·`elevation` 속성을 쓴다. `expo-native-ui`는 `boxShadow` 문자열을 권한다. 화면 쪽 드리프트는 아니고 토큰 정의 쪽 문제다(`Card`, `EventBanner`가 사용).
6. **터치 영역이 48보다 작은 버튼이 있다.**
   - 48 미만: 지도 시트 닫기 36, 쉼터 새로고침 36, 데모 띠 버튼 38, 쉼터 더보기 40
   - 44: 지도 쉼터 행, 홈 '더보기', 데모 띠 높이
   - 앱 토큰 `touch = 48`(안드로이드 48dp 기준)에 못 미친다. 이 부분은 실기기에서 눌러 보지 않았다.

## 고칠 때의 순서 (제안, 아직 하지 않음)

스킬의 '점진 적용' 순서를 이 앱에 맞췄다.

1. **토큰부터 늘린다**
   - `iconSize`에 16·20을 넣고, 원형 아이콘 40·52·64를 정한다.
   - `space`에 2(`xxs`)와 6을 넣을지 정한다.
   - 18은 16이나 20으로 맞출지 정한다(디자이너 판단 필요).
   - 지도 선 회색 두 개를 `colors.ts`에 넣는다.
2. **글자**: 헤더 17과 `fontWeight: '700'` 3곳을 `type` 단계로 옮긴다.
3. **간격**: `space.lg + 4`를 `cardPad`로 바꾸고, `gap: 2` 12곳을 새 토큰으로 바꾼다.
4. **색**: `mapHtml.ts`의 CSS를 `neutral` 값으로 템플릿 주입한다.
5. **모서리·터치 영역**: 999를 `radii.pill`로 바꾸고, 48 미만 버튼 5곳을 정리한다.
6. 각 단계마다 이 문서의 grep을 다시 돌려 숫자가 줄었는지 기록한다.

## 다시 돌릴 grep (mobile/ 에서)

```bash
grep -rEn "#[0-9a-fA-F]{3,8}\b|rgba?\(" src --include='*.ts*' | grep -v '^src/theme/' | grep -v __tests__
grep -rEn "(fontSize|fontWeight):" src --include='*.ts*' | grep -v '^src/theme/'
grep -rEn "(padding|margin|gap)[A-Za-z]*:\s*-?[0-9]+" src --include='*.tsx' | grep -v '^src/theme/'
grep -rEn "(space|radii)\.[a-z]+ *[-+*] *[0-9]" src --include='*.tsx'
grep -rEn "border[A-Za-z]*Radius:" src --include='*.tsx' | grep -v '^src/theme/'
grep -rEn "(size|strokeWidth)=\{[0-9.]+\}" src --include='*.tsx'
```

## 1차 수정 기록 (2026-12-09)

위 발견 중 터치 영역, 지도 색, 아이콘 크기, 반복 보정값을 고쳤다. 전후 캡처는 `docs/app/screens/r8/`에 있다(`before_*`·`after_*`, 웹 390×844, 데모 B 14:10 멈춤).

| 항목 | 한 일 |
|---|---|
| 터치 영역 48×48 | 지도 시트 닫기·뒤로(36→48), 쉼터 더보기(40→48)는 보이는 아이콘을 그대로 두고 누르는 칸만 48로 키웠다. 지도 시트 쉼터 행(44→48), 홈 '지도 >'(44→48), 홈 알림 꺼짐 줄(47→48)도 48로 맞췄다. 쉼터 '위치 새로고침'(보이는 36)은 `hitSlop` 위아래 6, 세그먼트 칸(44)은 위아래 2로 보충했다. 이미 48 이상이던 데모 띠 버튼(38+6×2)·칩(40+4×2)·작은 버튼(40+4×2)은 그대로 둔다. |
| 지도 안 누르는 것 | 카카오 지도 WebView의 쉼터 핀(14px)·이름표·구 아이콘(30px)에 투명 층(`:before`)을 붙여 누르는 영역을 48×48 이상으로 넓혔다. 쉼터 묶음 원은 보이는 34px를 그대로 두고 투명 테두리 7px로 48px로 넓혔다(흰 테두리는 inset 그림자, 그림자는 `drop-shadow`). |
| 지도 색 | `mapHtml.ts`의 CSS·묶음·선택 구 테두리 색을 모두 `neutral` 토큰에서 넣는다. 반투명 색은 `withAlpha(토큰, a)`로 만든다. `mapLayer.ts`의 회색 두 개는 새 토큰 `mapLine.safe`(#9AA4B1)·`mapLine.unknown`(#7D8794)으로 옮겼다. 지도 범례 아이콘의 `#FFFFFF`도 `status.*.onSolid`로 바꿨다. 지도 HTML에 토큰 밖 hex가 없는지 테스트한다. |
| 아이콘 크기 | 16·18은 `iconSize.sm`(18), 20·22는 `iconSize.md`(22)로 바꿨다. 범례 색칸 안 12는 18이 칸(18)에 안 들어가서 `iconSize.xs`(12)를 새로 만들었다. 색 원(IconCircle)의 지름은 새 토큰 `circleSize` sm 44·md 52·lg 64로 묶었다(40→44). 안 아이콘은 22·28·36 토큰을 쓴다(상태 카드 26→28, 온보딩 32→36). |
| 반복 보정값 | `gap/marginTop/paddingVertical: 2`(12곳)는 새 토큰 `space.xxs`(2), `space.xs + 2`(6, 4곳)는 `space.sm`(8), `space.lg + 4`(20, 3곳)는 기존 `cardPad`(20)로 바꿨다. 토큰과 같은 값을 숫자로 쓴 `gap: 4`·`padding: 4`도 `space.xs`로 바꿨다. |

보이는 크기가 바뀐 곳(캡처로 확인):
- 홈: 상태 카드 아이콘 26→28, 예보 카드 원 40→44, 오존주의보 배지 아이콘-글자 간격 6→8, `>` 22
- 지도 시트: 머리 원 40→44, 쉼터 행 44→48
- 쉼터 목록·설정: 작은 아이콘 16→18, 20→22
- 쉼터 묶음 원과 지도 핀은 보이는 크기가 그대로다.

다시 돌린 grep(`mobile/src`, theme·테스트 제외):

| 분류 | 전 | 후 |
|---|---|---|
| 색 hex·rgba | 16줄 | 0줄 |
| 아이콘 크기·선 두께 숫자 | 32줄 | 5줄(웹 SVG 지도 선 두께 4줄, 범례 아이콘 선 2.4) |
| `gap: 2` 류 | 12곳 | 0곳 |
| 토큰 산술 | 12곳 | 5곳(`space.lg + 2` 2, `space.xs + 1`, `space.md + 2`, `radii.control - 3`) |

남은 것과 한계:
- `hitSlop`은 폰(iOS·Android)에서만 동작한다. 웹(react-native-web)에서는 무시돼서 캡처로는 누르는 영역을 볼 수 없다. 장갑을 끼고 폰에서 눌러 보는 확인은 아직 하지 않았다.
- `space.lg + 2`(18, 설정·라이선스 행), `space.md + 2`(칩), `space.xs + 1`(오존주의보 배지)는 이번 범위 밖이라 그대로 두었다.

## 사용성 진단 (2026-12-09, 코드 수정 없음)

- **방법**:
  - 서버를 `APP_DATA_MODE=demo --host 0.0.0.0`으로 켜고 Expo 웹을 열었다. 웹 390×844, Playwright, 새 설치 상태다.
  - 발표 데모가 자동 시작된 상태로 12:40 시작 → 13시 발령 배너 → 14:10 → 17시 해제를 찍었다.
  - 기준은 `expo-native-ui`(행동·스타일 규칙)와 `expo-design-system`의 AI스러운 요소 20가지(native slop)다. `mobile-design-review` 스킬은 이 환경에 없다.
- **사용자 전제**: 배달·이동노동자. 이동 중이고, 한 손이고, 장갑을 낄 수 있고, 햇빛 아래다.
- **캡처**: `docs/app/screens/r8/ux_*`. `ux_glare_*`는 왼쪽이 원본이고, 오른쪽이 햇빛 반사를 흉내 낸 것이다(대비 45%, 흰색 25% 겹침). 실제 측정이 아니라 대략적인 흉내다.
- **확인 못 한 것**:
  - 실제 폰(햇빛 아래, 장갑)
  - 큰 글씨(시스템 글자 크기 키움)
  - iOS·Android 네이티브 화면. 웹은 `hitSlop`과 네이티브 알림이 다르다.
  - 점수는 캡처를 보고 내린 내 판단이다. 사용자 테스트 결과가 아니다.

### 대비 (계산값, WCAG)

| 조합 | 대비 | 메모 |
|---|---|---|
| 폭염 특보 카드 흰 글자(`#FFFFFF`/`#B04A06`) | 5.49:1 | AA는 넘지만 햇빛 아래 권장(7:1)에는 못 미침 |
| 폭염 특보 카드 보조 글자(`#FFE9D9`/`#B04A06`) | 4.68:1 | 칸 이름·`ppm · 보통`·`12시 기준`(13px)에 쓰임. 가장 약함 |
| 복합 카드 보조 글자(`#FFDCDC`/`#8A1C1C`) | 7.30:1 | 충분 |
| 보조 글자(`#556170`/흰 카드) | 6.31:1 | 충분. 다만 13px에서는 흐리게 보임(glare 캡처) |
| 오존주의보 배지(`#C42B2B`/`#FCE9E9`) | 4.82:1 | AA 경계 |
| 닫힌 쉼터 회색(`#8A94A3`/흰 카드) | 3.07:1 | 큰 글자 기준만 통과(일부러 흐리게 한 것) |

### 화면별 점수 (10점 만점)

| 화면 | 3초 파악 | 한 손 | 햇빛 | 글자 | 위계 | 여백 | AI스러움(낮을수록 좋음) | 종합 |
|---|---|---|---|---|---|---|---|---|
| 홈 | 8 | 5 | 6 | 6 | 7 | 7 | 중 | **7** |
| 알림 배너(13시·17시) | 7 | 4 | 6 | 5 | 6 | 6 | 낮음 | **6** |
| 쉼터 | 7 | 6 | 5 | 7 | 6 | 6 | 중 | **6.5** |
| 지도(전체) | 4 | 6 | 5 | 5 | 4 | 7 | 낮음 | **5** |
| 지도 아래 시트 | 7 | 6 | 7 | 7 | 7 | 7 | 중 | **7** |
| 설정 | 8 | 7 | 8 | 8 | 8 | 8 | 낮음 | **8** |

#### 홈 (`ux_glare_01_start`, `ux_03_home_14`, `ux_04_home_14_bottom`)
- **좋음**:
  - 상태 이름 '폭염 특보 · 오존 나쁨'(30px, 굵게)과 카드 전체 색으로 1초 안에 상태가 보인다.
  - 아이콘·글자를 함께 써서 색만으로 전하지 않는다.
- **문제**:
  1. **'지금 할 일'이 버튼으로 없다.** 부제 '야외활동은 줄이고 물 자주 마시세요'는 일반적인 말이다. 실제 행동(가장 가까운 쉼터로 가기)은 아래 지도 카드에 있다. 그 행을 눌러도 길찾기가 아니라 지도 탭으로 간다(`NearbyMap.tsx` `goMap`).
  2. **오존 칸이 숫자 중심이다.** `0.121`(26px)가 크고 '나쁨'은 13px 보조 글자(`ppm · 나쁨`)에 묻힌다. 노동자에게 ppm 숫자는 판단 근거가 아니다.
  3. **상태 카드 안 13px 글자가 많다.** 칸 이름·단위·기준 시각이 13px이다. 폭염 카드에서는 보조색 대비가 4.68:1이라 반사광에서 먼저 사라진다(glare 캡처).
  4. **누르는 곳이 위에 있다.** 상태 카드 아래 주요 조작('지도 >')이 카드 머리 오른쪽 위에 있어 한 손 엄지가 닿기 어렵다.
  5. **오존주의보 배지가 따로 논다.** 상태 카드 바깥 알약에 있어 카드 안 '폭염특보' 칸과 위계가 엇갈린다. '서울권역 14시 발령'은 13px이다.
  6. **AI스러움**: 흰 둥근 카드 4장이 같은 그림자로 쌓여 있다(Everything's a Card). 다만 상태 카드는 색이 달라 위계가 선다.

#### 알림 배너 (`ux_glare_02_banner_13`, `ux_glare_08_release_17`)
- **좋음**: 발령·해제가 화면 안에서도 바로 보이고, 아이콘이 상태와 맞다.
- **문제**:
  1. **화면 맨 위에 있다.** 누르기·닫기(X)가 한 손 엄지 영역 밖이다.
  2. **본문이 작고 길다.** 3줄이고 caption급 크기다. 상태 카드와 같은 말을 되풀이한다.
  3. **쉼터 이름이 없다.** '가까운 쉼터 도보 5분'만 있다. 눌러도 길찾기가 아니라 홈 지도 카드 강조로 간다.
  4. **확인 필요**: 설정 '알림에 가까운 쉼터 표시'는 기본이 꺼짐인데, 데모 배너에는 쉼터 문장이 나온다. 의도인지 확인하지 못했다.

#### 쉼터 (`ux_glare_05_shelters`)
- **좋음**: '도보 5분'이 오른쪽에 크게 있어 거리 비교가 빠르다. 첫 화면에 쉼터 3곳이 보인다.
- **문제**:
  1. **'길찾기'가 회색 보조 버튼이다.** 이 화면의 주된 일인데, 햇빛 흉내에서 가장 먼저 흐려진다.
  2. **위쪽 조작이 많다.** 위치 줄, 도보/차, 필터 칩 3개가 화면 위 약 1/3을 차지해 첫 쉼터가 아래로 밀린다.
  3. **쉼터마다 별도 카드다.** 그림자 카드 반복이고(Everything's a Card), 같은 높이에 정보가 덜 들어간다.
  4. **보조 정보가 작다.** `•••`·주소·운영시간(13px)이 작다.

#### 지도 전체 (`ux_06_map`)
- **문제**:
  1. **'나'와의 관계가 3초 안에 안 보인다.** 파주~안산까지 넓게 보여서 서울이 지도의 약 1/3이다.
  2. **아이콘이 노이즈다.** 같은 복합 아이콘 20여 개가 반복돼 내 구가 어디인지(파란 점) 찾아야 한다.
  3. **범례가 5칸·2줄이다.** 전체·오존·폭염 토글과 합치면 읽을 것이 많다.
  4. **이 화면에서 할 수 있는 행동이 늦다.** 구를 눌러야 시트가 뜬다.

#### 지도 아래 시트 (r8 `after_06_map_gu_sheet`)
- **좋음**: 상태·수치·가까운 쉼터 2곳·목록 버튼이 한 장에 있다.
- **문제**:
  1. **닫기가 X 하나뿐이다.** 잡는 손잡이·끌어내리기가 없다(X-Button Sheet).
  2. **쉼터 행 동작이 길찾기가 아니다.** 행을 누르면 지도 핀 선택이 된다.

#### 설정 (`ux_07_settings_bottom`)
- **좋음**: 묶은 목록, 넉넉한 행, 큰 글자.
- **문제**: 손수 만든 큰 제목 헤더(`headerShown: false`, Hand-Rolled Header). 위험은 낮다.

### 우선순위 높은 수정 10개 (고를 수 있게, 아직 하지 않음)

| 순위 | 수정 | 왜 | 화면 | 규모 |
|---|---|---|---|---|
| 1 | 상태 카드 바로 아래(또는 안)에 **'가장 가까운 쉼터 ○○ · 도보 5분 [길찾기]' 주 버튼** 한 줄. 위험 상태에서만 크게 | 3초 안에 '할 일'까지 끝남. 지금은 할 일이 지도 카드 속에 있고 누르면 지도 탭으로 감 | 홈 | 중 |
| 2 | 홈 가까운 쉼터 행·알림 배너·지도 시트 쉼터 행을 누르면 **바로 길찾기**(카카오맵) | 이동 중 한 번에 출발. 지금은 지도 탭·핀 선택을 거침 | 홈·배너·지도 | 소 |
| 3 | 오존 칸을 **'나쁨'(말) 크게, 숫자는 작게**(예: '나쁨 · 0.121ppm') | 노동자는 ppm 기준을 모름. 판단은 말로 | 홈 | 소 |
| 4 | 상태 카드 안 13px 글자(칸 이름·단위·기준 시각)를 **15px 이상**, 보조색 대신 본색 | 반사광에서 먼저 사라짐(폭염 카드 보조 대비 4.68:1) | 홈 | 소 |
| 5 | 위험색 카드 바탕을 더 어둡게 해 **흰 글자 대비 7:1 목표**(지금 폭염 5.49:1) | 햇빛 아래 가독성. 색 값은 대비 테스트(`contrast.test.ts`)로 확인 | 홈·지도 시트 | 소 |
| 6 | 쉼터 목록 **'길찾기'를 주 버튼(파랑 채움)**, 첫 줄 쉼터는 더 크게 | 화면의 주된 일. 회색 버튼은 햇빛에서 사라짐 | 쉼터 | 소 |
| 7 | 지도 탭 **처음 화면을 내 구 중심**으로 확대하고, 위험 아이콘은 내 구·고른 구만 크게(나머지는 색만) | 3초 안에 '내 주변'이 보이게. 같은 아이콘 20개 반복 제거 | 지도 | 중 |
| 8 | 알림 배너를 **짧게**(제목 1줄 + 쉼터 이름·도보 분 1줄) 하고, 누르는 곳을 배너 전체로. 닫기는 스와이프로 | 엄지 영역·글자 크기·중복 줄임 | 배너 | 중 |
| 9 | 쉼터 목록을 카드 반복 대신 **묶은 목록(구분선)**으로, 필터 칩은 한 줄 가로 스크롤이나 접기 | 첫 화면에 쉼터 더 많이, AI스러운 카드 반복 줄임 | 쉼터 | 중 |
| 10 | 오존주의보 배지를 상태 카드 **안 한 줄**로 넣고(예: '공식 오존주의보 발령 중 · 서울권역 14시'), 글자 15px | 위계 하나로. 카드 밖 알약은 따로 노는 정보로 보임 | 홈 | 소 |

10위 밖 메모:
- 지도 시트 손잡이·끌어내리기(X-Button Sheet)
- 구 고르기 `Modal`을 네이티브 시트로(The Web Modal)
- 손수 만든 헤더
- 지도 이름표 12px
- 큰 글씨 설정에서 상태 카드 숫자 칸 넘침 확인(`maxFontSizeMultiplier` 1.4 상한)
- 데모 띠 버튼이 맨 위 오른쪽에 있음(데모 전용이라 낮음)

## 사용성 수정 기록 (2026-12-09, 우선순위 10개 모두)

### 상태색 대비 (계산값, WCAG 2.x 상대 휘도)

- 계산식: `(밝은 쪽 휘도 + 0.05) / (어두운 쪽 휘도 + 0.05)`. `contrast.test.ts`와 같은 식이다.
- 바꾼 것: 위험색 카드 바탕(`solid`)과 그 위 보조 글자(`onSolidSub`)만. 흰 카드 위 글자색(`fg`)·지도 채움(`mapFill`)·`상태규칙_공유.md`의 색은 그대로다.
- 목표: 카드 바탕 위 흰 글자·보조 글자 모두 **7:1 이상**(WCAG AAA, 햇빛 아래). `contrast.test.ts`에 7:1 검사를 추가했다.
- `safe`·`unknown`의 `solid`는 지금 화면에서 바탕으로 쓰이지 않는다(홈 카드는 위험 상태만 색을 채움). 그래도 같은 기준으로 맞춰 두었다.

| 상태 | `solid` 전 → 후 | 흰 글자 / `solid` 전 → 후 | 보조 글자 / `solid` 전 → 후 |
|---|---|---|---|
| 안전 `safe` | `#17784A` → `#11603A` | 5.49 → **7.61** | `#E3F4EA` 4.81 → `#F1F9F4` **7.11** |
| 폭염 특보 `heat` | `#B04A06` → `#8F3700` | 5.49 → **7.74** | `#FFE9D9` 4.68 → `#FFF4EC` **7.15** |
| 오존 나쁨 `blind` | `#C42B2B` → `#A11F1F` | 5.63 → **7.69** | `#FFE5E5` 4.72 → `#FFF4F4` **7.14** |
| 복합 `compound` | `#8A1C1C` → `#6E1414` | 9.28 → **11.84** | `#FFDCDC` 7.30 → `#FFE8E8` **10.13** |
| 정보 없음 `unknown` | `#5C6672` → `#4A535E` | 5.84 → **7.81** | `#EEF1F5` 5.15 → `#F3F5F8` **7.15** |

- 복합은 이미 7:1을 넘었지만 더 어둡게 했다. 오존 나쁨 바탕이 `#A11F1F`로 어두워져 복합(`#8A1C1C`)과 색이 너무 가까워졌기 때문이다. 둘은 아이콘·상태 이름으로도 구분된다.
- 위험 카드 안 '지난 값' 배지: 흰 바탕에 `solid` 글자다(폭염 7.74, 오존 나쁨 7.69, 복합 11.84).

바꾸지 않은 조합(참고):

| 조합 | 대비 |
|---|---|
| 상태 글자 `fg` / 흰 카드 | 안전 5.49 · 폭염 5.49 · 오존 나쁨 5.63 · 복합 9.28 · 정보 없음 5.84 |
| 상태 글자 `fg` / 화면 바탕 `#F2F5F9` | 안전 5.02 · 폭염 5.02 · 오존 나쁨 5.15 · 복합 8.48 · 정보 없음 5.34 |
| 상태 글자 `fg` / 옅은 바탕 `soft` | 안전 4.84 · 폭염 4.84 · 오존 나쁨 4.82 · 복합 7.69 · 정보 없음 5.14 |
| 흰 글자 / 강조 파랑 `#1F5FD6`(홈 '길찾기' 버튼) | 5.73 |
