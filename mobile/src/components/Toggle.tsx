import React from 'react';
import { Pressable, StyleSheet } from 'react-native';
import { radius, space, touch, useTheme, stroke } from '../theme';
import { Icon } from './Icon';
import { Txt } from './Txt';

/** 켜고 끄는 칩. 켜짐은 색뿐 아니라 체크 아이콘으로도 표시. pending이면 '준비 중'으로 눌리지 않음. */
export function Toggle({ label, on, onPress, pending }: { label: string; on: boolean; onPress: () => void; pending?: boolean }) {
  const { c } = useTheme();
  return (
    <Pressable
      accessibilityRole="switch"
      accessibilityState={{ checked: on, disabled: pending }}
      accessibilityLabel={pending ? `${label}, 준비 중` : label}
      disabled={pending}
      onPress={onPress}
      style={({ pressed }) => [
        styles.chip,
        { borderColor: on ? c.accent : c.lineStrong, backgroundColor: on ? c.accent : 'transparent', opacity: pressed ? 0.8 : 1 },
        pending && { borderStyle: 'dashed' },
      ]}
    >
      {on ? <Icon name="Check" color={c.onAccent} size={20} /> : null}
      <Txt v="label" color={on ? c.onAccent : pending ? c.disabled : c.text}>{pending ? `${label} · 준비 중` : label}</Txt>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  chip: { minHeight: touch, flexDirection: 'row', alignItems: 'center', gap: space.xs, paddingHorizontal: space.md, borderRadius: radius, borderWidth: stroke.control },
});
