/**
 * 현재 위치 → 구·동(서울 100m 칸). 화면을 열 때·'위치 새로고침'을 누를 때만 한 번 조회(백그라운드 추적 없음).
 * 좌표는 메모리에만 두고 저장하지 않는다(설정에는 구 이름만). 구 표시는 GPS로 자동, 사용자가 직접 고르면 그 구를 유지.
 */
import React, { createContext, useCallback, useContext, useMemo, useRef, useState } from 'react';
import { api } from '../api/endpoints';
import { demoPosition, locateOnce, permissionState } from './location';
import { useSettings } from './settings';

export type PlaceStatus = 'idle' | 'locating' | 'ok' | 'outside' | 'denied' | 'error';
export type PlaceState = {
  status: PlaceStatus;
  gu: string | null;
  dong: string | null;
  cell: string | null;
  pos: { lat: number; lon: number } | null;
  at: number | null;        // 확인한 시각(ms)
};

type Ctx = PlaceState & {
  /** ask=true면 권한을 묻는다. force=true면 30분 안의 마지막 위치를 쓰지 않고 새로 잡는다. */
  refresh: (o?: { ask?: boolean; force?: boolean }) => Promise<PlaceState>;
};

const EMPTY: PlaceState = { status: 'idle', gu: null, dong: null, cell: null, pos: null, at: null };
const PlaceCtx = createContext<Ctx>({ ...EMPTY, refresh: async () => EMPTY });

export function PlaceProvider({ children }: { children: React.ReactNode }) {
  const { s, update } = useSettings();
  const [st, setSt] = useState<PlaceState>(EMPTY);
  const busy = useRef<Promise<PlaceState> | null>(null);
  const sRef = useRef(s);
  sRef.current = s;

  const refresh = useCallback(async (o: { ask?: boolean; force?: boolean } = {}) => {
    if (busy.current) return busy.current;
    const run = (async (): Promise<PlaceState> => {
      if (!o.ask && (await permissionState()) !== 'granted') {
        const next = { ...EMPTY, status: 'denied' as const };
        setSt(next);
        return next;
      }
      setSt((p) => ({ ...p, status: 'locating' }));
      const r = await locateOnce(!!o.ask, !!o.force);
      if (!r.ok) {
        const next = { ...EMPTY, status: r.reason === 'denied' ? ('denied' as const) : ('error' as const) };
        setSt(next);
        return next;
      }
      // 데모 중이면 늦게 끝난 GPS 결과 대신 데모 예시 위치(구가 오가며 알림이 두 번 세지지 않게)
      const pos = demoPosition() ?? { lat: r.lat, lon: r.lon };
      try {
        const p = await api.locate(pos.lat, pos.lon);
        const next: PlaceState = { status: p.in_seoul ? 'ok' : 'outside', gu: p.gu, dong: p.dong, cell: p.cell, pos, at: Date.now() };
        setSt(next);
        if (p.in_seoul && p.gu) {
          const cur = sRef.current;
          update({ lastGpsGu: p.gu, ...(cur.guSource === 'gps' || !cur.gu ? { gu: p.gu } : {}) });
        }
        return next;
      } catch {
        const next: PlaceState = { ...EMPTY, status: 'error', pos, at: Date.now() };
        setSt(next);
        return next;
      }
    })();
    busy.current = run;
    try {
      return await run;
    } finally {
      busy.current = null;
    }
  }, [update]);

  const value = useMemo(() => ({ ...st, refresh }), [st, refresh]);
  return <PlaceCtx.Provider value={value}>{children}</PlaceCtx.Provider>;
}

export const usePlace = () => useContext(PlaceCtx);
