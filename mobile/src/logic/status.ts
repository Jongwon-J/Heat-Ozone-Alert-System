import type { StateKey } from '../theme/colors';

export const ALERT_STATES: StateKey[] = ['blind', 'compound'];
export const isAlertState = (s: StateKey) => ALERT_STATES.includes(s);

/**
 * 같은 구에서 상태가 '경보 아님 → 경보(사각지대·복합)'로 올라갈 때만 true. 홈 상태 카드 햅틱에 쓴다.
 * 처음 불러올 때(prev 없음)·구가 바뀔 때·경보끼리 바뀔 때·내려갈 때는 울리지 않는다.
 */
export function escalatedToAlert(prev: { gu: string; state: StateKey } | null, next: { gu: string; state: StateKey }): boolean {
  return !!prev && prev.gu === next.gu && !isAlertState(prev.state) && isAlertState(next.state);
}

/** 상태 → 라인 아이콘 이름(색만으로 전달하지 않기 위해 아이콘·글자를 함께 쓴다) */
export const STATE_ICON: Record<StateKey, 'CircleCheck' | 'Thermometer' | 'TriangleAlert' | 'OctagonAlert' | 'CircleHelp'> = {
  safe: 'CircleCheck',
  heat: 'Thermometer',
  blind: 'TriangleAlert',
  compound: 'OctagonAlert',
  unknown: 'CircleHelp',
};

/** '13시 측정' 같은 갱신 표시. label_hour는 측정 라벨(구간 끝). */
export function measuredAt(labelHour: number | null | undefined): string {
  if (labelHour == null) return '측정값 없음';
  return `${labelHour}시 측정`;
}

/** 마지막으로 받은 시각과 지금의 차이 → '방금' / 'n분 전' / 'n시간 전' */
export function ago(savedAtMs: number, nowMs: number): string {
  const m = Math.max(0, Math.floor((nowMs - savedAtMs) / 60000));
  if (m < 1) return '방금';
  if (m < 60) return `${m}분 전`;
  return `${Math.floor(m / 60)}시간 전`;
}

export function feelsLike(c: number | null | undefined): string {
  return c == null ? '체감온도 정보 없음' : `체감 ${Math.round(c)}℃`;
}

export function ozoneWord(grade: string | null | undefined): string {
  return grade ? `오존 ${grade}` : '오존 정보 없음';
}

/** 'HH:MM' 가상/실제 시각 표시 (ISO 문자열의 시:분을 그대로 쓴다 — 서버가 KST로 준다) */
export function clockOf(iso: string): string {
  const m = iso.match(/T(\d{2}):(\d{2})/);
  return m ? `${m[1]}:${m[2]}` : '';
}

const WD = ['일', '월', '화', '수', '목', '금', '토'];
/** '2024-06-14' → '2024년 6월 14일(금)' */
export function demoDateText(d: string): string {
  const [y, m, day] = d.split('-').map(Number);
  const w = new Date(Date.UTC(y, m - 1, day)).getUTCDay();
  return `${y}년 ${m}월 ${day}일(${WD[w]})`;
}

/**
 * 홈 버튼에 '알림 속 쉼터'를 쓸 수 있는지. 아니면 '가장 가까운 쉼터'로 돌아간다.
 * - 지금 보는 구의 발령에서 온 쉼터이고, 그 구가 아직 경보(위험) 상태일 것(해제되면 지움)
 * - 내 위치에서 2km 이내(다른 동네 예시 알림은 쓰지 않음)
 * - 지금 닫힌 곳이 아닐 것(쉼터 목록에서 '지금 닫힘'으로 확인된 경우)
 */
export function alertShelterValid(
  sh: { gu: string; lat: number; lon: number } | null,
  now: { gu: string | null; danger: boolean; pos: { lat: number; lon: number } | null; openNow?: boolean | null },
): boolean {
  if (!sh || !now.danger || sh.gu !== now.gu) return false;
  if (now.pos && Math.hypot((sh.lat - now.pos.lat) * 111, (sh.lon - now.pos.lon) * 88.4) > 2) return false;
  return now.openNow !== false;
}
