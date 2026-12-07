import { request } from './client';
import type { AppEvent, ByGuResponse, Meta, NearestResponse, Place, RouteResponse, Shelter, StatusResponse, Tomorrow, TravelMode } from './types';

const post = (body: unknown): RequestInit => ({ method: 'POST', body: JSON.stringify(body) });

export const api = {
  meta: () => request<Meta>('/v1/meta'),
  status: (gu?: string) => request<StatusResponse>(`/v1/status${gu ? `?gu=${encodeURIComponent(gu)}` : ''}`),
  tomorrow: () => request<Tomorrow>('/v1/forecast/tomorrow'),
  /** 좌표는 URL이 아닌 본문으로만 보낸다(서버·프록시 로그에 남지 않게) */
  nearest: (lat: number, lon: number, mode: TravelMode, indoorOnly: boolean, kinds: string[]) =>
    request<NearestResponse>('/v1/shelters/nearest', post({ lat, lon, mode, indoor_only: indoorOnly, kinds })),
  /** 현재 위치 → 서울 안인지·구·동·칸(100m). 좌표는 본문으로만 */
  locate: (lat: number, lon: number) => request<Place>('/v1/locate', post({ lat, lon })),
  /** 칸(100m 번호)과 쉼터 번호만 보낸다(좌표 아님) */
  route: (mode: 'walk' | 'car', cell: string, shelter: number) =>
    request<RouteResponse>(`/v1/route/${mode}?cell=${encodeURIComponent(cell)}&shelter=${shelter}`),
  /** 구 쉼터 목록(거리 순). cell(내 100m 칸)이 없으면 서버가 그 구 구청을 기준점으로 쓴다 */
  byGu: (gu: string, mode: TravelMode = 'walk', cell?: string | null) =>
    request<ByGuResponse>(`/v1/shelters/by-gu?gu=${encodeURIComponent(gu)}&mode=${mode}${cell ? `&cell=${encodeURIComponent(cell)}` : ''}`),
  allShelters: () => request<{ items: Shelter[] }>('/v1/shelters/all'),
  events: (gu: string, forecastGu: string | null, deviceId: string, mode: TravelMode, pos?: { lat: number; lon: number } | null) =>
    request<{ session: string; now: string; items: AppEvent[] }>('/v1/events', post({ gu, forecast_gu: forecastGu, device_id: deviceId, mode, ...(pos ?? {}) })),
  register: (b: { device_id: string; push_token: string | null; gu: string; forecast_gu: string | null; alerts: boolean; forecast: boolean; share_location: boolean; mode: TravelMode; lat?: number; lon?: number }) =>
    request<{ ok: boolean }>('/v1/devices', post(b)),
  demoStart: (secondsPerHour?: number, date?: string | null) => request<Meta>('/v1/demo/start', post({ seconds_per_hour: secondsPerHour ?? null, date: date ?? null })),
  demoStop: () => request<Meta>('/v1/demo/stop', post({})),
};
