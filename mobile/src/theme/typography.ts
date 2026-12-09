/**
 * 글자 스케일. 글꼴은 Pretendard(실패하면 시스템 글꼴). 큰 숫자가 먼저 보이게 num·hero를 둔다.
 * 굵기마다 글꼴 파일이 달라서(안드로이드는 fontWeight만으로 굵기를 못 고름) Txt가 굵기 → 글꼴 이름으로 바꾼다.
 */
import { TextStyle } from 'react-native';

export const FONT_FILES = {
  'Pretendard-Regular': require('pretendard/dist/public/static/Pretendard-Regular.otf'),
  'Pretendard-Medium': require('pretendard/dist/public/static/Pretendard-Medium.otf'),
  'Pretendard-SemiBold': require('pretendard/dist/public/static/Pretendard-SemiBold.otf'),
  'Pretendard-Bold': require('pretendard/dist/public/static/Pretendard-Bold.otf'),
};

export function familyFor(weight: TextStyle['fontWeight']): string {
  const w = Number(weight ?? 400);
  if (w >= 700) return 'Pretendard-Bold';
  if (w >= 600) return 'Pretendard-SemiBold';
  if (w >= 500) return 'Pretendard-Medium';
  return 'Pretendard-Regular';
}

export const type = {
  hero: { fontSize: 30, lineHeight: 38, fontWeight: '700', letterSpacing: -0.6 },
  num: { fontSize: 26, lineHeight: 32, fontWeight: '700', letterSpacing: -0.5 },
  title: { fontSize: 24, lineHeight: 32, fontWeight: '700', letterSpacing: -0.5 },
  heading: { fontSize: 19, lineHeight: 26, fontWeight: '700', letterSpacing: -0.3 },
  bodyLg: { fontSize: 17, lineHeight: 24, fontWeight: '500', letterSpacing: -0.2 },
  body: { fontSize: 16, lineHeight: 23, fontWeight: '400', letterSpacing: -0.2 },
  bodyStrong: { fontSize: 16, lineHeight: 23, fontWeight: '600', letterSpacing: -0.2 },
  label: { fontSize: 15, lineHeight: 20, fontWeight: '600', letterSpacing: -0.2 },
  /** 보조 설명 15px: 상태 카드처럼 햇빛 아래에서 읽혀야 하는 곳의 작은 글자(caption 13 대신) */
  callout: { fontSize: 15, lineHeight: 20, fontWeight: '500', letterSpacing: -0.2 },
  caption: { fontSize: 13, lineHeight: 18, fontWeight: '500', letterSpacing: -0.1 },
} satisfies Record<string, TextStyle>;
