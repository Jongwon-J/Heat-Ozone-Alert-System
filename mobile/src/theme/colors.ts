/**
 * 색 토큰. 상태 4색만 채도를 쓰고 나머지는 중립 회색.
 * 대비(WCAG): 글자색/배경 조합은 모두 4.5:1 이상이 되도록 골랐다(__tests__/contrast.test.ts에서 검사).
 */
export type StateKey = 'safe' | 'heat' | 'blind' | 'compound' | 'unknown';

export const status = {
  light: {
    safe: { fg: '#1B6E3E', solid: '#1B6E3E', onSolid: '#FFFFFF', tint: '#E8F3EC' },
    heat: { fg: '#9A4A06', solid: '#A64F07', onSolid: '#FFFFFF', tint: '#FBF0E6' },
    blind: { fg: '#B3261E', solid: '#B3261E', onSolid: '#FFFFFF', tint: '#FBEAEA' },
    compound: { fg: '#7A1616', solid: '#6E1414', onSolid: '#FFFFFF', tint: '#F6E4E4' },
    unknown: { fg: '#4A5058', solid: '#4A5058', onSolid: '#FFFFFF', tint: '#EEF0F2' },
  },
  dark: {
    safe: { fg: '#6FD19A', solid: '#1B6E3E', onSolid: '#FFFFFF', tint: '#15261C' },
    heat: { fg: '#F4A259', solid: '#A64F07', onSolid: '#FFFFFF', tint: '#2A1E12' },
    blind: { fg: '#FF8A80', solid: '#B3261E', onSolid: '#FFFFFF', tint: '#2E1614' },
    compound: { fg: '#FFB3AD', solid: '#6E1414', onSolid: '#FFFFFF', tint: '#2A1212' },
    unknown: { fg: '#B8BEC6', solid: '#4A5058', onSolid: '#FFFFFF', tint: '#202326' },
  },
} as const;

export const neutral = {
  light: {
    bg: '#FFFFFF',
    surface: '#F3F4F5',
    text: '#14171A',
    textSub: '#4A5058',
    line: '#D5D9DE',
    lineStrong: '#8A9099',
    accent: '#14171A',
    onAccent: '#FFFFFF',
    disabled: '#6B717A',
    banner: '#14171A',
    onBanner: '#FFFFFF',
  },
  dark: {
    bg: '#111315',
    surface: '#1B1E21',
    text: '#F2F3F4',
    textSub: '#B8BEC6',
    line: '#33383D',
    lineStrong: '#6B717A',
    accent: '#F2F3F4',
    onAccent: '#111315',
    disabled: '#8A9099',
    banner: '#F2F3F4',
    onBanner: '#111315',
  },
  /** 경보 화면(사각지대·복합) 배경: 밝은 모드에서도 어둡게 */
  alert: {
    bg: '#161212',
    surface: '#221B1B',
    text: '#F7F2F2',
    textSub: '#CFC4C4',
    line: '#3A2E2E',
    lineStrong: '#7A6A6A',
    accent: '#F7F2F2',
    onAccent: '#161212',
    disabled: '#9A8E8E',
    banner: '#2A2222',
    onBanner: '#F7F2F2',
  },
} as const;

/** 지도 채움: 안전 구가 흰 바탕에서 '빈 칸'처럼 보이지 않게 한 단계 진하게 */
export const mapFill = {
  light: { safe: '#A9D3B8', none: '#E3E6EA', hatch: '#FFFFFF' },
  dark: { safe: '#2E5A40', none: '#2A2E33', hatch: '#000000' },
} as const;
export const hatchOpacity = 0.45;

export type Neutral = { [K in keyof typeof neutral.light]: string };
export type StatusPalette = { [K in StateKey]: { fg: string; solid: string; onSolid: string; tint: string } };
