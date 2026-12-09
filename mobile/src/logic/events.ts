import type { AppEvent } from '../api/types';

export const SEEN_CAP = 300;

/** 처음 보는 이벤트만 골라내고 '본 목록'을 갱신한다(중복 알림 방지). */
export function takeNew(events: AppEvent[], seen: string[]): { fresh: AppEvent[]; seen: string[] } {
  const set = new Set(seen);
  const fresh = events.filter((e) => !set.has(e.id));
  const next = [...seen, ...fresh.map((e) => e.id)].slice(-SEEN_CAP);
  return { fresh, seen: next };
}
