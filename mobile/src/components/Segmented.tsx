import React from 'react';
import { Pressable, StyleSheet, useWindowDimensions, View } from 'react-native';
import { iconSize, radii, space, stroke, touch, useTheme } from '../theme';
import { Icon, IconName } from './Icon';
import { Txt } from './Txt';

/** 여럿 중 하나. 선택 = 연한 파랑 바탕 + 파랑 테두리 + 체크(색만으로 구분하지 않기). */
export function Segmented<K extends string>({ items, value, onChange, label }: { items: { key: K; label: string; icon?: IconName }[]; value: K; onChange: (k: K) => void; label: string }) {
  const { c } = useTheme();
  const { fontScale } = useWindowDimensions();
  const stack = fontScale > 1.3;
  return (
    <View accessibilityRole="radiogroup" accessibilityLabel={label} style={[styles.wrap, { backgroundColor: c.surface }, stack && { flexDirection: 'column' }]}>
      {items.map((it) => {
        const on = it.key === value;
        return (
          <Pressable
            key={it.key}
            accessibilityRole="radio"
            accessibilityState={{ checked: on }}
            accessibilityLabel={it.label}
            onPress={() => onChange(it.key)}
            hitSlop={{ top: 2, bottom: 2 }}
            style={[styles.item, on ? { backgroundColor: c.accentSoft, borderColor: c.accent } : { borderColor: 'transparent' }]}
          >
            {on ? <Icon name="Check" color={c.accent} size={iconSize.sm} /> : it.icon ? <Icon name={it.icon} color={c.textSub} size={iconSize.sm} /> : null}
            <Txt v="label" color={on ? c.accent : c.text}>{it.label}</Txt>
          </Pressable>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { flexDirection: 'row', borderRadius: radii.control, padding: space.xs, gap: space.xs },
  item: { flex: 1, minHeight: touch - 4, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: space.xs, paddingHorizontal: space.xs,
    borderRadius: radii.control - 3, borderWidth: stroke.focus },
});
