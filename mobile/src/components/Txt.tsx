import React from 'react';
import { Text, TextProps } from 'react-native';
import { type as T, useTheme } from '../theme';

type Variant = keyof typeof T;
export function Txt({ v = 'body', tone = 'text', color, style, ...rest }: TextProps & { v?: Variant; tone?: 'text' | 'sub'; color?: string }) {
  const { c } = useTheme();
  return <Text {...rest} style={[T[v], { color: color ?? (tone === 'sub' ? c.textSub : c.text) }, style]} />;
}
