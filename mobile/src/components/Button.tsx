import React from 'react';
import { Pressable, StyleSheet, View } from 'react-native';
import { iconSize, radii, space, touch, useTheme } from '../theme';
import { Icon, IconName } from './Icon';
import { Txt } from './Txt';

type Props = {
  label: string;
  onPress: () => void;
  onLongPress?: () => void;
  /** primary: 화면의 주요 실행 1개만(파랑 채움) / secondary: 옅은 회색 / ghost: 파란 글자만 */
  kind?: 'primary' | 'secondary' | 'ghost';
  icon?: IconName;
  big?: boolean;
  small?: boolean;
  disabled?: boolean;
  a11yHint?: string;
  a11yLabel?: string;
  fg?: string;
  bg?: string;
};

export function Button({ label, onPress, onLongPress, kind = 'secondary', icon, big, small, disabled, a11yHint, a11yLabel, fg, bg }: Props) {
  const { c } = useTheme();
  const back = disabled ? c.surface : bg ?? (kind === 'primary' ? c.accent : kind === 'secondary' ? c.surface : 'transparent');
  const fore = disabled ? c.disabled : fg ?? (kind === 'primary' ? c.onAccent : kind === 'ghost' ? c.accent : c.text);
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={a11yLabel ?? label}
      accessibilityHint={a11yHint}
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress}
      onLongPress={onLongPress}
      hitSlop={small ? { top: 4, bottom: 4 } : undefined}
      style={({ pressed }) => [
        styles.base,
        { minHeight: big ? 56 : small ? 40 : touch, paddingHorizontal: small ? space.md : space.lg, backgroundColor: back, opacity: pressed && !disabled ? 0.85 : 1 },
      ]}
    >
      {icon ? <Icon name={icon} color={fore} size={small ? iconSize.sm : iconSize.md} /> : null}
      <View>
        <Txt v={big ? 'bodyLg' : 'label'} color={fore} style={[{ textAlign: 'center' }, big && { fontWeight: '700' }]}>{label}</Txt>
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  base: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', borderRadius: radii.control, gap: space.sm },
});
