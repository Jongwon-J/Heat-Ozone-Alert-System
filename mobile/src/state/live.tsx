/**
 * 실시간 연결: 서버 메타(데모 여부)·발령/해제 이벤트 폴링·기기 등록·알림 탭 이동.
 * - 데모: 3초마다 이벤트를 읽어 로컬 알림(Expo Go에서도 동작, 결정대기 11번). 서버는 데모 중 원격 푸시를 보내지 않음.
 * - 실서비스: 서버가 원격 푸시를 보내고, 앱은 열려 있을 때 60초마다 놓친 알림만 확인
 * - 이벤트 id로 중복 표시 방지(서버 id는 세션·구·날짜·시각·종류로 고정)
 * - 기기 등록은 성공할 때까지(연결이 돌아오면) 다시 시도, 푸시 토큰이 바뀌면 다시 등록
 * - 메타는 저장해 두어 오프라인이어도 데모 띠가 사라지지 않게
 */
import AsyncStorage from '@react-native-async-storage/async-storage';
import * as Notifications from 'expo-notifications';
import { router } from 'expo-router';
import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { AppState } from 'react-native';
import { ApiError } from '../api/client';
import { api } from '../api/endpoints';
import type { AppEvent, Meta, PreviewKind } from '../api/types';
import { takeNew } from '../logic/events';
import { demoPosition, lastPosition, setDemoPosition } from './location';
import { askNotification, cancelScheduled, notificationPermission, pushToken, scheduleLocal, setupNotifications, showLocal, supported } from './notifications';
import { usePlace } from './place';
import { showRoute } from './route';
import { useSettings } from './settings';

type Perm = 'granted' | 'denied' | 'undetermined';
/** ok: 서버 응답 받음, offline: 폰 인터넷이 끊김, server: 인터넷은 되는데 우리 서버에 닿지 않음 */
export type Conn = 'ok' | 'offline' | 'server';
type LiveCtx = {
  meta: Meta | null;
  metaChecked: boolean;      // 서버에 메타를 한 번이라도 물어봤는지(저장값 포함). 데모/실서비스를 모르는 동안 화면이 기다리게
  /** 화면 저장값(캐시) 이름 앞에 붙이는 말: 데모 날짜별·실서비스를 나눠 실제 현재 시각 값이 데모 화면에 섞이지 않게. 모르면 null */
  dataKey: string | null;
  online: boolean;
  conn: Conn;
  tick: number;              // 상태 화면 새로고침 신호(데모 가상 시각이 흐를 때 증가)
  banner: AppEvent | null;   // 앱 안 배너(웹·포그라운드용)
  dismissBanner: () => void;
  startDemo: (date?: string | null) => Promise<void>;
  stopDemo: () => Promise<void>;
  refreshMeta: () => Promise<unknown>;
  reRegister: () => void;
  notifPerm: Perm;
  refreshNotifPerm: () => Promise<void>;
  remotePush: boolean;       // 원격 푸시 토큰을 받았는지(앱이 꺼져 있어도 알림 가능)
  pauseDemo: () => Promise<void>;
  resumeDemo: () => Promise<void>;
  stepDemo: () => Promise<void>;
  restartDemo: () => Promise<void>;
  previewNotify: (kind: PreviewKind) => Promise<void>;
  /** 알림에 가까운 쉼터를 넣는지: 실사용은 설정값(기본 꺼짐), 데모 모드는 공개된 예시 위치를 쓰므로 늘 켜짐 */
  shelterInAlerts: boolean;
  /** 발령 알림 속 쉼터(홈 버튼 '알림 속 쉼터'). 해제 알림·구 변경이면 지운다. 유효한지(경보 중·가까움·열림)는 홈이 다시 본다 */
  alertShelter: AlertShelter | null;
};

export type AlertShelter = { id: number; name: string; lat: number; lon: number; gu: string };

const Ctx = createContext<LiveCtx>({
  meta: null, metaChecked: false, dataKey: null, online: true, conn: 'ok', tick: 0, banner: null, dismissBanner: () => {},
  startDemo: async () => {}, stopDemo: async () => {}, refreshMeta: async () => {}, reRegister: () => {},
  notifPerm: 'undetermined', refreshNotifPerm: async () => {}, remotePush: false,
  pauseDemo: async () => {}, resumeDemo: async () => {}, stepDemo: async () => {}, restartDemo: async () => {}, previewNotify: async () => {},
  shelterInAlerts: false,
  alertShelter: null,
});

/** 알림을 누른 곳(Provider 밖의 알림 응답 처리기 포함)에서 알림 속 쉼터를 기억하게 하는 연결 */
let rememberShelter: (s: AlertShelter | null) => void = () => {};
const shelterOf = (gu: unknown, d: Record<string, unknown>): AlertShelter | null =>
  d.sid != null && d.slat != null && d.slon != null
    ? { id: Number(d.sid), name: String(d.sname ?? ''), lat: Number(d.slat), lon: Number(d.slon), gu: String(gu ?? '') }
    : null;

const SEEN_KEY = 'seen.v1';
const META_KEY = 'meta.v1';
const HANDLED_KEY = 'handledResponse.v1';

/** 알림 data에 넣는 것: 종류·이벤트 id·가까운 쉼터(공개 시설 정보: 번호·이름·좌표) */
export function notifData(e: AppEvent): Record<string, unknown> {
  const n = e.nearest;
  return { kind: e.kind, eventId: e.id, gu: e.gu, ...(n?.id != null ? { sid: n.id, sname: n.name, slat: n.lat, slon: n.lon } : {}) };
}

/**
 * 알림을 눌렀을 때 갈 곳(탭 1번): 발령 + 쉼터 → 바로 지도 탭의 그 쉼터 도보 경로(뒤로 가기·'<'는 홈),
 * 쉼터가 없는 발령 → 홈, 예보 → 홈 '내일' 강조, 해제 → 홈
 */
export function routeForNotification(kind: unknown, data?: Record<string, unknown> | null) {
  const d = data ?? {};
  if (kind === 'issue') {
    const sh = shelterOf(d.gu, d);
    rememberShelter(sh);
    if (sh) return showRoute({ id: sh.id, lat: sh.lat, lon: sh.lon }, 'alert');
    router.push('/');
  } else if (kind === 'forecast') router.push({ pathname: '/', params: { focus: 'tomorrow' } });
  else {
    if (kind === 'release') rememberShelter(null);
    router.push('/');
  }
}

export function LiveProvider({ children }: { children: React.ReactNode }) {
  const { ready, s, update } = useSettings();
  const place = usePlace();
  const scheduled = useRef<{ ids: string[]; events: Set<string> }>({ ids: [], events: new Set() });
  const [schedTick, setSchedTick] = useState(0);
  const [meta, setMeta] = useState<Meta | null>(null);
  const [metaChecked, setMetaChecked] = useState(false);
  const autoStarted = useRef(false);
  const [conn, setConn] = useState<Conn>('ok');
  const online = conn === 'ok';
  const [tick, setTick] = useState(0);
  const [banner, setBanner] = useState<AppEvent | null>(null);
  const [alertShelter, setAlertShelter] = useState<AlertShelter | null>(null);
  rememberShelter = setAlertShelter;
  const [regTick, setRegTick] = useState(0);
  const [notifPerm, setNotifPerm] = useState<Perm>('undetermined');
  const [remotePush, setRemotePush] = useState(false);
  const seen = useRef<string[] | null>(null);
  const token = useRef<string | null>(null);
  const registeredSig = useRef<string | null>(null);
  const active = useRef(true);
  const seenGu = useRef<Set<string>>(new Set());    // 이 실행에서 이벤트를 한 번이라도 받은 구
  const regBusy = useRef(false);

  const refreshNotifPerm = useCallback(async () => {
    setNotifPerm(await notificationPermission().catch(() => 'undetermined' as Perm));
  }, []);

  useEffect(() => {
    setupNotifications();
    refreshNotifPerm();
    AsyncStorage.getItem(SEEN_KEY).then((raw) => (seen.current = raw ? JSON.parse(raw) : []));
    AsyncStorage.getItem(META_KEY).then((raw) => raw && setMeta((m) => m ?? JSON.parse(raw))).catch(() => {});
    const sub = AppState.addEventListener('change', (st) => {
      active.current = st === 'active';
      if (st === 'active') refreshNotifPerm();
    });
    if (!supported) return () => sub.remove();
    const resp = Notifications.addNotificationResponseReceivedListener((r) => {
      AsyncStorage.setItem(HANDLED_KEY, r.notification.request.identifier).catch(() => {});
      routeForNotification(r.notification.request.content.data?.kind, r.notification.request.content.data as Record<string, unknown>);
    });
    const tok = Notifications.addPushTokenListener(() => {
      token.current = null;           // 다음 등록 때 새 토큰을 받아 다시 등록
      setRegTick((t) => t + 1);
    });
    return () => {
      sub.remove();
      resp.remove();
      tok.remove();
    };
  }, [refreshNotifPerm]);

  const refreshMeta = useCallback(async (): Promise<Meta | null> => {
    try {
      const m = await api.meta();
      setMeta(m);
      setConn('ok');
      AsyncStorage.setItem(META_KEY, JSON.stringify(m)).catch(() => {});
      return m;
    } catch (e) {
      setConn(e instanceof ApiError && e.kind === 'offline' ? 'offline' : 'server');
      return null;
    } finally {
      setMetaChecked(true);
    }
  }, []);

  // 발표 데모: 서버가 데모 모드면 앱이 켜지자마자(이 실행에서 한 번) 데모 B를 12:40부터 재생. 별도 조작 없음
  useEffect(() => {
    if (!ready || autoStarted.current || meta?.mode !== 'demo' || !meta.demo?.presentation) return;
    autoStarted.current = true;
    const p = meta.demo.presentation;
    (async () => {
      try {
        setMeta(await api.demoStart(s.demoSecondsPerHour, p.date, p.start_time));
        setBanner(null);
      setAlertShelter(null);
        setSchedTick((t) => t + 1);
        setTick((t) => t + 1);
      } catch {
        autoStarted.current = false;      // 연결이 돌아오면 다시
      }
      if (supported && (await notificationPermission().catch(() => 'undetermined')) === 'undetermined') {
        await askNotification();
        refreshNotifPerm();
      }
    })();
  }, [ready, meta?.mode, meta?.demo?.presentation?.date]); // eslint-disable-line react-hooks/exhaustive-deps

  // 기기 등록(구·알림 설정·이동 수단·위치 공유). 같은 내용으로 성공했으면 다시 보내지 않고, 실패하면 연결이 돌아올 때 재시도.
  useEffect(() => {
    if (!ready || !s.gu || !s.onboarded || !online || regBusy.current) return;
    (async () => {
      regBusy.current = true;
      token.current = token.current ?? (await pushToken());
      setRemotePush(!!token.current);
      const pos = s.shareLocation ? lastPosition() : null;
      const body = { device_id: s.deviceId, push_token: token.current, gu: s.gu!, forecast_gu: s.workGu ?? s.lastGpsGu ?? s.gu, alerts: s.alerts, forecast: s.forecast,
        share_location: s.shareLocation && !!pos, mode: s.travelMode, ...(pos ?? {}) };
      const sig = JSON.stringify({ ...body, lat: undefined, lon: undefined, r: regTick });
      try {
        if (sig === registeredSig.current) return;
        await api.register(body);
        registeredSig.current = sig;
      } catch (e) {
        // 4xx(요청 자체가 틀림)는 같은 내용으로 다시 보내지 않는다. 연결 문제면 다음 연결 때 재시도.
        const st = (e as { status?: number }).status;
        registeredSig.current = st && st < 500 ? sig : null;
      } finally {
        regBusy.current = false;
      }
    })();
  }, [ready, s.gu, s.workGu, s.lastGpsGu, s.alerts, s.forecast, s.shareLocation, s.deviceId, s.onboarded, s.travelMode, regTick, online]);

  const demoRunning = !!meta?.demo?.running && meta.demo.phase !== 'ended';
  const interval = demoRunning ? 3000 : 60000;

  useEffect(() => {
    if (!ready) return;
    let stop = false;
    const loop = async () => {
      const m = await refreshMeta();
      if (stop) return;
      setTick((t) => t + 1);
      if (!s.gu || !active.current || seen.current == null) return;
      // 데모 시나리오의 구·예시 위치가 아직 적용되기 전이면 이번엔 묻지 않는다(다른 구 발령이 한도를 먼저 채우지 않게)
      const sc = m?.demo?.running ? m.demo.scenario : null;
      if (sc?.place && (!demoPosition() || (sc.gu && sc.gu !== s.gu))) return;
      try {
        // 알림 속 쉼터: 데모는 예시 위치(공개 좌표)로 늘 켜짐(shelterInAlerts), 실사용은 설정을 켰을 때만 위치를 보낸다
        const pos = demoPosition() ?? (s.shareLocation ? lastPosition() : null);
        const r = await api.events(s.gu, s.workGu ?? s.lastGpsGu ?? s.gu, s.deviceId, s.travelMode, pos);
        const { fresh, seen: next } = takeNew(r.items, seen.current);
        seen.current = next;
        AsyncStorage.setItem(SEEN_KEY, JSON.stringify(next)).catch(() => {});
        // 이 구의 첫 응답(앱을 켜거나 구를 바꾼 직후)은 90분 이내 이벤트만 알린다: 지난 발령·해제가 한꺼번에 울리지 않게
        const first = !seenGu.current.has(s.gu);
        seenGu.current.add(s.gu);
        const nowMs = Date.parse(r.now);
        const recent = (e: AppEvent) => !first || e.kind === 'forecast' || nowMs - Date.parse(e.at) <= 90 * 60 * 1000;
        const wanted = fresh.filter((e) => (e.kind === 'forecast' ? s.forecast : s.alerts) && recent(e));
        const last = wanted[wanted.length - 1];
        // 알림 속 쉼터: 사용자에게 실제로 보인 발령만 기억(누르지 않아도 홈 버튼에 쓰임), 해제·마감이 오면 지움
        for (const e of [...wanted, ...fresh.filter((x) => x.kind === 'release' || x.kind === 'close')]) {
          if (e.kind === 'issue' && e.nearest?.id != null && e.nearest.lat != null && e.nearest.lon != null) {
            setAlertShelter({ id: e.nearest.id, name: e.nearest.name, lat: e.nearest.lat, lon: e.nearest.lon, gu: e.gu });
          } else if (e.kind === 'release' || e.kind === 'close') setAlertShelter(null);
        }
        if (last) {
          setBanner(last);
          // 데모이거나 원격 푸시 토큰이 없으면 로컬 알림으로 보여 준다(데모 중 서버는 원격 푸시를 보내지 않음)
          // 데모 알림을 미리 예약해 두었으면(폰) 그 알림이 이미 떴으니 다시 띄우지 않는다
          if (demoRunning || !token.current) for (const e of wanted) if (!scheduled.current.events.has(e.id)) await showLocal(e.title, e.body, notifData(e));
        }
      } catch {}
    };
    loop();
    const id = setInterval(loop, interval);
    return () => {
      stop = true;
      clearInterval(id);
    };
  }, [ready, s.gu, s.workGu, s.lastGpsGu, s.deviceId, s.alerts, s.forecast, s.shareLocation, s.travelMode, interval, demoRunning, refreshMeta]);

  // 데모: GPS 대신 시나리오 예시 위치, 보이는 구도 시나리오 구로. 데모가 끝나면 GPS로 돌아간다
  const scen = meta?.demo?.running ? meta.demo.scenario ?? null : null;
  const scenPlace = scen?.place ?? null;
  const beforeDemo = useRef<{ gu: string | null; guSource: typeof s.guSource } | null>(null);
  useEffect(() => {
    const cur = demoPosition();
    const next = scenPlace ? { lat: scenPlace.lat, lon: scenPlace.lon } : null;
    if (cur?.lat === next?.lat && cur?.lon === next?.lon) return;
    setDemoPosition(next);
    if (next && scen?.gu) {
      if (!beforeDemo.current) beforeDemo.current = { gu: s.gu, guSource: s.guSource };
      update({ gu: scen.gu, guSource: 'gps' });
    } else if (!next && beforeDemo.current) {
      update(beforeDemo.current);       // 데모가 끝나면 원래 고른 구로
      beforeDemo.current = null;
    }
    // GPS 위치 확인이 진행 중이면 그 결과를 기다린 뒤 한 번 더(데모 위치로 덮어쓰기)
    place.refresh({ ask: false, force: true }).then(() => place.refresh({ ask: false, force: true }));
  }, [scenPlace?.lat, scenPlace?.lon]); // eslint-disable-line react-hooks/exhaustive-deps

  // 데모(폰): 하루 알림을 로컬 알림으로 미리 예약해 앱이 백그라운드여도 뜨게. 멈추면 취소, 다음 시각·처음부터면 다시 예약
  const demoSession = meta?.demo?.running ? meta.demo.session : null;
  const demoPaused = !!meta?.demo?.paused;
  useEffect(() => {
    if (!supported || !ready) return;
    let alive = true;
    (async () => {
      const old = scheduled.current.ids;
      scheduled.current = { ids: [], events: scheduled.current.events };
      await cancelScheduled(old);
      if (!demoSession || demoPaused || !s.gu || !s.alerts) return;
      try {
        const r = await api.demoSchedule(s.gu, s.travelMode, demoPosition() ?? lastPosition());
        if (!alive) return;
        const ids: string[] = [];
        for (const e of r.items) {
          const id = await scheduleLocal(e.title, e.body, notifData(e), e.fire_in);
          if (id) ids.push(id);
          scheduled.current.events.add(e.id);
        }
        scheduled.current.ids = ids;
      } catch {}
    })();
    return () => {
      alive = false;
    };
  }, [ready, demoSession, demoPaused, s.gu, s.alerts, s.travelMode, schedTick]);

  const demoAction = useCallback(async (fn: () => Promise<Meta>) => {
    try {
      setMeta(await fn());
      setSchedTick((t) => t + 1);
      setTick((t) => t + 1);
    } catch {
      refreshMeta();
    }
  }, [refreshMeta]);

  const previewNotify = useCallback(async (kind: PreviewKind) => {
    const e = await api.preview(kind, s.travelMode);
    setBanner(e);
    await showLocal(e.title, e.body, notifData(e));
  }, [s.travelMode]);

  const startDemo = useCallback(async (date?: string | null) => {
    try {
      setMeta(await api.demoStart(s.demoSecondsPerHour, date ?? s.demoDate));
      setBanner(null);
      setAlertShelter(null);
    } catch (e) {
      refreshMeta();
      throw e;
    }
  }, [s.demoSecondsPerHour, s.demoDate, refreshMeta]);
  const stopDemo = useCallback(async () => {
    try {
      setMeta(await api.demoStop());
      setBanner(null);
      setAlertShelter(null);
    } catch (e) {
      refreshMeta();
      throw e;
    }
  }, [refreshMeta]);

  const pres = meta?.demo?.presentation ?? null;
  const restartDemo = useCallback(() => demoAction(() => {
    setBanner(null);
    setAlertShelter(null);
    const date = meta?.demo?.date ?? s.demoDate;
    // 발표 데모 날짜면 처음부터 = 12:40, 다른 시나리오는 전날 저녁부터
    return api.demoStart(s.demoSecondsPerHour, date, pres && pres.date === date ? pres.start_time : null);
  }), [demoAction, meta?.demo?.date, s.demoDate, s.demoSecondsPerHour, pres]);
  const dataKey = !metaChecked && !meta ? null : meta?.mode === 'demo' ? `demo:${meta.demo?.date ?? ''}` : 'live';
  const shelterInAlerts = meta?.mode === 'demo' || s.shareLocation;
  // 보는 구가 바뀌면(데모 시작·끝 포함) 다른 구의 알림 속 쉼터는 지운다
  useEffect(() => {
    setAlertShelter((a) => (a && a.gu !== s.gu ? null : a));
  }, [s.gu]);

  const value = useMemo(
    () => ({ meta, metaChecked, dataKey, online, conn, tick, banner, dismissBanner: () => setBanner(null), startDemo, stopDemo, refreshMeta,
      reRegister: () => setRegTick((t) => t + 1), notifPerm, refreshNotifPerm, remotePush,
      pauseDemo: () => demoAction(api.demoPause), resumeDemo: () => demoAction(api.demoResume), stepDemo: () => demoAction(api.demoStep),
      restartDemo, previewNotify, shelterInAlerts, alertShelter }),
    [meta, metaChecked, dataKey, shelterInAlerts, alertShelter, restartDemo, online, conn, tick, banner, startDemo, stopDemo, refreshMeta, notifPerm, refreshNotifPerm, remotePush, demoAction, previewNotify, s.demoSecondsPerHour, s.demoDate],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

/** 앱이 완전히 꺼진 상태에서 알림을 눌러 켜졌을 때(cold start)도 쉼터로 보낸다. 루트 레이아웃 안에서 쓴다. */
export function useColdStartNotification() {
  const last = supported ? Notifications.useLastNotificationResponse() : null;
  useEffect(() => {
    if (!last) return;
    const id = last.notification.request.identifier;
    AsyncStorage.getItem(HANDLED_KEY).then((h) => {
      if (h === id) return;
      AsyncStorage.setItem(HANDLED_KEY, id).catch(() => {});
      setTimeout(() => routeForNotification(last.notification.request.content.data?.kind, last.notification.request.content.data as Record<string, unknown>), 0);
    });
  }, [last]);
}

export const useLive = () => useContext(Ctx);
