import React, { createContext, useContext } from 'react';
import { useColorScheme } from 'react-native';
import { neutral, Neutral, status, StatusPalette } from './colors';

export * from './colors';
export * from './typography';
export * from './spacing';

export type Theme = { dark: boolean; c: Neutral; s: StatusPalette; alert: boolean };

const Ctx = createContext<Theme>({ dark: false, c: neutral.light, s: status.light, alert: false });

/** alert=true 이면 경보 화면 팔레트(어두운 배경). */
export function ThemeScope({ alert, children }: { alert?: boolean; children: React.ReactNode }) {
  const scheme = useColorScheme();
  const dark = scheme === 'dark' || !!alert;
  const value: Theme = {
    dark,
    alert: !!alert,
    c: alert ? neutral.alert : dark ? neutral.dark : neutral.light,
    s: dark ? status.dark : status.light,
  };
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export const useTheme = () => useContext(Ctx);
