import React from 'react';
import { Pressable, StyleSheet, View } from 'react-native';
import { clockOf, demoDateText } from '../logic/status';
import { useLive } from '../state/live';
import { iconSize, radii, screenPad, space, useTheme } from '../theme';
import { Icon, type IconName } from './Icon';
import { Txt } from './Txt';

/**
 * 데모 모드(과거 자료 재생)일 때 화면 맨 위 한 줄: 작은 '데모' 배지 + 시나리오·날짜·가상 시각 + 조작(일시정지/재생 · 다음 시각 · 처음부터).
 * 눈에 띄되 차분하게(연한 파랑). 조작 버튼은 재생 중일 때만.
 */
export function DemoBanner() {
  const { meta, pauseDemo, resumeDemo, stepDemo, restartDemo } = useLive();
  const { c } = useTheme();
  if (!meta || meta.mode !== 'demo' || !meta.demo) return null;
  const d = meta.demo;
  const key = d.scenario?.key ? `${d.scenario.key} · ` : '';
  const t = !d.running ? '재생 전' : d.phase === 'ended' ? '재생 끝' : `${d.phase === 'prev_evening' ? '전날 ' : ''}${clockOf(meta.now)}${d.paused ? ' · 멈춤' : ''}`;
  const date = d.phase === 'prev_evening' ? demoDateText(prevDay(d.date)) : demoDateText(d.date);
  return (
    <View style={[styles.bar, { backgroundColor: c.accentSoft }]}>
      <View accessibilityRole="text" accessibilityLabel={`과거 자료 재생 데모 ${key}${date}, ${t}`} style={styles.info}>
        <View style={[styles.pill, { backgroundColor: c.accent }]}><Txt v="caption" color={c.onAccent} style={styles.pillTxt}>데모</Txt></View>
        <Txt v="caption" color={c.accent} numberOfLines={2} style={{ flexShrink: 1 }}>{`${key}${date} ${t}`}</Txt>
      </View>
      {d.running ? (
        <View style={styles.ctrls}>
          <Ctrl icon={d.paused ? 'Play' : 'Pause'} label={d.paused ? '다시 재생' : '일시정지'} onPress={d.paused ? resumeDemo : pauseDemo} />
          <Ctrl icon="SkipForward" label="다음 시각" onPress={stepDemo} />
          <Ctrl icon="RotateCcw" label="처음부터" onPress={restartDemo} />
        </View>
      ) : null}
    </View>
  );
}

function Ctrl({ icon, label, onPress }: { icon: IconName; label: string; onPress: () => void }) {
  const { c } = useTheme();
  return (
    <Pressable accessibilityRole="button" accessibilityLabel={label} onPress={onPress} hitSlop={6}
      style={({ pressed }) => [styles.btn, { backgroundColor: pressed ? c.card : 'transparent' }]}>
      <Icon name={icon} color={c.accent} size={iconSize.sm} />
    </Pressable>
  );
}

function prevDay(d: string): string {
  const t = new Date(`${d}T00:00:00Z`);
  t.setUTCDate(t.getUTCDate() - 1);
  return t.toISOString().slice(0, 10);
}

const styles = StyleSheet.create({
  bar: { flexDirection: 'row', alignItems: 'center', gap: space.sm, paddingLeft: screenPad, paddingRight: space.sm, minHeight: 44 },
  info: { flex: 1, flexDirection: 'row', alignItems: 'center', gap: space.sm },
  pill: { borderRadius: radii.pill, paddingHorizontal: 7, paddingVertical: 1 },
  pillTxt: { fontWeight: '700' },
  ctrls: { flexDirection: 'row', alignItems: 'center' },
  btn: { width: 38, height: 38, borderRadius: 19, alignItems: 'center', justifyContent: 'center' },
});
