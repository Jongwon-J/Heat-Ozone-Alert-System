/** API 클라이언트: 타임아웃·1회 재시도. 서버 주소는 설정 > EXPO_PUBLIC_API_URL > Expo 개발 서버 호스트:8000 순. */
import Constants from 'expo-constants';
import { Platform } from 'react-native';

let override: string | null = null;
export const setApiBase = (url: string | null) => {
  override = url ? url.replace(/\/+$/, '') : null;
};

export function apiBase(): string {
  if (override) return override;
  const env = process.env.EXPO_PUBLIC_API_URL;
  if (env) return env.replace(/\/+$/, '');
  if (Platform.OS === 'web' && typeof window !== 'undefined') return `${window.location.protocol}//${window.location.hostname}:8000`;
  const host = Constants.expoConfig?.hostUri?.split(':')[0];
  return `http://${host ?? 'localhost'}:8000`;
}

export class ApiError extends Error {
  constructor(message: string, public status?: number) {
    super(message);
  }
}

async function once<T>(path: string, init?: RequestInit, timeoutMs = 8000): Promise<T> {
  const ctl = new AbortController();
  const t = setTimeout(() => ctl.abort(), timeoutMs);
  try {
    const r = await fetch(`${apiBase()}${path}`, { ...init, signal: ctl.signal, headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) } });
    if (!r.ok) throw new ApiError(`서버 응답 ${r.status}`, r.status);
    return (await r.json()) as T;
  } catch (e) {
    if (e instanceof ApiError) throw e;
    throw new ApiError('서버에 연결하지 못했어요');
  } finally {
    clearTimeout(t);
  }
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  try {
    return await once<T>(path, init);
  } catch (e) {
    if (e instanceof ApiError && e.status && e.status < 500) throw e;
    return once<T>(path, init);
  }
}
