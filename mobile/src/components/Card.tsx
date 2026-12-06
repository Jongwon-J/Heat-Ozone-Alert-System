import React from 'react';
import { Pressable, StyleProp, View, ViewStyle } from 'react-native';
import { cardPad, radii, shadow, useTheme } from '../theme';

/** 흰 카드: 모서리 22, 아주 옅은 그림자. bg를 주면(경보 카드) 그 색으로 채운다. onPress면 카드 전체가 버튼. */
export function Card({ children, style, bg, onPress, a11yLabel, a11yHint, pad = cardPad }: {
  children: React.ReactNode; style?: StyleProp<ViewStyle>; bg?: string; onPress?: () => void; a11yLabel?: string; a11yHint?: string; pad?: number;
}) {
  const { c } = useTheme();
  const base: ViewStyle = { backgroundColor: bg ?? c.card, borderRadius: radii.card, padding: pad, ...shadow };
  if (onPress) {
    return (
      <Pressable accessibilityRole="button" accessibilityLabel={a11yLabel} accessibilityHint={a11yHint} onPress={onPress}
        style={({ pressed }) => [base, { opacity: pressed ? 0.92 : 1 }, style]}>
        {children}
      </Pressable>
    );
  }
  return <View style={[base, style]}>{children}</View>;
}
