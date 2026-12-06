import React from 'react';
import { Platform, Text, TextProps } from 'react-native';
import { type as T, useTheme } from '../theme';

type Variant = keyof typeof T;
/** 한국어는 낱말 단위로 줄바꿈(웹 keep-all, iOS hangul-word, 2차 리뷰 B1·C1). 큰 제목은 확대 상한 1.4배, 본문 2배. */
const KEEP_ALL = Platform.OS === 'web' ? ({ wordBreak: 'keep-all', overflowWrap: 'break-word' } as object) : null;

export function Txt({ v = 'body', tone = 'text', color, style, ...rest }: TextProps & { v?: Variant; tone?: 'text' | 'sub'; color?: string }) {
  const { c } = useTheme();
  return (
    <Text
      lineBreakStrategyIOS="hangul-word"
      maxFontSizeMultiplier={v === 'display' || v === 'title' ? 1.4 : 2}
      {...rest}
      style={[T[v], KEEP_ALL, { color: color ?? (tone === 'sub' ? c.textSub : c.text) }, style]}
    />
  );
}
