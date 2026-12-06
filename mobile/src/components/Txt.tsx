import React from 'react';
import { Platform, Text, TextProps, useWindowDimensions } from 'react-native';
import { type as T, useTheme } from '../theme';

type Variant = keyof typeof T;
/** 한국어는 낱말 단위로 줄바꿈. 큰 제목은 확대 상한 1.4배, 본문 2배. */
const KEEP_ALL = Platform.OS === 'web' ? ({ wordBreak: 'keep-all', overflowWrap: 'break-word', textWrap: 'pretty' } as object) : null;
/** 좁은 폰(폭 380 미만)에선 가장 큰 제목을 32로(마지막 줄에 한 낱말만 남지 않게) */
const NARROW_DISPLAY = { fontSize: 32, lineHeight: 40 };

export function Txt({ v = 'body', tone = 'text', color, style, ...rest }: TextProps & { v?: Variant; tone?: 'text' | 'sub'; color?: string }) {
  const { c } = useTheme();
  const { width } = useWindowDimensions();
  return (
    <Text
      lineBreakStrategyIOS="hangul-word"
      maxFontSizeMultiplier={v === 'display' || v === 'title' ? 1.4 : 2}
      {...rest}
      style={[T[v], v === 'display' && width < 380 ? NARROW_DISPLAY : null, KEEP_ALL, { color: color ?? (tone === 'sub' ? c.textSub : c.text) }, style]}
    />
  );
}
