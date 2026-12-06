import React from 'react';
import { StyleSheet, View } from 'react-native';
import { clockOf, demoDateText } from '../logic/status';
import { useLive } from '../state/live';
import { iconSize, screenPad, space, useTheme } from '../theme';
import { Icon } from './Icon';
import { Txt } from './Txt';

/** 데모 모드(서버가 과거 자료를 재생 중)일 때 화면 맨 위에 항상 표시. */
export function DemoBanner() {
  const { meta } = useLive();
  const { c } = useTheme();
  if (!meta || meta.mode !== 'demo' || !meta.demo) return null;
  const d = meta.demo;
  const t = !d.running ? '재생 전' : d.phase === 'ended' ? '재생 끝' : `${d.phase === 'prev_evening' ? '전날 ' : ''}${clockOf(meta.now)}`;
  const text = `데모 · ${demoDateText(d.date)} · ${t}`;
  return (
    <View accessibilityRole="text" accessibilityLabel={`과거 자료 재생 데모, ${demoDateText(d.date)}, ${t}`} style={[styles.bar, { backgroundColor: c.banner }]}>
      <Icon name="History" color={c.onBanner} size={iconSize.sm} />
      <Txt v="label" color={c.onBanner}>{text}</Txt>
    </View>
  );
}

const styles = StyleSheet.create({
  bar: { flexDirection: 'row', alignItems: 'center', gap: space.sm, paddingHorizontal: screenPad, paddingVertical: space.sm },
});
