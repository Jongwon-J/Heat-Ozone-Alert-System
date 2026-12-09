/** 지도 색칠 규칙(카카오 지도·SVG 대체 지도 공용). 최근 측정값 기준, 값이 없을 때만 '정보 없음'. */
import type { GuStatus } from '../api/types';
import { mapFill, mapLine } from '../theme/colors';
import type { StateKey } from '../theme/colors';

export type Layer = 'overlap' | 'ozone' | 'heat';

/** 토글 기준으로 본 구 상태. 오존 토글은 오존 나쁨/안전, 폭염 토글은 폭염 특보/안전만 쓴다. */
export function layerKey(g: GuStatus | undefined, layer: Layer, warn: boolean, warnKnown = true): StateKey {
  if (!g) return 'unknown';
  if (layer === 'overlap') return g.state;
  if (layer === 'ozone') return g.ozone.ppm == null ? 'unknown' : g.state === 'blind' || g.state === 'compound' ? 'blind' : 'safe';
  if (!warnKnown) return 'unknown';
  return warn ? 'heat' : 'safe';
}

export const isDanger = (k: StateKey) => k === 'heat' || k === 'blind' || k === 'compound';

/**
 * 구 하나를 어떻게 그릴지. 안전 구는 채우지 않고 얇은 회색 선만(배경 지도 글자가 그대로 읽히게),
 * 정보 없음은 점선만, 위험한 구만 반투명으로 채우고 큰 상태 아이콘을 단다.
 */
export type PolyStyle = { fill: string | null; stroke: string; strokeWeight: number; dashed: boolean; icon: StateKey | null };
export function polyStyle(k: StateKey): PolyStyle {
  if (isDanger(k)) return { fill: mapFill[k], stroke: mapFill[k], strokeWeight: 2, dashed: false, icon: k };
  if (k === 'unknown') return { fill: null, stroke: mapLine.unknown, strokeWeight: 1.5, dashed: true, icon: null };
  return { fill: null, stroke: mapLine.safe, strokeWeight: 1, dashed: false, icon: null };
}

/** 범례: 토글마다 그 기준에 나오는 칸만. 이름은 상태 이름과 같게. */
const ALL: { k: StateKey; t: string }[] = [
  { k: 'safe', t: '안전' },
  { k: 'heat', t: '폭염 특보' },
  { k: 'blind', t: '오존 나쁨' },
  { k: 'compound', t: '폭염 특보 · 오존 나쁨' },
  { k: 'unknown', t: '정보 없음' },
];
export const LEGEND = ALL;
export function legendFor(layer: Layer): { k: StateKey; t: string }[] {
  if (layer === 'ozone') return ALL.filter((l) => l.k === 'blind' || l.k === 'safe' || l.k === 'unknown');
  if (layer === 'heat') return ALL.filter((l) => l.k === 'heat' || l.k === 'safe' || l.k === 'unknown');
  return ALL;
}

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
