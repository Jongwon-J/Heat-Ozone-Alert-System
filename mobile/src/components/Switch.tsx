import React from 'react';
import { Platform, Switch as RNSwitch } from 'react-native';
import { useTheme } from '../theme';

/** 토큰 색을 고정한 스위치(웹 기본 청록 금지, 1차 리뷰 C3). 켜짐 = 진한 중립(accent), 꺼짐 = 회색. */
export function Switch({ value, onChange }: { value: boolean; onChange: (v: boolean) => void }) {
  const { c } = useTheme();
  return (
    <RNSwitch
      value={value}
      onValueChange={onChange}
      trackColor={{ true: c.accent, false: c.lineStrong }}
      thumbColor={value ? c.bg : c.surface}
      ios_backgroundColor={c.lineStrong}
      {...(Platform.OS === 'web' ? ({ activeThumbColor: c.bg, activeTrackColor: c.accent } as object) : {})}
      accessibilityElementsHidden
      importantForAccessibility="no"
    />
  );
}
