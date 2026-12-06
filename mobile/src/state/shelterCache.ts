/** 오프라인용 쉼터 목록(공개 시설 정보 1,045곳). 하루 한 번 받아 저장하고, 연결이 없으면 직선거리로 정렬해 쓴다(1차 리뷰 B9). */
import AsyncStorage from '@react-native-async-storage/async-storage';
import { api } from '../api/endpoints';
import type { Shelter } from '../api/types';

const KEY = 'shelters.all.v1';
let mem: Shelter[] | null = null;

export async function loadAllShelters(): Promise<Shelter[] | null> {
  if (mem) return mem;
  try {
    const raw = await AsyncStorage.getItem(KEY);
    if (raw) {
      const { t, items } = JSON.parse(raw) as { t: number; items: Shelter[] };
      mem = items;
      if (Date.now() - t < 24 * 3600 * 1000) return mem;
    }
  } catch {}
  try {
    const r = await api.allShelters();
    mem = r.items;
    AsyncStorage.setItem(KEY, JSON.stringify({ t: Date.now(), items: r.items })).catch(() => {});
  } catch {}
  return mem;
}

const R = 6371000;
export function haversine(a: { lat: number; lon: number }, b: { lat: number; lon: number }) {
  const toR = (d: number) => (d * Math.PI) / 180;
  const dLat = toR(b.lat - a.lat);
  const dLon = toR(b.lon - a.lon);
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(toR(a.lat)) * Math.cos(toR(b.lat)) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}

export function filterShelters(items: Shelter[], indoorOnly: boolean, workerOnly: boolean) {
  return items.filter((s) => (!indoorOnly || s.indoor === '실내') && (!workerOnly || s.kind === 'mobile_worker'));
}

export function nearestOffline(items: Shelter[], pos: { lat: number; lon: number }, n = 5): Shelter[] {
  return items
    .map((s) => ({ ...s, distance_m: Math.round(haversine(pos, s)), minutes: null, open_now: undefined }))
    .sort((a, b) => a.distance_m - b.distance_m)
    .slice(0, n);
}
