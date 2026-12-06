import React, { createContext, useContext } from 'react';
import { neutral, Neutral, status, StatusPalette } from './colors';

export * from './colors';
export * from './typography';
export * from './spacing';

export type Theme = { c: Neutral; s: StatusPalette; fonts: boolean };

const Ctx = createContext<Theme>({ c: neutral, s: status, fonts: false });

/** fonts: Pretendard를 불러왔는지(실패·대기 중이면 시스템 글꼴) */
export function ThemeScope({ fonts = false, children }: { fonts?: boolean; children: React.ReactNode }) {
  return <Ctx.Provider value={{ c: neutral, s: status, fonts }}>{children}</Ctx.Provider>;
}

export const useTheme = () => useContext(Ctx);
