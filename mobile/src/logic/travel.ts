import type { Shelter, TravelCfg, TravelMode } from '../api/types';

export const MODE_LABEL: Record<TravelMode, string> = { walk: '도보', moto: '오토바이', car: '자동차' };

export function distanceText(m: number | undefined | null): string {
  if (m == null) return '';
  return m < 1000 ? `${Math.round(m / 10) * 10}m` : `${(m / 1000).toFixed(1)}km`;
}

/**
 * 목록 오른쪽 큰 글자: 시간이 있으면 '도보 6분', 속도 근거가 없으면 거리만 '1.2km'.
 * provisional=true면 화면에 '임시값'을 붙인다.
 */
export function travelMain(s: Pick<Shelter, 'minutes' | 'distance_m' | 'provisional'>, mode: TravelMode, straight = false) {
  if (straight) return { main: `직선 ${distanceText(s.distance_m)}`, provisional: false, distanceOnly: true };
  if (s.minutes != null) return { main: `${MODE_LABEL[mode]} ${s.minutes}분`, provisional: !!s.provisional, distanceOnly: false };
  return { main: `도로 ${distanceText(s.distance_m)}`, provisional: false, distanceOnly: true };
}

export function travelNote(mode: TravelMode, cfg: TravelCfg | undefined): string | null {
  if (!cfg) return null;
  if (mode === 'walk') return '도보 시간은 분당 80m로 계산했어요';
  if (cfg.m_per_min == null) return '오토바이 속도는 공식 자료가 없어 도로 거리만 보여 드려요';
  return `자동차 시간은 임시값이에요(${cfg.source.replace(/\s*\(.*\)$/, '')})`;
}

export function hoursText(h: Shelter['hours']): string {
  if (!h || (!h.days && !h.start)) return '운영시간 준비 중';
  const days = (h.days ?? '').replace(/,/g, '·');
  const wk = days === '월·화·수·목·금' ? '평일' : days === '월·화·수·목·금·토·일' ? '매일' : days;
  if (h.start === '00:00' && h.end === '24:00') return `${wk} 24시간`;
  return `${wk} ${h.start ?? ''}~${h.end ?? ''}`.trim();
}

export function indoorText(v: Shelter['indoor']): string {
  return v ?? '실내·야외 확인 중';
}

/** 지금 열었는지 표시(운영시간 자료 기준, 공휴일 미반영) */
export function openText(v: boolean | null | undefined): string {
  if (v === true) return '지금 열림';
  if (v === false) return '지금 닫힘';
  return '운영 확인 필요';
}
