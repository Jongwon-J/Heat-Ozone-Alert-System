import React from 'react';
import { View, ViewStyle } from 'react-native';
import { section, space } from '../theme';
import { Txt } from './Txt';

/** 화면 안 덩어리 하나: 위 간격 32, 제목과 내용 사이 8. 제목은 모든 화면에서 같은 모양(label·보조색). */
export function Section({ title, first, children, style }: { title?: string; first?: boolean; children: React.ReactNode; style?: ViewStyle }) {
  return (
    <View style={[{ gap: section.gap, marginTop: first ? 0 : section.marginTop - space.lg }, style]}>
      {title ? <Txt v="label" tone="sub" accessibilityRole="header">{title}</Txt> : null}
      {children}
    </View>
  );
}

/** 탭 화면 제목 줄: 높이 48 고정(오른쪽 버튼이 있든 없든 제목 위치가 같게). */
export function ScreenTitle({ title, right }: { title: string; right?: React.ReactNode }) {
  return (
    <View style={{ minHeight: 48, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}>
      <Txt v="title" accessibilityRole="header">{title}</Txt>
      {right}
    </View>
  );
}
