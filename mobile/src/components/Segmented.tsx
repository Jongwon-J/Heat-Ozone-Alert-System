import React from 'react';
import { Pressable, StyleSheet, View } from 'react-native';
import { radius, space, touch, useTheme } from '../theme';
import { Icon, IconName } from './Icon';
import { Txt } from './Txt';

export function Segmented<K extends string>({ items, value, onChange, label }: { items: { key: K; label: string; icon?: IconName }[]; value: K; onChange: (k: K) => void; label: string }) {
  const { c } = useTheme();
  return (
    <View accessibilityRole="radiogroup" accessibilityLabel={label} style={[styles.wrap, { borderColor: c.lineStrong }]}>
      {items.map((it, i) => {
        const on = it.key === value;
        return (
          <Pressable
            key={it.key}
            accessibilityRole="radio"
            accessibilityState={{ selected: on }}
            accessibilityLabel={it.label}
            onPress={() => onChange(it.key)}
            style={[styles.item, { backgroundColor: on ? c.accent : 'transparent' }, i > 0 && { borderLeftWidth: 1, borderLeftColor: c.lineStrong }]}
          >
            {it.icon ? <Icon name={it.icon} color={on ? c.onAccent : c.text} size={20} /> : null}
            <Txt v="label" color={on ? c.onAccent : c.text}>{it.label}</Txt>
          </Pressable>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { flexDirection: 'row', borderWidth: 1.5, borderRadius: radius, overflow: 'hidden' },
  item: { flex: 1, minHeight: touch, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: space.xs, paddingHorizontal: space.xs },
});
