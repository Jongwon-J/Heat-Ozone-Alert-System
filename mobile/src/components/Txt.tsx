import React from 'react';
import { Platform, StyleSheet, Text, TextProps } from 'react-native';
import { familyFor, type as T, useTheme } from '../theme';

type Variant = keyof typeof T;
/** 한국어는 낱말 단위로 줄바꿈. 큰 글씨는 확대 상한 1.4배, 본문 2배. */
const KEEP_ALL = Platform.OS === 'web' ? ({ wordBreak: 'keep-all', overflowWrap: 'break-word', textWrap: 'pretty' } as object) : null;

export function Txt({ v = 'body', tone = 'text', color, style, ...rest }: TextProps & { v?: Variant; tone?: 'text' | 'sub'; color?: string }) {
  const { c, fonts } = useTheme();
  const flat = StyleSheet.flatten([T[v], style]) ?? {};
  // Pretendard는 굵기마다 다른 글꼴 이름(fontWeight를 같이 주면 안드로이드에서 가짜 굵기가 됨)
  const font = fonts ? { fontFamily: familyFor(flat.fontWeight), fontWeight: Platform.OS === 'web' ? flat.fontWeight : undefined } : null;
  return (
    <Text
      lineBreakStrategyIOS="hangul-word"
      maxFontSizeMultiplier={v === 'hero' || v === 'num' || v === 'title' ? 1.4 : 2}
      {...rest}
      // 한 줄 자르기(numberOfLines 1)에는 웹 textWrap을 빼야 한다: text-wrap이 white-space: nowrap을 덮어 두 줄로 꺾인다
      style={[T[v], rest.numberOfLines === 1 ? null : KEEP_ALL, { color: color ?? (tone === 'sub' ? c.textSub : c.text) }, style, font]}
    />
  );
}
