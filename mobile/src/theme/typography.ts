/**
 * 글자 스케일(sp): 16 · 18 · 22 · 28 · 36 다섯 단계(설계안 8절과 같음). 본문 최소 16.
 * 시스템 글꼴(결정대기 12번). 큰 글씨 설정(allowFontScaling)은 끄지 않는다.
 */
import { Platform, TextStyle } from 'react-native';

const family = Platform.select({ ios: 'System', android: undefined, default: undefined });

export const type = {
  display: { fontSize: 36, lineHeight: 44, fontWeight: '800', fontFamily: family },
  title: { fontSize: 28, lineHeight: 36, fontWeight: '700', fontFamily: family },
  heading: { fontSize: 22, lineHeight: 30, fontWeight: '700', fontFamily: family },
  bodyLg: { fontSize: 18, lineHeight: 26, fontWeight: '500', fontFamily: family },
  body: { fontSize: 16, lineHeight: 24, fontWeight: '400', fontFamily: family },
  bodyStrong: { fontSize: 18, lineHeight: 26, fontWeight: '700', fontFamily: family },
  label: { fontSize: 16, lineHeight: 22, fontWeight: '700', fontFamily: family },
} satisfies Record<string, TextStyle>;
