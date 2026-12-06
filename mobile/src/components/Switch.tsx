import React from 'react';
import { Platform, Switch as RNSwitch } from 'react-native';
import { useTheme } from '../theme';

/** 켜짐 = 파랑, 꺼짐 = 회색. */
export function Switch({ value, onChange }: { value: boolean; onChange: (v: boolean) => void }) {
  const { c } = useTheme();
  return (
    <RNSwitch
      value={value}
      onValueChange={onChange}
      trackColor={{ true: c.accent, false: c.lineStrong }}
      thumbColor={c.card}
      ios_backgroundColor={c.lineStrong}
      {...(Platform.OS === 'web' ? ({ activeThumbColor: c.card, activeTrackColor: c.accent } as object) : {})}
      accessibilityElementsHidden
      importantForAccessibility="no"
    />
  );
}
