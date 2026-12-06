/** 지도: 25개 구 상태(전체=4상태 / 오존 / 더위) 토글. 고른 구 요약을 지도 위에, 구를 누르면 그 구 상태. 경보 구는 빗금 무늬도 함께(색만으로 전달하지 않기). */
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
import { Screen } from '../../components/Screen';
import { Segmented } from '../../components/Segmented';
import { Txt } from '../../components/Txt';
import { feelsLike, isAlertState, measuredAt, ozoneWord, STATE_ICON } from '../../logic/status';
import { useCachedFetch } from '../../state/cache';
import { useLive } from '../../state/live';
import { useSettings } from '../../state/settings';
import { mapFill } from '../../theme/colors';
import { radius, space, StateKey, useTheme } from '../../theme';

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
  const hatched = (k: StateKey) => k === 'blind' || k === 'compound';
  const w = Math.min(width - 40, 520);
  const h = (w * seoul.height) / seoul.width;
  const cur = sel ? byGu[sel] : undefined;

  const legend: { k: StateKey; t: string }[] =
    layer === 'overlap'
      ? [{ k: 'safe', t: '안전' }, { k: 'heat', t: '폭염 특보' }, { k: 'blind', t: '오존 위험' }, { k: 'compound', t: '폭염+오존' }]
      : layer === 'ozone'
        ? [{ k: 'safe', t: '오존 보통 이하' }, { k: 'blind', t: '오존 나쁨 이상' }]
        : [{ k: 'safe', t: '특보 없음' }, { k: 'heat', t: '폭염 특보' }];

  return (
    <Screen>
      <Txt v="title" accessibilityRole="header">서울 지도</Txt>
      <Segmented label="지도에 보여 줄 것" value={layer} onChange={setLayer}
        items={[{ key: 'overlap', label: '전체' }, { key: 'ozone', label: '오존' }, { key: 'heat', label: '더위' }]} />

      {!st.data && st.error ? <ErrorBox title="지도를 불러오지 못했어요" body="인터넷 연결을 확인해 주세요." onRetry={st.reload} /> : null}
      {st.stale ? <StaleNote savedAt={st.savedAt} onRetry={st.reload} /> : null}

      {cur && st.data ? (
        <View style={[styles.card, { borderColor: pal[cur.state].solid }]} accessible accessibilityLabel={`${cur.gu} ${cur.state_label}. ${ozoneWord(cur.ozone.grade)}, ${feelsLike(st.data.weather.feels_like_c)}`}>
          <View style={styles.cardTop}>
            <Icon name={STATE_ICON[cur.state]} color={pal[cur.state].fg} size={32} />
            <View style={{ flex: 1 }}>
              <Txt v="heading">{`${cur.gu}${cur.gu === s.gu ? '(내 구)' : ''} · ${cur.state_label}`}</Txt>
              <Txt tone="sub">{measuredAt(cur.ozone.label_hour)}</Txt>
            </View>
          </View>
          <Txt v="bodyLg">{`${ozoneWord(cur.ozone.grade)} · ${feelsLike(st.data.weather.feels_like_c)} · 폭염 특보 ${warn ? '발령 중' : '없음'}`}</Txt>
          <View style={styles.cardBtns}>
            <View style={{ flex: 1 }}>
              <Button kind="secondary" icon="Building2" label="이 구 쉼터 보기" onPress={() => router.push({ pathname: '/shelters', params: { gu: cur.gu } })} />
            </View>
            {cur.gu !== s.gu ? <Button kind="secondary" label="내 구로" onPress={() => update({ gu: cur.gu })} /> : null}
          </View>
        </View>
      ) : (
        <Txt tone="sub">구를 누르면 그 구 상태를 보여 드려요.</Txt>
      )}

      <View accessibilityLabel="서울 25개 구 지도. 아래 목록에서도 같은 내용을 볼 수 있어요">
        <Svg width={w} height={h} viewBox={`0 0 ${seoul.width} ${seoul.height}`}>
          <Defs>
            <Pattern id="hatch" patternUnits="userSpaceOnUse" width="14" height="14" patternTransform="rotate(45)">
              <Line x1="0" y1="0" x2="0" y2="14" stroke={dark ? '#000000' : '#FFFFFF'} strokeWidth="5" strokeOpacity="0.45" />
            </Pattern>
          </Defs>
          {seoul.items.map((it) => {
            const k = keyOf(byGu[it.gu]);
            const on = it.gu === sel;
            return (
              <G key={it.gu} {...pressProps(() => setSel(it.gu))}>
                <Path d={it.d} fill={fill(k)} stroke={c.bg} strokeWidth={3} />
                {hatched(k) ? <Path d={it.d} fill="url(#hatch)" /> : null}
                {on ? <Path d={it.d} fill="none" stroke={c.text} strokeWidth={7} /> : null}
              </G>
            );
          })}
        </Svg>
      </View>

      <View style={styles.legend}>
        {legend.map((l) => (
          <View key={l.k} style={styles.legItem}>
            <Svg width={18} height={18}>
              <Rect x={1} y={1} width={16} height={16} rx={3} fill={fill(l.k)} stroke={c.lineStrong} />
            </Svg>
            <Txt>{l.t}</Txt>
          </View>
        ))}
      </View>
      {layer === 'heat' ? <Txt tone="sub">체감온도는 서울 대표 지점 1곳 값이라 구별 차이를 보여 주지 않아요. 폭염 특보는 서울 전체 기준이에요.</Txt> : null}


      <View>
        <Txt v="label" tone="sub" style={{ marginBottom: space.sm }}>주의가 필요한 구</Txt>
        {(st.data?.items ?? []).filter((i) => isAlertState(i.state)).length === 0 ? <Txt>지금은 없어요</Txt> : null}
        {(st.data?.items ?? []).filter((i) => isAlertState(i.state)).map((i) => (
          <Pressable key={i.gu} onPress={() => setSel(i.gu)} accessibilityRole="button" style={[styles.listRow, { borderBottomColor: c.line }]}>
            <Icon name={STATE_ICON[i.state]} color={pal[i.state].fg} />
            <Txt v="bodyLg" style={{ flex: 1 }}>{i.gu}</Txt>
            <Txt tone="sub">{i.state_label}</Txt>
          </Pressable>
        ))}
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  legend: { flexDirection: 'row', flexWrap: 'wrap', columnGap: space.md, rowGap: space.xs },
  legItem: { flexDirection: 'row', alignItems: 'center', gap: space.xs },
  card: { borderWidth: 2, borderRadius: radius, padding: space.lg, gap: space.sm },
  cardBtns: { flexDirection: 'row', gap: space.sm },
  cardTop: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  listRow: { flexDirection: 'row', alignItems: 'center', gap: space.md, minHeight: 48, borderBottomWidth: 1 },
});
