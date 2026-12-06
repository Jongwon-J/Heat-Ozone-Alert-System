/** 지도 색칠 규칙(카카오 지도·SVG 대체 지도 공용). 최근 측정값 기준, 값이 없을 때만 '정보 없음'. */
import type { GuStatus } from '../api/types';
import type { StateKey } from '../theme/colors';

export type Layer = 'overlap' | 'ozone' | 'heat';

export function layerKey(g: GuStatus | undefined, layer: Layer, warn: boolean): StateKey {
  if (!g) return 'unknown';
  if (layer === 'overlap') return g.state;
  if (layer === 'ozone') return g.ozone.ppm == null ? 'unknown' : g.state === 'blind' || g.state === 'compound' ? 'blind' : 'safe';
  return warn ? 'heat' : 'safe';
}

/** 범례: 늘 다섯 칸(4상태 + 정보 없음). 이름은 상태 이름과 같게. */
export const LEGEND: { k: StateKey; t: string }[] = [
  { k: 'safe', t: '안전' },
  { k: 'heat', t: '폭염 특보' },
  { k: 'blind', t: '오존 나쁨' },
  { k: 'compound', t: '폭염 특보 · 오존 나쁨' },
  { k: 'unknown', t: '정보 없음' },
];

/** 지도 위 '언제 값인지': 가장 많이 쓰인 측정 시각. 지난 값이 섞였으면 그렇다고. */
export function measuredCaption(items: GuStatus[], today: string | undefined): string | null {
  const hs = items.filter((i) => i.ozone.label_hour != null);
  if (!hs.length) return null;
  const count: Record<string, number> = {};
  for (const i of hs) {
    const k = `${i.ozone.date && today && i.ozone.date < today ? '어제 ' : ''}${i.ozone.label_hour}시`;
    count[k] = (count[k] ?? 0) + 1;
  }
  const top = Object.entries(count).sort((a, b) => b[1] - a[1])[0][0];
  const stale = hs.some((i) => i.ozone.stale);
  return `오존 ${top} 측정${stale ? ' · 지난 값 포함' : ''}`;
}
