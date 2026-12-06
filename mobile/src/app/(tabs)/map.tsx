/** 지도: 25개 구 상태(전체 / 오존 / 폭염). 고른 구 요약을 지도 위에. 오존 나쁨은 빗금, 폭염+오존은 교차 빗금(색만으로 전달하지 않기). */
import { router } from 'expo-router';
import React, { useMemo, useState } from 'react';
import { Platform, Pressable, StyleSheet, useWindowDimensions, View } from 'react-native';
import Svg, { Defs, G, Line, Path, Pattern, Rect } from 'react-native-svg';
import { api } from '../../api/endpoints';
import type { GuStatus, StatusResponse } from '../../api/types';
import seoul from '../../assets/seoul_gu.json';
import { Button } from '../../components/Button';
import { Icon } from '../../components/Icon';
import { ErrorBox, StaleNote } from '../../components/Notice';
import { ScreenTitle } from '../../components/Section';
import { Screen } from '../../components/Screen';
import { Segmented } from '../../components/Segmented';
import { Txt } from '../../components/Txt';
import { feelsLike, isAlertState, measuredAt, ozoneWord, STATE_ICON } from '../../logic/status';
import { useCachedFetch } from '../../state/cache';
import { useLive } from '../../state/live';
import { useSettings } from '../../state/settings';
import { hatchOpacity, mapFill, radius, screenPad, space, StateKey, stroke, touch, useTheme } from '../../theme';

type Layer = 'overlap' | 'ozone' | 'heat';

/** react-native-svg 웹은 onPress를 DOM에 넘겨 경고가 나므로 웹에서는 onClick */
const pressProps = (fn: () => void) => (Platform.OS === 'web' ? { onClick: fn } : { onPress: fn }) as { onPress?: () => void };

export default function MapScreen() {
  const { s, update } = useSettings();
  const { tick, meta } = useLive();
  const { c, s: pal, dark } = useTheme();
  const { width } = useWindowDimensions();
  const [layer, setLayer] = useState<Layer>('overlap');
  const [sel, setSel] = useState<string | null>(s.gu);
  const demoRunning = !!meta?.demo?.running;
  const st = useCachedFetch<StatusResponse>('status:all', () => api.status(), demoRunning ? tick : Math.floor(tick / 5));
  const byGu = useMemo(() => Object.fromEntries((st.data?.items ?? []).map((i) => [i.gu, i])) as Record<string, GuStatus>, [st.data]);
  const warn = !!st.data?.heat_warning.active;

  const keyOf = (g?: GuStatus): StateKey => {
    if (!g) return 'unknown';
    if (layer === 'overlap') return g.state;
    if (layer === 'ozone') return g.ozone.grade == null ? 'unknown' : g.state === 'blind' || g.state === 'compound' ? 'blind' : 'safe';
    return warn ? 'heat' : 'safe';
  };
  const mf = mapFill[dark ? 'dark' : 'light'];
  const fill = (k: StateKey) => (k === 'safe' ? mf.safe : k === 'unknown' ? mf.none : pal[k].solid);
  // 무늬로도 구분: 오존 위험 = 한 방향 빗금, 폭염+오존 = 교차 빗금
  const pattern = (k: StateKey) => (k === 'blind' ? 'url(#hatch)' : k === 'compound' ? 'url(#cross)' : null);
  const [allOpen, setAllOpen] = useState(false);
  const w = Math.min(width - screenPad * 2, 520);
  const h = (w * seoul.height) / seoul.width;
  const cur = sel ? byGu[sel] : undefined;
  const alertItems = (st.data?.items ?? []).filter((i) => isAlertState(i.state));

  // 범례는 위험이 큰 순, 이름은 상태 이름과 같게
  const legend: { k: StateKey; t: string }[] =
    layer === 'overlap'
      ? [{ k: 'compound', t: '폭염 특보 · 오존 나쁨' }, { k: 'blind', t: '오존 나쁨' }, { k: 'heat', t: '폭염 특보' }, { k: 'safe', t: '안전' }]
      : layer === 'ozone'
        ? [{ k: 'blind', t: '오존 나쁨 이상' }, { k: 'safe', t: '오존 보통 이하' }]
        : [{ k: 'heat', t: '폭염 특보' }, { k: 'safe', t: '특보 없음' }];
  // 측정소 값이 빠진 구가 있을 때만 '측정값 없음'을 범례에 더한다
  if (st.data && layer !== 'heat' && st.data.items.some((i) => keyOf(i) === 'unknown')) legend.push({ k: 'unknown', t: '측정값 없음' });

  return (
    <Screen>
      <ScreenTitle title="서울 지도" right={cur ? <Txt tone="sub">{measuredAt(cur.ozone.label_hour)}</Txt> : null} />
      <Segmented label="지도에 보여 줄 것" value={layer} onChange={setLayer}
        items={[{ key: 'overlap', label: '전체' }, { key: 'ozone', label: '오존' }, { key: 'heat', label: '폭염' }]} />

      {!st.data && st.error ? <ErrorBox title="지도를 못 불러왔어요" body="인터넷 연결을 확인해 주세요" onRetry={st.reload} /> : null}
      {st.stale ? <StaleNote savedAt={st.savedAt} onRetry={st.reload} /> : null}

      {cur && st.data ? (
        <View style={[styles.card, { borderColor: c.line, backgroundColor: cur.state === 'safe' || cur.state === 'unknown' ? 'transparent' : pal[cur.state].tint }]}>
          <View accessible accessibilityLiveRegion="polite" accessibilityLabel={`${cur.gu}${cur.gu === s.gu ? ', 내 구' : ''}, ${cur.state_label}. ${ozoneWord(cur.ozone.grade)}, ${feelsLike(st.data.weather.feels_like_c)}, 폭염 특보 ${warn ? '발령 중' : '없음'}`} style={{ gap: space.sm }}>
          <View style={styles.row}>
            <Icon name={STATE_ICON[cur.state]} color={pal[cur.state].fg} size={24} />
            <Txt v="label" color={pal[cur.state].fg}>{cur.state_label}</Txt>
          </View>
          <Txt v="heading">{cur.gu === s.gu ? `내 구 · ${cur.gu}` : cur.gu}</Txt>
          <Txt>{`${ozoneWord(cur.ozone.grade)} · ${feelsLike(st.data.weather.feels_like_c)} · 폭염 특보 ${warn ? '발령 중' : '없음'}`}</Txt>
          </View>
          <View style={styles.cardBtns}>
            <View style={{ flex: 1 }}>
              <Button kind="secondary" icon="Building2" label={`${cur.gu} 쉼터 보기`} onPress={() => router.push({ pathname: '/shelters', params: { gu: cur.gu } })} />
            </View>
            {cur.gu !== s.gu ? <Button kind="secondary" label="내 구로" onPress={() => update({ gu: cur.gu })} /> : null}
          </View>
        </View>
      ) : (
        <Txt tone="sub">구를 누르면 그 구 상태가 나와요</Txt>
      )}

      {/* 지도 그림은 스크린리더에서 숨기고, 아래 '모든 구' 목록으로 같은 내용을 제공 */}
      <View accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
        <Svg width={w} height={h} viewBox={`0 0 ${seoul.width} ${seoul.height}`}>
          <Defs>
            <Pattern id="hatch" patternUnits="userSpaceOnUse" width="14" height="14" patternTransform="rotate(45)">
              <Line x1="0" y1="0" x2="0" y2="14" stroke={mf.hatch} strokeWidth="5" strokeOpacity={hatchOpacity} />
            </Pattern>
            <Pattern id="cross" patternUnits="userSpaceOnUse" width="14" height="14" patternTransform="rotate(45)">
              <Line x1="0" y1="0" x2="0" y2="14" stroke={mf.hatch} strokeWidth="4" strokeOpacity={hatchOpacity} />
              <Line x1="0" y1="0" x2="14" y2="0" stroke={mf.hatch} strokeWidth="4" strokeOpacity={hatchOpacity} />
            </Pattern>
          </Defs>
          {seoul.items.map((it) => {
            const k = keyOf(byGu[it.gu]);
            const pt = pattern(k);
            return (
              <G key={it.gu} {...pressProps(() => setSel(it.gu))}>
                <Path d={it.d} fill={fill(k)} stroke={c.bg} strokeWidth={3} />
                {pt ? <Path d={it.d} fill={pt} /> : null}
              </G>
            );
          })}
          {/* 선택 구 외곽선은 맨 마지막에 흰 굵은 선 + 진한 선 이중으로 */}
          {seoul.items.filter((it) => it.gu === sel).map((it) => (
            <G key="sel">
              <Path d={it.d} fill="none" stroke={c.bg} strokeWidth={12} />
              <Path d={it.d} fill="none" stroke={c.text} strokeWidth={6} />
            </G>
          ))}
        </Svg>
      </View>

      <View style={styles.legend}>
        {legend.map((l) => (
          <View key={l.k} style={styles.legItem}>
            <Svg width={18} height={18}>
              <Defs>
                <Pattern id={`lg-${l.k}`} patternUnits="userSpaceOnUse" width="6" height="6" patternTransform="rotate(45)">
                  <Line x1="0" y1="0" x2="0" y2="6" stroke={mf.hatch} strokeWidth="2" strokeOpacity={hatchOpacity} />
                  {l.k === 'compound' ? <Line x1="0" y1="0" x2="6" y2="0" stroke={mf.hatch} strokeWidth="2" strokeOpacity={hatchOpacity} /> : null}
                </Pattern>
              </Defs>
              <Rect x={1} y={1} width={16} height={16} rx={4} fill={fill(l.k)} stroke={c.lineStrong} />
              {pattern(l.k) ? <Rect x={1} y={1} width={16} height={16} rx={4} fill={`url(#lg-${l.k})`} /> : null}
            </Svg>
            <Txt>{l.t}</Txt>
          </View>
        ))}
      </View>
      {layer === 'heat' ? <Txt tone="sub">폭염 특보와 체감온도는 서울 전체 기준이라 구마다 같아요</Txt> : null}


      <View>
        <Txt v="label" tone="sub" accessibilityRole="header" style={{ marginBottom: space.sm }}>주의가 필요한 구</Txt>
        {alertItems.length === 0 ? <Txt>지금은 없어요</Txt> : null}
        {alertItems.map((i) => <GuRow key={i.gu} i={i} on={i.gu === sel} onPress={() => setSel(i.gu)} />)}
        <Pressable accessibilityRole="button" accessibilityState={{ expanded: allOpen }} onPress={() => setAllOpen(!allOpen)} style={[styles.listRow, { borderBottomColor: c.line }]}>
          <Txt v="label" tone="sub" style={{ flex: 1 }}>모든 구 보기</Txt>
          <Icon name={allOpen ? 'ChevronUp' : 'ChevronDown'} color={c.textSub} />
        </Pressable>
        {allOpen ? (st.data?.items ?? []).map((i) => <GuRow key={`all-${i.gu}`} i={i} on={i.gu === sel} onPress={() => setSel(i.gu)} />) : null}
      </View>
    </Screen>
  );
}

function GuRow({ i, on, onPress }: { i: GuStatus; on: boolean; onPress: () => void }) {
  const { c, s: pal } = useTheme();
  return (
    <Pressable onPress={onPress} accessibilityRole="button" accessibilityState={{ selected: on }} accessibilityLabel={`${i.gu}, ${i.state_label}`}
      style={[styles.listRow, { borderBottomColor: c.line }]}>
      <Icon name={STATE_ICON[i.state]} color={pal[i.state].fg} />
      <Txt v={on ? 'bodyStrong' : 'bodyLg'} style={{ flex: 1 }}>{i.gu}</Txt>
      <Txt tone="sub">{i.state_label}</Txt>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  legend: { flexDirection: 'row', flexWrap: 'wrap', rowGap: space.sm },
  legItem: { width: '50%', flexDirection: 'row', alignItems: 'center', gap: space.xs },
  card: { borderWidth: stroke.divider, borderRadius: radius, padding: space.lg, gap: space.sm },
  row: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  cardBtns: { flexDirection: 'row', gap: space.sm },
  listRow: { flexDirection: 'row', alignItems: 'center', gap: space.md, minHeight: touch, borderBottomWidth: stroke.divider },
});
