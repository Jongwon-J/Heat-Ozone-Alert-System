import { describe, expect, it } from '@jest/globals';
import type { GuStatus } from '../../api/types';
import { mapLine, neutral, withAlpha } from '../../theme/colors';
import { mapHtml } from '../mapHtml';
import { layerKey, legendFor, polyStyle } from '../mapLayer';

const gu = (state: GuStatus['state'], ppm: number | null = 0.05): GuStatus => ({
  gu: '강남구', state, state_label: '', headline: '', subline: '', alert_active: false, alerts_today: 0, provisional: false,
  ozone: { ppm, grade: null, label_hour: 13, station: '' },
});

describe('지도 색은 토큰에서', () => {
  it('구 테두리 회색은 mapLine 토큰', () => {
    expect(polyStyle('safe').stroke).toBe(mapLine.safe);
    expect(polyStyle('unknown').stroke).toBe(mapLine.unknown);
  });
  it('지도 HTML 안 색은 neutral 토큰 값만(직접 쓴 다른 색 없음)', () => {
    const css = mapHtml('k');
    const allowed = new Set<string>([...Object.values(neutral)].map((v) => v.toUpperCase()));
    const hexes = (css.match(/#[0-9a-fA-F]{6}\b/g) ?? []).map((h) => h.toUpperCase());
    expect(hexes.length).toBeGreaterThan(0);
    for (const h of hexes) expect(allowed.has(h)).toBe(true);
    expect(css).toContain(withAlpha(neutral.accent, 0.18));
  });
  it('withAlpha', () => {
    expect(withAlpha('#1F5FD6', 0.5)).toBe('rgba(31,95,214,0.5)');
  });
});

describe('지도 색칠', () => {
  it('안전 구는 채우지 않고 회색 선만, 아이콘 없음', () => {
    const s = polyStyle('safe');
    expect(s.fill).toBeNull();
    expect(s.icon).toBeNull();
    expect(s.dashed).toBe(false);
  });
  it('정보 없음은 점선 경계만', () => {
    expect(polyStyle('unknown')).toMatchObject({ fill: null, dashed: true, icon: null });
  });
  it('위험한 구만 채우고 아이콘', () => {
    for (const k of ['heat', 'blind', 'compound'] as const) expect(polyStyle(k)).toMatchObject({ icon: k });
    expect(polyStyle('compound').fill).not.toBeNull();
  });
  it('폭염 토글은 폭염 특보 구만, 오존 토글은 오존 나쁨 구만 채운다', () => {
    expect(layerKey(gu('compound', 0.12), 'heat', true)).toBe('heat');
    expect(layerKey(gu('blind', 0.12), 'heat', false)).toBe('safe');
    expect(layerKey(gu('heat'), 'ozone', true)).toBe('safe');
    expect(layerKey(gu('compound', 0.12), 'ozone', true)).toBe('blind');
    expect(layerKey(gu('safe'), 'heat', false, false)).toBe('unknown');   // 특보를 못 받으면 단정하지 않음
  });
  it('범례는 토글 기준 칸만', () => {
    expect(legendFor('heat').map((l) => l.k)).toEqual(['safe', 'heat', 'unknown']);
    expect(legendFor('ozone').map((l) => l.k)).toEqual(['safe', 'blind', 'unknown']);
    expect(legendFor('overlap')).toHaveLength(5);
  });
});
