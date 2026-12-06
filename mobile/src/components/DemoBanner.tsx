import React from 'react';
import { StyleSheet, View } from 'react-native';
import { clockOf, demoDateText } from '../logic/status';
import { useLive } from '../state/live';
import { screenPad, space, useTheme } from '../theme';
import { Icon } from './Icon';
import { Txt } from './Txt';

/** 데모 모드(과거 자료 재생)일 때 화면 맨 위 한 줄. 눈에 띄되 차분하게(연한 파랑). */
export function DemoBanner() {
  const { meta } = useLive();
  const { c } = useTheme();
  if (!meta || meta.mode !== 'demo' || !meta.demo) return null;
  const d = meta.demo;
  const t = !d.running ? '재생 전' : d.phase === 'ended' ? '재생 끝' : `${d.phase === 'prev_evening' ? '전날 ' : ''}${clockOf(meta.now)}`;
  return (
    <View accessibilityRole="text" accessibilityLabel={`과거 자료 재생 데모, ${demoDateText(d.date)}, ${t}`} style={[styles.bar, { backgroundColor: c.accentSoft }]}>
      <Icon name="History" color={c.accent} size={16} />
      <Txt v="caption" color={c.accent}>{`데모 · ${demoDateText(d.date)} · ${t}`}</Txt>
    </View>
  );
}

const styles = StyleSheet.create({
  bar: { flexDirection: 'row', alignItems: 'center', gap: space.xs + 2, paddingHorizontal: screenPad, paddingVertical: space.xs + 2 },
});
