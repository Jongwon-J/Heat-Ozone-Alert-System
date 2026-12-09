import React from 'react';
import { View, ViewStyle } from 'react-native';
import { radii, section, space, useTheme } from '../theme';
import { Txt } from './Txt';

/** 화면 안 덩어리 하나: 제목(작은 회색) + 내용. */
export function Section({ title, first, children, style, right }: { title?: string; first?: boolean; children: React.ReactNode; style?: ViewStyle; right?: React.ReactNode }) {
  return (
    <View style={[{ gap: section.gap, marginTop: first ? 0 : section.marginTop - space.lg }, style]}>
      {title ? (
        <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: space.xs }}>
          <Txt v="label" tone="sub" accessibilityRole="header">{title}</Txt>
          {right}
        </View>
      ) : null}
      {children}
    </View>
  );
}

/** 탭 화면 제목 줄: 높이 48 고정. */
export function ScreenTitle({ title, right, sub }: { title: string; right?: React.ReactNode; sub?: string }) {
  return (
    <View style={{ minHeight: 48, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: space.sm }}>
      <View style={{ flex: 1 }}>
        <Txt v="title" accessibilityRole="header">{title}</Txt>
        {sub ? <Txt v="caption" tone="sub">{sub}</Txt> : null}
      </View>
      {right}
    </View>
  );
}

/** 작은 알약 배지(회색 기본). 오래된 값·닫힘·같은 건물 등. big: 15px(상태 카드 안처럼 햇빛 아래에서 읽혀야 할 때) */
export function Badge({ label, color, bg, big }: { label: string; color?: string; bg?: string; big?: boolean }) {
  const { c } = useTheme();
  return (
    <View style={{ alignSelf: 'flex-start', borderRadius: radii.pill, paddingHorizontal: space.sm, paddingVertical: space.xxs, backgroundColor: bg ?? c.surface }}>
      <Txt v={big ? 'callout' : 'caption'} color={color ?? c.textSub}>{label}</Txt>
    </View>
  );
}
