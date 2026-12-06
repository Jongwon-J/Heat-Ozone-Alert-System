import { describe, expect, it } from '@jest/globals';
import { neutral, status } from '../../theme/colors';

const lum = (hex: string) => {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
export const ratio = (a: string, b: string) => {
  const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p);
  return (x + 0.05) / (y + 0.05);
};

describe('WCAG AA 대비(4.5:1)', () => {
  for (const mode of ['light', 'dark'] as const) {
    const n = neutral[mode];
    it(`${mode}: 본문·보조 글자`, () => {
      expect(ratio(n.text, n.bg)).toBeGreaterThanOrEqual(4.5);
      expect(ratio(n.textSub, n.bg)).toBeGreaterThanOrEqual(4.5);
      expect(ratio(n.textSub, n.surface)).toBeGreaterThanOrEqual(4.5);
      expect(ratio(n.onAccent, n.accent)).toBeGreaterThanOrEqual(4.5);
    });
    it(`${mode}: 상태색 글자·띠`, () => {
      for (const k of ['safe', 'heat', 'blind', 'compound', 'unknown'] as const) {
        const s = status[mode][k];
        expect(ratio(s.fg, n.bg)).toBeGreaterThanOrEqual(4.5);
        expect(ratio(s.onSolid, s.solid)).toBeGreaterThanOrEqual(4.5);
      }
    });
  }
  it('경보 화면', () => {
    const a = neutral.alert;
    expect(ratio(a.text, a.bg)).toBeGreaterThanOrEqual(4.5);
    expect(ratio(a.textSub, a.bg)).toBeGreaterThanOrEqual(4.5);
    for (const k of ['blind', 'compound'] as const) expect(ratio(status.dark[k].fg, a.bg)).toBeGreaterThanOrEqual(4.5);
  });
});
