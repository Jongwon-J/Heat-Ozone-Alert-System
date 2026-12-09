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
