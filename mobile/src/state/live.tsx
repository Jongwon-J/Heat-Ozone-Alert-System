/**
 * 실시간 연결: 서버 메타(데모 여부)·발령/해제 이벤트 폴링·기기 등록·알림 탭 이동.
 * - 데모: 3초마다 이벤트를 읽어 로컬 알림(Expo Go에서도 동작, 결정대기 11번)
 * - 실서비스: 서버가 원격 푸시를 보내고, 앱은 열려 있을 때 60초마다 놓친 알림만 확인
 * - 이벤트 id로 중복 표시 방지(서버 id는 세션·구·날짜·시각·종류로 고정)
 */
import AsyncStorage from '@react-native-async-storage/async-storage';
import * as Notifications from 'expo-notifications';
import { router } from 'expo-router';
import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { AppState } from 'react-native';
import { api } from '../api/endpoints';
import type { AppEvent, Meta } from '../api/types';
import { takeNew } from '../logic/events';
import { lastPosition } from './location';
import { pushToken, setupNotifications, showLocal, supported } from './notifications';
import { useSettings } from './settings';

type LiveCtx = {
  meta: Meta | null;
  online: boolean;
  tick: number;              // 상태 화면 새로고침 신호(데모 가상 시각이 흐를 때 증가)
  banner: AppEvent | null;   // 앱 안 배너(웹·포그라운드용)
  dismissBanner: () => void;
  startDemo: () => Promise<void>;
  stopDemo: () => Promise<void>;
  refreshMeta: () => Promise<void>;
  /** 새 위치를 얻었을 때(위치 공유 켬) 서버에 칸 번호 갱신 */
  reRegister: () => void;
};

const Ctx = createContext<LiveCtx>({
  meta: null, online: true, tick: 0, banner: null, dismissBanner: () => {},
  startDemo: async () => {}, stopDemo: async () => {}, refreshMeta: async () => {}, reRegister: () => {},
});

const SEEN_KEY = 'seen.v1';

export function LiveProvider({ children }: { children: React.ReactNode }) {
  const { ready, s } = useSettings();
  const [meta, setMeta] = useState<Meta | null>(null);
  const [online, setOnline] = useState(true);
  const [tick, setTick] = useState(0);
  const [banner, setBanner] = useState<AppEvent | null>(null);
  const [regTick, setRegTick] = useState(0);
  const seen = useRef<string[] | null>(null);
  const token = useRef<string | null>(null);
  const active = useRef(true);

  useEffect(() => {
    setupNotifications();
    AsyncStorage.getItem(SEEN_KEY).then((raw) => (seen.current = raw ? JSON.parse(raw) : []));
    const sub = AppState.addEventListener('change', (st) => (active.current = st === 'active'));
    if (!supported) return () => sub.remove();
    const resp = Notifications.addNotificationResponseReceivedListener((r) => {
      const kind = r.notification.request.content.data?.kind;
      router.push(kind === 'forecast' ? '/' : { pathname: '/shelters', params: { from: 'alert' } });
    });
    return () => {
      sub.remove();
      resp.remove();
    };
  }, []);

  const refreshMeta = useCallback(async () => {
    try {
      setMeta(await api.meta());
      setOnline(true);
    } catch {
      setOnline(false);
    }
  }, []);

  // 기기 등록(구·알림 설정·위치 공유). 위치 공유가 꺼져 있으면 좌표를 보내지 않는다.
  useEffect(() => {
    if (!ready || !s.gu || !s.onboarded) return;
    (async () => {
      token.current = token.current ?? (await pushToken());
      const pos = s.shareLocation ? lastPosition() : null;
      api.register({ device_id: s.deviceId, push_token: token.current, gu: s.gu!, alerts: s.alerts, forecast: s.forecast,
        share_location: s.shareLocation && !!pos, ...(pos ?? {}) }).catch(() => {});
    })();
  }, [ready, s.gu, s.alerts, s.forecast, s.shareLocation, s.deviceId, s.onboarded, regTick]);

  const demoRunning = !!meta?.demo?.running;
  const interval = demoRunning ? 3000 : 60000;

  useEffect(() => {
    if (!ready) return;
    let stop = false;
    const loop = async () => {
      await refreshMeta();
      if (stop) return;
      setTick((t) => t + 1);
      if (!s.gu || !active.current || seen.current == null) return;
      try {
        const pos = s.shareLocation ? lastPosition() : null;
        const r = await api.events(s.gu, s.deviceId, pos);
        const { fresh, seen: next } = takeNew(r.items, seen.current);
        seen.current = next;
        AsyncStorage.setItem(SEEN_KEY, JSON.stringify(next)).catch(() => {});
        const wanted = fresh.filter((e) => (e.kind === 'forecast' ? s.forecast : s.alerts));
        const last = wanted[wanted.length - 1];
        if (last) {
          setBanner(last);
          // 데모이거나 원격 푸시 토큰이 없으면 로컬 알림으로 보여 준다(원격 푸시와 겹치지 않게)
          if (demoRunning || !token.current) for (const e of wanted) await showLocal(e.title, e.body, { kind: e.kind, eventId: e.id });
        }
      } catch {}
    };
    loop();
    const id = setInterval(loop, interval);
    return () => {
      stop = true;
      clearInterval(id);
    };
  }, [ready, s.gu, s.deviceId, s.alerts, s.forecast, s.shareLocation, interval, demoRunning, refreshMeta]);

  const startDemo = useCallback(async () => {
    setMeta(await api.demoStart(s.demoSecondsPerHour));
    setBanner(null);
  }, [s.demoSecondsPerHour]);
  const stopDemo = useCallback(async () => {
    setMeta(await api.demoStop());
    setBanner(null);
  }, []);

  const value = useMemo(
    () => ({ meta, online, tick, banner, dismissBanner: () => setBanner(null), startDemo, stopDemo, refreshMeta, reRegister: () => setRegTick((t) => t + 1) }),
    [meta, online, tick, banner, startDemo, stopDemo, refreshMeta],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export const useLive = () => useContext(Ctx);
