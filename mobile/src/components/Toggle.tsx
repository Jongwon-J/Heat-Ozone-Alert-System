import React from 'react';
import { Pressable, StyleSheet } from 'react-native';
import { iconSize, radii, space, stroke, useTheme } from '../theme';
import { Icon } from './Icon';
import { Txt } from './Txt';

/** 켜고 끄는 칩(알약 모양). 켜짐 = 연한 파랑 바탕 + 파랑 테두리 + 체크. */
export function Toggle({ label, on, onPress, pending }: { label: string; on: boolean; onPress: () => void; pending?: boolean }) {
  const { c } = useTheme();
  return (
    <Pressable
      accessibilityRole="switch"
      accessibilityState={{ checked: on, disabled: pending }}
      accessibilityLabel={pending ? `${label}, 준비 중` : label}
      disabled={pending}
      onPress={onPress}
      hitSlop={{ top: 4, bottom: 4 }}
      style={({ pressed }) => [
        styles.chip,
        on ? { borderColor: c.accent, backgroundColor: c.accentSoft } : { borderColor: c.lineStrong, backgroundColor: c.card },
        { opacity: pressed ? 0.85 : 1 },
      ]}
    >
      {on ? <Icon name="Check" color={c.accent} size={iconSize.sm} /> : null}
      <Txt v="label" color={on ? c.accent : pending ? c.disabled : c.text}>{pending ? `${label} · 준비 중` : label}</Txt>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  chip: { minHeight: 40, flexDirection: 'row', alignItems: 'center', gap: space.xs, paddingHorizontal: space.md + 2, borderRadius: radii.pill, borderWidth: stroke.focus },
});
