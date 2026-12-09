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
const AA = 4.5;

describe('WCAG AA 대비(4.5:1)', () => {
  const n = neutral;
  it('본문·보조 글자: 바탕·카드·옅은 칸', () => {
    for (const bg of [n.bg, n.card, n.surface]) {
      expect(ratio(n.text, bg)).toBeGreaterThanOrEqual(AA);
      expect(ratio(n.textSub, bg)).toBeGreaterThanOrEqual(AA);
    }
  });
  it('강조색(파랑): 흰 글자, 선택 바탕 위 글자', () => {
    expect(ratio(n.onAccent, n.accent)).toBeGreaterThanOrEqual(AA);
    expect(ratio(n.accent, n.accentSoft)).toBeGreaterThanOrEqual(AA);
    expect(ratio(n.accent, n.card)).toBeGreaterThanOrEqual(AA);
  });
  it('상태색: 카드 위 글자, 위험색 카드 위 흰 글자·보조 글자', () => {
    for (const k of ['safe', 'heat', 'blind', 'compound', 'unknown'] as const) {
      const s = status[k];
      expect(ratio(s.fg, n.card)).toBeGreaterThanOrEqual(AA);
      expect(ratio(s.fg, n.bg)).toBeGreaterThanOrEqual(AA);
      expect(ratio(s.onSolid, s.solid)).toBeGreaterThanOrEqual(AA);
      expect(ratio(s.onSolidSub, s.solid)).toBeGreaterThanOrEqual(AA);
      expect(ratio(s.fg, s.soft)).toBeGreaterThanOrEqual(4.5);
    }
  });
});

describe('햇빛 아래 위험색 카드(7:1)', () => {
  it('모든 상태의 solid 위 흰 글자·보조 글자는 7:1 이상', () => {
    for (const k of ['safe', 'heat', 'blind', 'compound', 'unknown'] as const) {
      const s = status[k];
      expect(ratio(s.onSolid, s.solid)).toBeGreaterThanOrEqual(7);
      expect(ratio(s.onSolidSub, s.solid)).toBeGreaterThanOrEqual(7);
    }
  });
});

describe('주 버튼(파랑) 7:1', () => {
  it('파랑 주 버튼 위 흰 글자, 흰 카드 위 파랑 글자(선택 바탕 위 파랑은 위 AA 검사)', () => {
    expect(ratio(neutral.onAccent, neutral.accent)).toBeGreaterThanOrEqual(7);
    expect(ratio(neutral.accent, neutral.card)).toBeGreaterThanOrEqual(7);
  });
});
