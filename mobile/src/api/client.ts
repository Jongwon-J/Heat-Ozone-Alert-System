/**
 * API 클라이언트: 타임아웃·1회 재시도, 연결 실패 종류 구분.
 *
 * 서버 주소 결정 순서(apiBase)
 * 1. 숨은 메뉴에서 직접 넣은 주소
 * 2. EXPO_PUBLIC_API_URL(빌드·배포용)
 * 3. 개발 중이면 Metro(앱 화면을 내려 주는 개발 서버) 주소 그 자체. Metro가 /v1/… 요청을 컴퓨터의 API 서버(127.0.0.1:8000)로
 *    넘겨 준다(mobile/metro.config.js). 그래서 ':8000'을 붙이지 않는다. 터널(--tunnel, *.on.expo.app)이면 https.
 * 4. 그 밖에는 http://localhost:8000
 */
import Constants from 'expo-constants';
import * as Network from 'expo-network';
import { Platform } from 'react-native';

let override: string | null = null;
export const setApiBase = (url: string | null) => {
  override = url ? url.replace(/\/+$/, '') : null;
};

// Expo 터널(SDK 58: *.on.expo.app, 예전: *.exp.direct)과 ngrok
const TUNNEL_HOST = /(\.expo\.app|\.exp\.direct|\.ngrok\.io|\.ngrok-free\.app|\.ngrok\.app|\.ngrok-free\.dev)$/i;
const LOCAL_HOST = /^(localhost|\d{1,3}(\.\d{1,3}){3}|\[[0-9a-f:.]+\])$/i;

/** Metro 호스트(hostUri: 'host:port' 또는 터널 'xxx.exp.direct') → API를 부를 주소. 순수 함수(테스트용으로 내보냄). */
export function baseFromHostUri(hostUri: string | null | undefined): string | null {
  if (!hostUri) return null;
  const hp = hostUri.replace(/^[a-z]+:\/\//i, '').split('/')[0];
  const m = hp.match(/^(\[[^\]]+\]|[^:]+)(?::(\d+))?$/);
  if (!m) return null;
  const [, host, port] = m;
  if (TUNNEL_HOST.test(host) || port === '443') return `https://${host}`;
  // 포트 없는 인터넷 이름(터널 등)은 https, IP·localhost는 http
  if (!port || port === '80') return LOCAL_HOST.test(host) ? `http://${host}` : `https://${host}`;
  return `http://${host}:${port}`;
}

export type BaseSource = 'manual' | 'env' | 'metro' | 'default';
export function apiBaseInfo(): { base: string; source: BaseSource } {
  if (override) return { base: override, source: 'manual' };
  const env = process.env.EXPO_PUBLIC_API_URL;
  if (env) return { base: env.replace(/\/+$/, ''), source: 'env' };
  if (__DEV__) {
    if (Platform.OS === 'web' && typeof window !== 'undefined') return { base: window.location.origin, source: 'metro' };
    const b = baseFromHostUri(Constants.expoConfig?.hostUri);
    if (b) return { base: b, source: 'metro' };
  }
  return { base: 'http://localhost:8000', source: 'default' };
}
export const apiBase = () => apiBaseInfo().base;

/** kind: offline = 폰 인터넷이 끊김, server = 인터넷은 되는데 우리 서버에 닿지 않음, http = 서버가 오류로 답함 */
export type FailKind = 'offline' | 'server' | 'http';
export class ApiError extends Error {
  constructor(message: string, public status?: number, public kind: FailKind = 'http') {
    super(message);
  }
}

export const OFFLINE_TEXT = '인터넷 연결 없음';
export const SERVER_TEXT = '서버에 연결할 수 없어요';

/** 연결이 안 될 때: 폰 자체가 오프라인인지(기기 네트워크 상태) 확인해 종류를 나눈다 */
async function classify(): Promise<FailKind> {
  try {
    const n = await Network.getNetworkStateAsync();
    if (n.isConnected === false || n.isInternetReachable === false) return 'offline';
  } catch {}
  return 'server';
}

async function once<T>(path: string, init?: RequestInit, timeoutMs = 8000): Promise<T> {
  const ctl = new AbortController();
  const t = setTimeout(() => ctl.abort(), timeoutMs);
  let r: Response;
  try {
    r = await fetch(`${apiBase()}${path}`, { ...init, signal: ctl.signal, headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) } });
  } catch {
    const kind = await classify();
    throw new ApiError(kind === 'offline' ? OFFLINE_TEXT : SERVER_TEXT, undefined, kind);
  } finally {
    clearTimeout(t);
  }
  // Metro 프록시가 API 서버에 닿지 못하면 502(터널 앞단 오류 504 포함) → 서버 문제
  if (r.status === 502 || r.status === 503 || r.status === 504) throw new ApiError(SERVER_TEXT, r.status, 'server');
  if (!r.ok) throw new ApiError(`서버 응답 ${r.status}`, r.status, 'http');
  try {
    return (await r.json()) as T;
  } catch {
    // 터널·프록시가 HTML 오류 페이지를 준 경우
    throw new ApiError(SERVER_TEXT, r.status, 'server');
  }
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  try {
    return await once<T>(path, init);
  } catch (e) {
    if (e instanceof ApiError && e.kind === 'http' && e.status && e.status < 500) throw e;
    if (e instanceof ApiError && e.kind === 'offline') throw e;
    return once<T>(path, init);
  }
}

/** 숨은 메뉴의 연결 확인: /v1/health 응답 시간(ms) */
export async function ping(): Promise<{ ok: boolean; ms: number; kind?: FailKind; mode?: string }> {
  const t0 = Date.now();
  try {
    const r = await once<{ ok: boolean; mode: string }>('/v1/health', undefined, 6000);
    return { ok: !!r.ok, ms: Date.now() - t0, mode: r.mode };
  } catch (e) {
    return { ok: false, ms: Date.now() - t0, kind: e instanceof ApiError ? e.kind : 'server' };
  }
}
