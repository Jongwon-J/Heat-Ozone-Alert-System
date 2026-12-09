import React from 'react';
import { Pressable, StyleProp, View, ViewStyle } from 'react-native';
import Animated, { cubicBezier } from 'react-native-reanimated';
import { cardPad, radii, shadow, useTheme } from '../theme';

/**
 * 바탕색 전환: 강한 ease-out 300ms(UI 스레드의 Reanimated CSS 전환).
 * 처음에 빨리 바뀌어서, 글자색이 먼저 바뀐 뒤 바탕이 따라오는 동안 대비가 낮은 순간이 짧다.
 * 동작 줄이기 설정에서도 색 전환은 상태 변화를 설명하므로 그대로 둔다.
 */
const COLOR_TRANSITION = {
  transitionProperty: 'backgroundColor',
  transitionDuration: 300,
  transitionTimingFunction: cubicBezier(0.23, 1, 0.32, 1),
} as const;

/** 흰 카드: 모서리 22, 아주 옅은 그림자. bg를 주면(경보 카드) 그 색으로 채운다. onPress면 카드 전체가 버튼.
 *  colorTransition이면 bg가 바뀔 때 바탕색을 부드럽게 바꾼다(누르는 카드에는 쓰지 않음). */
export function Card({ children, style, bg, onPress, a11yLabel, a11yHint, pad = cardPad, colorTransition = false }: {
  children: React.ReactNode; style?: StyleProp<ViewStyle>; bg?: string; onPress?: () => void; a11yLabel?: string; a11yHint?: string; pad?: number;
  colorTransition?: boolean;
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
  if (colorTransition) return <Animated.View style={[base, COLOR_TRANSITION, style]}>{children}</Animated.View>;
  return <View style={[base, style]}>{children}</View>;
}
