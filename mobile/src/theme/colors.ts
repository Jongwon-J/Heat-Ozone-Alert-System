/**
 * 색 토큰(라이트 하나). 연한 하늘빛 회색 바탕 + 흰 카드, 강조색은 파랑 하나.
 * 위험 상태(폭염 특보·오존 나쁨·복합)만 주황·빨강을 쓰고 평소 화면은 중립색으로 둔다.
 * 대비(WCAG AA 4.5:1): 글자/바탕 조합은 __tests__/contrast.test.ts에서 검사한다.
 * 다크 테마는 지금 빼 둔다(시스템 다크모드 대응은 추후, 리뷰로그 결정 참고).
 */
export type StateKey = 'safe' | 'heat' | 'blind' | 'compound' | 'unknown';

/**
 * fg: 흰 카드 위 글자·아이콘 / solid: 경보 카드 바탕 / onSolid·onSolidSub: 그 위 글자 / soft: 아이콘 원·옅은 바탕
 * solid는 햇빛 아래에서도 읽히게 흰 글자·보조 글자 모두 7:1 이상(WCAG AAA)으로 어둡게 둔다(fg보다 어둡다).
 * 계산값은 docs/app/UX_진단.md '상태색 대비' 표, 검사는 __tests__/contrast.test.ts.
 */
export const status = {
  safe: { fg: '#17784A', solid: '#11603A', onSolid: '#FFFFFF', onSolidSub: '#F1F9F4', soft: '#E6F4EC' },
  heat: { fg: '#B04A06', solid: '#8F3700', onSolid: '#FFFFFF', onSolidSub: '#FFF4EC', soft: '#FDEEE3' },
  blind: { fg: '#C42B2B', solid: '#A11F1F', onSolid: '#FFFFFF', onSolidSub: '#FFF4F4', soft: '#FCE9E9' },
  compound: { fg: '#8A1C1C', solid: '#6E1414', onSolid: '#FFFFFF', onSolidSub: '#FFE8E8', soft: '#F7E6E6' },
  unknown: { fg: '#5C6672', solid: '#4A535E', onSolid: '#FFFFFF', onSolidSub: '#F3F5F8', soft: '#EDF1F6' },
} as const;

export const neutral = {
  bg: '#F2F5F9',          // 화면 바탕(아주 연한 하늘빛 회색)
  card: '#FFFFFF',        // 카드
  surface: '#EDF1F6',     // 카드 안 옅은 칸·아이콘 원·보조 버튼
  text: '#141A24',
  textSub: '#556170',
  line: '#E3E8EF',        // 구분선
  lineStrong: '#C3CCD7',  // 입력·선택 안 된 칸 테두리
  accent: '#1A4FB8',      // 강조색(파랑) 하나. 주 버튼 흰 글자 7:1 이상(햇빛 아래, 7.36:1). 전 #1F5FD6(5.73:1)
  accentSoft: '#E8F0FD',  // 선택 상태 바탕
  onAccent: '#FFFFFF',
  disabled: '#8A94A3',
  onSolidCircle: 'rgba(255,255,255,0.18)',   // 위험색 카드 위 아이콘 원
} as const;

/** 지도 채움(반투명 겹침용 불투명 기준색). '정보 없음'은 회색 대신 옅은 점선 테두리와 함께 쓴다. */
export const mapFill = {
  safe: '#3FA86E',
  heat: '#E07A1F',
  blind: '#D93B3B',
  compound: '#8A1C1C',
  unknown: '#A7B0BC',
} as const;
export const mapFillOpacity = 0.38;   // 위험한 구만 이 값으로 채운다(안전 구는 채우지 않음)
/** 지도에서 채우지 않는 구의 테두리: 안전은 얇은 회색 실선, 정보 없음은 조금 진한 회색 점선 */
export const mapLine = {
  safe: '#9AA4B1',
  unknown: '#7D8794',
} as const;

/** '#RRGGBB' + 불투명도 → 'rgba(r,g,b,a)'. 지도 HTML 그림자·반투명 링처럼 토큰 색을 옅게 쓸 때. */
export function withAlpha(hex: string, a: number): string {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
}

export type Neutral = { [K in keyof typeof neutral]: string };
export type StatusPalette = { [K in StateKey]: { fg: string; solid: string; onSolid: string; onSolidSub: string; soft: string } };
