import React from 'react';
import { StyleSheet, View } from 'react-native';
import { clockOf } from '../logic/status';
import { useLive } from '../state/live';
import { space, useTheme } from '../theme';
import { Icon } from './Icon';
import { Txt } from './Txt';

/** 데모 모드(서버가 과거 자료를 재생 중)일 때 화면 맨 위에 항상 표시. */
export function DemoBanner() {
  const { meta } = useLive();
  const { c } = useTheme();
  if (!meta || meta.mode !== 'demo' || !meta.demo) return null;
  const t = meta.demo.running ? ` · ${meta.demo.phase === 'prev_evening' ? '전날 ' : ''}${clockOf(meta.now)}` : ' · 시작 전';
  return (
    <View accessibilityRole="text" accessibilityLabel={`데모, ${meta.demo.label}${t}`} style={[styles.bar, { backgroundColor: c.banner }]}>
      <Icon name="Play" color={c.onBanner} size={18} />
      <Txt v="label" color={c.onBanner}>{`${meta.demo.label}${t}`}</Txt>
    </View>
  );
}

const styles = StyleSheet.create({
  bar: { flexDirection: 'row', alignItems: 'center', gap: space.sm, paddingHorizontal: 20, paddingVertical: space.sm },
});
