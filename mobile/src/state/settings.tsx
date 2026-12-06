/** 사용자 설정(AsyncStorage). 위치는 여기에 저장하지 않는다. */
import AsyncStorage from '@react-native-async-storage/async-storage';
import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { setApiBase } from '../api/client';
import type { TravelMode } from '../api/types';

export type Settings = {
  onboarded: boolean;
  gu: string | null;           // 지금 보여 주는 구(GPS로 자동, 눌러서 직접 바꿀 수 있음)
  guSource: 'gps' | 'manual';  // manual이면 GPS가 구를 바꾸지 않는다('현재 위치로'를 누를 때까지)
  lastGpsGu: string | null;    // 마지막으로 GPS로 잡힌 구(위치 좌표는 저장하지 않음)
  workGu: string | null;       // 주로 일하는 구(전날 19시 예보 알림용, 선택). 없으면 lastGpsGu
  shareLocation: boolean;
  alerts: boolean;
  forecast: boolean;
  apiUrl: string | null;
  deviceId: string;
  demoSecondsPerHour: number;
  travelMode: TravelMode;      // 주로 쓰는 이동 수단
  demoDate: string | null;
};

const KEY = 'settings.v1';
const newId = () => `d${Date.now().toString(36)}${Math.random().toString(36).slice(2, 10)}`;
const DEFAULTS: Settings = { onboarded: false, gu: null, guSource: 'gps', lastGpsGu: null, workGu: null, shareLocation: false, alerts: true, forecast: true, apiUrl: null, deviceId: '', demoSecondsPerHour: 20, travelMode: 'walk', demoDate: null };

type Ctx = { ready: boolean; s: Settings; update: (p: Partial<Settings>) => void };
const SettingsCtx = createContext<Ctx>({ ready: false, s: DEFAULTS, update: () => {} });

export function SettingsProvider({ children }: { children: React.ReactNode }) {
  const [s, setS] = useState<Settings>(DEFAULTS);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    AsyncStorage.getItem(KEY)
      .then((raw) => {
        const v = { ...DEFAULTS, ...(raw ? (JSON.parse(raw) as Partial<Settings>) : {}) };
        if ((v.travelMode as string) === 'moto') v.travelMode = 'car';     // 오토바이 삭제(이전 설정 옮기기)
        if (!v.deviceId) v.deviceId = newId();
        setApiBase(v.apiUrl);
        setS(v);
      })
      .catch(() => setS({ ...DEFAULTS, deviceId: newId() }))
      .finally(() => setReady(true));
  }, []);
  const update = useCallback((p: Partial<Settings>) => {
    setS((prev) => {
      const next = { ...prev, ...p };
      if ('apiUrl' in p) setApiBase(next.apiUrl);
      AsyncStorage.setItem(KEY, JSON.stringify(next)).catch(() => {});
      return next;
    });
  }, []);
  const value = useMemo(() => ({ ready, s, update }), [ready, s, update]);
  return <SettingsCtx.Provider value={value}>{children}</SettingsCtx.Provider>;
}

export const useSettings = () => useContext(SettingsCtx);
