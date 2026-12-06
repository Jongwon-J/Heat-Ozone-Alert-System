/**
 * 홈: 첫 줄에 내 구 상태(3초 규칙). 경보면 어두운 화면 + 화면 폭 상태 띠, 그 아래 '가장 가까운 실내 쉼터' 한 줄과 [경로].
 * 가장 큰 버튼은 '가까운 쉼터'(화면 아래). 측정값·출처 같은 참고 정보는 '자료 자세히'에 접어 둔다.
 */
import { router, useFocusEffect, useLocalSearchParams } from 'expo-router';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AccessibilityInfo, Linking, Pressable, StyleSheet, View } from 'react-native';
import { api } from '../../api/endpoints';
import type { Shelter, StatusResponse, Tomorrow } from '../../api/types';
import { Button } from '../../components/Button';
import { GuPicker } from '../../components/GuPicker';
import { Icon } from '../../components/Icon';
import { StaleNote } from '../../components/Notice';
import { Screen } from '../../components/Screen';
import { Txt } from '../../components/Txt';
import { feelsLike, isAlertState, measuredAt, ozoneWord, STATE_ICON } from '../../logic/status';
import { MODE_LABEL, openText } from '../../logic/travel';
import { useCachedFetch } from '../../state/cache';
import { useLive } from '../../state/live';
import { lastPosition, locateOnce, permissionState } from '../../state/location';
import { supported } from '../../state/notifications';
import { openRoute } from '../../state/route';
import { useSettings } from '../../state/settings';
import { radius, screenPad, space, ThemeScope, touch, useTheme } from '../../theme';

export default function Home() {
  const { s, update } = useSettings();
  const { tick, meta, setHomeAlert } = useLive();
  const { focus } = useLocalSearchParams<{ focus?: string }>();
  const demoRunning = !!meta?.demo?.running;
  const st = useCachedFetch<StatusResponse>(s.gu ? `status:${s.gu}` : null, () => api.status(s.gu!), demoRunning ? tick : Math.floor(tick / 5));
  const tm = useCachedFetch<Tomorrow>('tomorrow', () => api.tomorrow(), demoRunning ? tick : Math.floor(tick / 30));
  const [picker, setPicker] = useState(false);
  const raw = st.data?.items[0];
  const item = raw && raw.gu === s.gu ? raw : undefined;      // 다른 구 값이 남아 보이지 않게(2차 리뷰 A2)
  const alert = !!item && isAlertState(item.state);
  useEffect(() => setHomeAlert(alert), [alert, setHomeAlert]);
  return (
    <ThemeScope alert={alert}>
      <HomeBody st={st} tm={tm} onPickGu={() => setPicker(true)} focusTomorrow={focus === 'tomorrow'} />
      <GuPicker visible={picker} value={s.gu} onClose={() => setPicker(false)} onPick={(g) => update({ gu: g })} />
    </ThemeScope>
  );
}

type St = ReturnType<typeof useCachedFetch<StatusResponse>>;
type Tm = ReturnType<typeof useCachedFetch<Tomorrow>>;

function HomeBody({ st, tm, onPickGu, focusTomorrow }: { st: St; tm: Tm; onPickGu: () => void; focusTomorrow: boolean }) {
  const { c, s: pal, alert } = useTheme();
  const { s } = useSettings();
  const { notifPerm } = useLive();
  const data = st.data;
  const item = data?.items[0]?.gu === s.gu ? data.items[0] : undefined;
  const state = item?.state ?? 'unknown';
  const tone = pal[state];
  const wantsShelter = alert || state === 'heat';
  const [near, setNear] = useState<{ it: Shelter; pos: { lat: number; lon: number } } | null>(null);
  const [detail, setDetail] = useState(false);
  const prevState = useRef<string | null>(null);
  useEffect(() => {
    // 상태가 바뀌면 스크린리더로 알림(2차 리뷰 A7)
    if (item && prevState.current && prevState.current !== item.state) AccessibilityInfo.announceForAccessibility(`${s.gu} ${item.state_label}. ${item.headline}`);
    prevState.current = item?.state ?? null;
  }, [item?.state]); // eslint-disable-line react-hooks/exhaustive-deps

  // 경보·폭염일 때만: 위치 권한이 이미 있으면 화면을 열 때 1회 조회해 가장 가까운 실내 쉼터 1곳(1차 리뷰 B3)
  useFocusEffect(
    useCallback(() => {
      if (!wantsShelter) return;
      let alive = true;
      (async () => {
        if ((await permissionState()) !== 'granted') return;
        const p = lastPosition() ?? (await locateOnce(false).then((r) => (r.ok ? { lat: r.lat, lon: r.lon } : null)));
        if (!p) return;
        const r = await api.nearest(p.lat, p.lon, s.travelMode, true, []).catch(() => null);
        if (alive && r?.items[0]) setNear({ it: r.items[0], pos: p });
      })();
      return () => {
        alive = false;
      };
    }, [wantsShelter, s.travelMode]),
  );

  const todayRisk = tm.data?.status === 'possible' && tm.data.label.startsWith('오늘');
  const subline = state === 'safe' && todayRisk ? '오후엔 오존이 나빠질 수 있어요' : item?.subline;
  const fcWarn = tm.data?.status === 'possible' || tm.data?.status === 'heat_possible';
  // 지금 이미 경보면 '오늘 예보'는 같은 말 반복이라 숨김(알림에서 온 경우만 보여 줌, 2차 리뷰 B2)
  const showForecast = focusTomorrow || !(alert && tm.data?.label.startsWith('오늘'));

  // 가까운 실내 쉼터를 찾았으면 엄지가 닿는 아래 큰 버튼이 곧 '경로'(2차 리뷰 B3·C5). 못 찾았으면 '가까운 쉼터 보기' 하나로 통일(B8).
  const goList = () => router.push({ pathname: '/shelters', params: wantsShelter ? { from: 'alert' } : {} });
  const footer = !s.gu ? null : wantsShelter && near ? (
    <Button big icon="Navigation" label={`경로 보기 · ${travelShort(near.it, s.travelMode)}`} a11yLabel={`${near.it.name}까지 경로 보기, ${travelShort(near.it, s.travelMode)}`}
      onPress={() => openRoute(near.it, near.pos, s.travelMode)} />
  ) : (
    <Button big icon="Building2" label="가까운 쉼터 보기" onPress={goList} />
  );

  const forecastBlock = (
    <View style={[styles.tomorrow, { borderColor: focusTomorrow ? c.text : c.line }, focusTomorrow && styles.focus]}>
      <Txt tone="sub">{tm.data?.label ?? '내일 예보'}</Txt>
      {tm.data ? (
        <View style={styles.row}>
          <Icon name={fcWarn ? 'TriangleAlert' : tm.data.status === 'no_forecast' || tm.data.status === 'weather_missing' ? 'CircleHelp' : 'CircleCheck'}
            color={tm.data.status === 'possible' ? pal.blind.fg : tm.data.status === 'heat_possible' ? pal.heat.fg : c.textSub} size={24} />
          <Txt v="bodyStrong" style={{ flex: 1 }}>{tm.data.message}</Txt>
        </View>
      ) : (
        <Txt tone="sub">{tm.error ? '예보를 받지 못했어요' : '불러오는 중…'}</Txt>
      )}
      {tm.data?.status === 'possible' ? <Txt tone="sub">폭염 특보 없이 오존만 나빠질 수 있다는 뜻이에요</Txt> : null}
      {tm.data?.at_max != null && tm.data.status !== 'no_forecast' && tm.data.status !== 'heat_possible' ? <Txt tone="sub">{`낮 최고 체감 ${Math.round(tm.data.at_max)}℃`}</Txt> : null}
    </View>
  );

  if (!s.gu) {
    return (
      <Screen>
        <Txt v="title">어느 구에서 주로 일하세요?</Txt>
        <Txt tone="sub">구를 고르면 그 구의 오존·폭염 상태를 바로 보여 드려요.</Txt>
        <Button big label="구 고르기" onPress={onPickGu} />
      </Screen>
    );
  }

  return (
    <Screen footer={footer}>
      <View style={styles.guRow}>
        <Pressable accessibilityRole="button" accessibilityLabel={`내 구 ${s.gu}, 바꾸기`} onPress={onPickGu} style={styles.guBtn}>
          <Txt v="bodyStrong">{s.gu}</Txt>
          <Icon name="ChevronDown" color={c.text} size={20} />
        </Pressable>
        {item ? <Txt tone="sub">{measuredAt(item.ozone.label_hour)}</Txt> : null}
      </View>

      {s.alerts && supported && notifPerm === 'denied' ? (
        <Pressable accessibilityRole="button" onPress={() => Linking.openSettings()} style={[styles.permLine, { borderColor: c.line }]}>
          <Icon name="Bell" color={c.textSub} size={20} />
          <Txt style={{ flex: 1 }}>휴대폰 알림이 꺼져 있어 경보를 받을 수 없어요</Txt>
          <Txt v="label">설정 열기</Txt>
        </Pressable>
      ) : null}

      {focusTomorrow ? forecastBlock : null}

      {!data && st.loading ? <Txt v="title" tone="sub">불러오는 중…</Txt> : null}

      {!data && st.error ? (
        <View style={styles.heroPlain}>
          <View accessible accessibilityRole="summary" accessibilityLabel="자료 없음. 지금 상태를 확인할 수 없어요. 인터넷 연결을 확인해 주세요" style={{ gap: space.sm }}>
            <View style={styles.row}>
              <Icon name="CircleHelp" color={pal.unknown.fg} size={32} />
              <Txt v="label" color={pal.unknown.fg}>자료 없음</Txt>
            </View>
            <Txt v="display">상태를 확인할 수 없어요</Txt>
            <Txt v="bodyLg" tone="sub">인터넷 연결을 확인해 주세요. 아래 '가까운 쉼터 보기'는 연결 없이도 열려요.</Txt>
          </View>
          <Button kind="secondary" icon="RefreshCw" label="다시 시도" onPress={st.reload} />
        </View>
      ) : null}

      {item && data ? (
        <>
          <View
            accessible
            accessibilityRole="summary"
            accessibilityLiveRegion="polite"
            accessibilityLabel={`${s.gu} ${item.state_label}. ${item.headline}. ${subline}`}
            style={alert ? [styles.heroBleed, { backgroundColor: tone.solid }] : state === 'heat' ? [styles.heroTint, { backgroundColor: tone.tint }] : styles.heroPlain}
          >
            <View style={styles.row}>
              <Icon name={STATE_ICON[state]} color={alert ? tone.onSolid : tone.fg} size={32} />
              <Txt v="label" color={alert ? tone.onSolid : tone.fg}>{item.state_label}</Txt>
            </View>
            <Txt v="display" color={alert ? tone.onSolid : c.text}>{item.headline}</Txt>
            <Txt v="bodyLg" color={alert ? tone.onSolid : c.text}>{subline}</Txt>
          </View>

          {wantsShelter && near ? (
            <View style={[styles.near, { borderColor: c.line }]}>
              <Txt tone="sub">가장 가까운 실내 쉼터</Txt>
              <Txt v="heading">{near.it.name}</Txt>
              <Txt v="bodyLg">{`${travelShort(near.it, s.travelMode)} · ${openText(near.it.open_now)}`}</Txt>
              <Button kind="secondary" fg={alert ? c.text : undefined} icon="Building2" label="다른 쉼터 보기" onPress={goList} />
            </View>
          ) : null}

          <View style={[styles.facts, { borderColor: c.line }]}>
            <Fact label="오존" value={ozoneWord(item.ozone.grade).replace('오존 ', '')} />
            <Fact label="체감온도" value={feelsLike(data.weather.feels_like_c).replace('체감 ', '')} />
            <Fact label="폭염 특보" value={data.heat_warning.known ? (data.heat_warning.active ? '발령 중' : '없음') : '확인 불가'} />
          </View>

          {!focusTomorrow && showForecast ? forecastBlock : null}

          <Pressable accessibilityRole="button" accessibilityState={{ expanded: detail }} onPress={() => setDetail(!detail)} style={styles.detailBtn}>
            <Txt v="label" tone="sub">자료 자세히</Txt>
            <Icon name={detail ? 'ChevronUp' : 'ChevronDown'} color={c.textSub} size={20} />
          </Pressable>
          {detail ? (
            <View style={{ gap: space.xs }}>
              <Txt tone="sub">{data.notice}</Txt>
              <Txt tone="sub">{`${item.ozone.station} 오존 ${item.ozone.ppm?.toFixed(3) ?? '-'}ppm(1시간 평균), 기준 0.091ppm`}</Txt>
              <Txt tone="sub">{`폭염 특보: ${data.heat_warning.method}`}</Txt>
              {tm.data ? <Txt tone="sub">{`예보 출처: ${tm.data.source}`}</Txt> : null}
            </View>
          ) : null}
          {st.stale ? <StaleNote savedAt={st.savedAt} onRetry={st.reload} /> : null}
        </>
      ) : null}
    </Screen>
  );
}

function travelShort(it: Shelter, mode: keyof typeof MODE_LABEL) {
  return it.minutes != null ? `${MODE_LABEL[mode]} ${it.minutes}분` : `${it.distance_m}m`;
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <View style={styles.fact} accessible accessibilityLabel={`${label} ${value}`}>
      <Txt tone="sub">{label}</Txt>
      <Txt v="bodyStrong">{value}</Txt>
    </View>
  );
}

const styles = StyleSheet.create({
  guRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  guBtn: { flexDirection: 'row', alignItems: 'center', gap: space.xs, minHeight: touch },
  row: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  heroPlain: { gap: space.sm },
  heroTint: { gap: space.sm, padding: screenPad, marginHorizontal: -screenPad },
  heroBleed: { gap: space.sm, paddingHorizontal: screenPad, paddingVertical: space.xl, marginHorizontal: -screenPad },
  near: { gap: space.sm, paddingBottom: space.sm },
  facts: { flexDirection: 'row', borderTopWidth: 1, borderBottomWidth: 1, paddingVertical: space.md },
  fact: { flex: 1, gap: space.xs },
  tomorrow: { gap: space.xs, borderBottomWidth: 1, paddingBottom: space.lg },
  focus: { borderWidth: 2, borderRadius: radius, padding: space.lg },
  detailBtn: { flexDirection: 'row', alignItems: 'center', gap: space.xs, minHeight: touch },
  permLine: { flexDirection: 'row', alignItems: 'center', gap: space.sm, borderWidth: 1, borderRadius: radius, padding: space.md, minHeight: touch },
});

