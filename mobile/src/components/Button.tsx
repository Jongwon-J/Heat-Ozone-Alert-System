import React from 'react';
import { Pressable, StyleSheet, View } from 'react-native';
import { radius, space, touch, useTheme } from '../theme';
import { Icon, IconName } from './Icon';
import { Txt } from './Txt';

type Props = {
  label: string;
  sub?: string;
  onPress: () => void;
  kind?: 'primary' | 'secondary';
  icon?: IconName;
  big?: boolean;
  bg?: string;
  fg?: string;
  disabled?: boolean;
  a11yHint?: string;
  a11yLabel?: string;
};

/** 같은 종류 버튼은 같은 모양: 모서리 8, 그림자 없음, 최소 48dp(주요 버튼 64dp). */
export function Button({ label, sub, onPress, kind = 'primary', icon, big, bg, fg, disabled, a11yHint, a11yLabel }: Props) {
  const { c } = useTheme();
  // 비활성은 투명도 대신 회색 바탕·회색 글자(대비 유지, 2차 리뷰 C10)
  const back = disabled ? c.surface : kind === 'primary' ? bg ?? c.accent : 'transparent';
  const fore = disabled ? c.disabled : kind === 'primary' ? fg ?? c.onAccent : fg ?? c.text;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={a11yLabel ?? (sub ? `${label}, ${sub}` : label)}
      accessibilityHint={a11yHint}
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        styles.base,
        { minHeight: big ? 64 : touch, backgroundColor: back, opacity: pressed && !disabled ? 0.8 : 1 },
        kind === 'secondary' && { borderWidth: 1.5, borderColor: fg ?? c.lineStrong },
      ]}
    >
      {icon ? <Icon name={icon} color={fore} /> : null}
      <View style={styles.text}>
        <Txt v={big ? 'heading' : 'label'} color={fore} style={{ textAlign: 'center' }}>{label}</Txt>
        {sub ? <Txt v="body" color={fore}>{sub}</Txt> : null}
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  base: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', borderRadius: radius, paddingHorizontal: space.lg, paddingVertical: space.sm, gap: space.sm },
  text: { alignItems: 'center' },
});
