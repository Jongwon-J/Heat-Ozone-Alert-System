import React from 'react';
import { Platform, Switch as RNSwitch } from 'react-native';
import { useTheme } from '../theme';

/** 켜짐 = 파랑, 꺼짐 = 회색. */
export function Switch({ value, onChange, disabled }: { value: boolean; onChange: (v: boolean) => void; disabled?: boolean }) {
  const { c } = useTheme();
  return (
    <RNSwitch
      value={value}
      onValueChange={onChange}
      disabled={disabled}
      trackColor={{ true: c.accent, false: c.lineStrong }}
      thumbColor={c.card}
      ios_backgroundColor={c.lineStrong}
      {...(Platform.OS === 'web' ? ({ activeThumbColor: c.card, activeTrackColor: c.accent } as object) : {})}
      accessibilityElementsHidden
      importantForAccessibility="no"
    />
  );
}
