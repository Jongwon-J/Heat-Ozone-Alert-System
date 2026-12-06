/**
 * 홈: 첫 줄에 내 구 상태(3초 규칙). 상태는 아이콘 + 큰 문장 하나로 말하고, 같은 말을 라벨·표에서 반복하지 않는다.
 * 경보·폭염이면 가장 가까운 실내 쉼터를 보여 주고, 엄지가 닿는 아래 큰 버튼이 곧 길찾기.
 */
import { router, useFocusEffect, useLocalSearchParams } from 'expo-router';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AccessibilityInfo, Linking, Pressable, StyleSheet, View } from 'react-native';
import { api } from '../../api/endpoints';
import type { GuStatus, Shelter, StatusResponse, Tomorrow } from '../../api/types';
import { Button } from '../../components/Button';
import { PlaceBar } from '../../components/PlaceBar';
import { Card } from '../../components/Card';
import { Icon, IconCircle } from '../../components/Icon';
import { ErrorBox, StaleNote } from '../../components/Notice';
import { Screen } from '../../components/Screen';
import { Section } from '../../components/Section';
import { Txt } from '../../components/Txt';
import { feelsLike, isAlertState, measuredAt, ozoneWord, STATE_ICON } from '../../logic/status';
import { distanceText, hoursText, openText, travelMain } from '../../logic/travel';
import { useCachedFetch } from '../../state/cache';
import { useLive } from '../../state/live';
import { lastPosition, locateOnce, permissionState } from '../../state/location';
import { supported } from '../../state/notifications';
import { openRoute } from '../../state/route';
import { usePlace } from '../../state/place';
import { useSettings } from '../../state/settings';
import { radius, space, stroke, touch, useTheme } from '../../theme';

type St = ReturnType<typeof useCachedFetch<StatusResponse>>;
type Tm = ReturnType<typeof useCachedFetch<Tomorrow>>;

export default function Home() {
  const { s } = useSettings();
  const { tick, meta } = useLive();
  const { focus } = useLocalSearchParams<{ focus?: string }>();
  const demoRunning = !!meta?.demo?.running && meta.demo.phase !== 'ended';
  const st = useCachedFetch<StatusResponse>(s.gu ? `status:${s.gu}` : null, () => api.status(s.gu!), demoRunning ? tick : Math.floor(tick / 5));
  const tm = useCachedFetch<Tomorrow>('tomorrow', () => api.tomorrow(), demoRunning ? tick : Math.floor(tick / 30));
  const [picker, setPicker] = useState(false);
  const [focusT, setFocusT] = useState(false);
  const place = usePlace();
  // 화면을 열 때 현재 위치 구를 확인(권한이 있을 때만, 30분 안 위치는 다시 씀)
  useFocusEffect(useCallback(() => {
    place.refresh({ ask: false });
  }, [place.refresh])); // eslint-disable-line react-hooks/exhaustive-deps
  const raw = st.data?.items[0];
  const item = raw && raw.gu === s.gu ? raw : undefined;      // 다른 구 값이 남아 보이지 않게
  const alert = !!item && isAlertState(item.state);
  // 예보 알림으로 들어온 표시는 한 번만 쓰고 지운다. 경보가 오면 상태가 다시 맨 위.
  useEffect(() => {
    if (focus === 'tomorrow') {
      setFocusT(true);
      router.setParams({ focus: undefined });
    }
  }, [focus]);
  useEffect(() => {
    if (alert) setFocusT(false);
  }, [alert]);
  return (
    <>
      <HomeBody st={st} tm={tm} item={item} picker={picker} setPicker={setPicker} focusTomorrow={focusT}
        prevEvening={meta?.demo?.running === true && meta.demo.phase === 'prev_evening'} />
    </>
  );
}

function HomeBody({ st, tm, item, picker, setPicker, focusTomorrow, prevEvening }: {
  st: St; tm: Tm; item: GuStatus | undefined; picker: boolean; setPicker: (v: boolean) => void; focusTomorrow: boolean; prevEvening: boolean;
}) {
  const onPickGu = () => setPicker(true);
  const place = usePlace();
  const { c, s: pal } = useTheme();
  const { s } = useSettings();
  const { notifPerm, online } = useLive();
  const data = st.data;
  const state = item?.state ?? 'unknown';
  const tone = pal[state];
  const alert = isAlertState(state) || state === 'heat';      // 위험 상태면 상태 카드 전체를 위험색으로
  const wantsShelter = alert;
  const [near, setNear] = useState<{ it: Shelter; pos: { lat: number; lon: number } } | null>(null);
  const [detail, setDetail] = useState(false);
  const prevState = useRef<string | null>(null);

  useEffect(() => {
    if (item && prevState.current && prevState.current !== item.state) AccessibilityInfo.announceForAccessibility(`${s.gu} ${item.state_label}. ${item.headline}`);
    prevState.current = item?.state ?? null;
  }, [item?.state]); // eslint-disable-line react-hooks/exhaustive-deps

  // 경보·폭염일 때만, 위치 권한이 이미 있으면 화면을 열 때 1회 조회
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

  const bar = <PlaceBar open={picker} onOpenChange={setPicker} right={item && !prevEvening ? <Txt tone="sub">{measuredAt(item.ozone.label_hour)}</Txt> : null} />;
  // 서울 밖이거나 위치를 못 써서 구가 없을 때만 구 고르기를 띄운다(수십 km 직선거리는 보여 주지 않음)
  const outside = place.status === 'outside' && s.guSource === 'gps';
  if (!s.gu || outside) {
    return (
      <Screen>
        {bar}
        <Card style={{ gap: space.md }}>
          <IconCircle name="MapPin" color={c.accent} bg={c.accentSoft} />
          <Txt v="heading">{outside ? '현재 위치가 서울 밖이에요' : place.status === 'locating' ? '현재 위치를 찾는 중…' : '볼 구를 골라 주세요'}</Txt>
          <Txt tone="sub">{outside ? '서울 구를 고르면 그 구 상태를 보여 줘요' : '위치를 켜면 지금 있는 구로 자동으로 바뀌어요'}</Txt>
          <Button kind="primary" label="구 고르기" onPress={onPickGu} />
        </Card>
      </Screen>
    );
  }

  const goList = () => router.push({ pathname: '/shelters', params: wantsShelter ? { from: 'alert' } : {} });
  const nearTime = near ? travelMain(near.it, s.travelMode).main : '';
  const footer = wantsShelter && near ? (
    <Button big kind="primary" icon="Navigation" label={`길찾기 · ${nearTime}`} a11yLabel={`${near.it.name}까지 길찾기, ${nearTime}`}
      onPress={() => openRoute(near.it, near.pos, s.travelMode)} />
  ) : (
    <Button big kind="primary" icon="Building2" label={!data && !online ? '저장된 쉼터 보기' : '가까운 쉼터 보기'} onPress={goList} />
  );

  // 예보: 지금 이미 폭염 특보 중이면 '폭염도 가능' 대신 오존만 말한다
  const fc = tm.data;
  const fcWarn = fc?.status === 'possible' || fc?.status === 'heat_possible';
  const fcToday = !!fc?.label.startsWith('오늘');
  const fcMessage = fc?.status === 'heat_possible' && fcToday && data?.heat_warning.active ? '오후엔 오존도 나빠질 수 있어요' : fc?.message;
  const fcTail = fc?.at_max != null && fc.status !== 'no_forecast' && fc.status !== 'heat_possible' ? ` · 낮 최고 체감 ${Math.round(fc.at_max)}℃` : '';
  const showForecast = focusTomorrow || prevEvening || !(alert && fcToday);
  const forecastBlock = (
    <View style={[{ gap: space.xs }, (focusTomorrow || prevEvening) && [styles.focus, { borderColor: c.text }]]}>
      <Txt v="label" tone="sub" accessibilityRole="header">{prevEvening ? '어제 저녁 7시 · 내일 예보' : fc?.label ?? '내일 예보'}</Txt>
      {fc ? (
        <View style={styles.row}>
          <Icon name={fcWarn ? 'TriangleAlert' : fc.status === 'no_forecast' || fc.status === 'weather_missing' ? 'CircleHelp' : 'CircleCheck'}
            color={fc.status === 'possible' ? pal.blind.fg : fc.status === 'heat_possible' ? pal.heat.fg : c.textSub} size={20} />
          <Txt style={{ flex: 1, fontWeight: '600' }}>{`${fcMessage}${fcTail}`}</Txt>
        </View>
      ) : (
        <Txt tone="sub">{tm.error ? '예보를 받지 못했어요' : '불러오는 중…'}</Txt>
      )}
      {fc?.status === 'possible' ? <Txt tone="sub">특보 없이 오존만 나쁜 날이 될 수 있어요</Txt> : null}
    </View>
  );

  // 원인이 된 칸의 값만 상태색으로(같은 문장을 다시 쓰지 않고 표시만)
  const ozoneCause = state === 'blind' || state === 'compound';
  const heatCause = state === 'heat' || state === 'compound';

  return (
    <Screen footer={footer}>
      {bar}

      {s.alerts && supported && notifPerm === 'denied' ? (
        <Pressable accessibilityRole="button" onPress={() => Linking.openSettings()} style={[styles.permLine, { borderColor: c.lineStrong }]}>
          <Icon name="Bell" color={c.textSub} size={20} />
          <Txt style={{ flex: 1 }}>휴대폰 알림이 꺼져 있어 경보가 오지 않아요</Txt>
          <Txt v="label">설정 열기</Txt>
        </Pressable>
      ) : null}

      {focusTomorrow || prevEvening ? forecastBlock : null}
      {prevEvening ? <Txt tone="sub">오늘 측정값은 내일 아침부터 나와요</Txt> : null}

      {!prevEvening && !data && st.loading ? <Txt v="title" tone="sub">불러오는 중…</Txt> : null}
      {!prevEvening && !data && st.error ? <ErrorBox big title="지금 상태를 못 불러왔어요" body="인터넷 연결을 확인해 주세요" onRetry={st.reload} /> : null}

      {!prevEvening && item && data ? (
        <>
          <Card bg={alert ? tone.solid : undefined} style={{ gap: space.sm }}>
            <View accessible accessibilityRole="summary" accessibilityLiveRegion="polite"
              accessibilityLabel={`${s.gu} ${item.state_label}. ${item.headline}. ${item.subline}`} style={{ gap: space.sm }}>
              <IconCircle name={STATE_ICON[state]} color={alert ? tone.onSolid : tone.fg} bg={alert ? c.onSolidCircle : tone.soft} />
              <Txt v="hero" color={alert ? tone.onSolid : c.text}>{item.headline}</Txt>
              <Txt color={alert ? tone.onSolidSub : c.textSub}>{item.subline}</Txt>
            </View>
          </Card>

          {wantsShelter && near ? (
            <Section title="가장 가까운 실내 쉼터" first>
              <Txt v="heading">{near.it.name}</Txt>
              <Txt>{[openText(near.it.open_now), distanceText(near.it.distance_m), hoursText(near.it.hours)].filter(Boolean).join(' · ')}</Txt>
              <Button kind="secondary" fg={c.text} icon="Building2" label="다른 쉼터 보기" onPress={goList} />
            </Section>
          ) : null}

          <View style={[styles.facts, { borderColor: c.line }]}>
            <Fact label="오존" value={ozoneWord(item.ozone.grade).replace('오존 ', '')} color={ozoneCause && !alert ? tone.fg : undefined} />
            <Fact label="체감온도" value={feelsLike(data.weather.feels_like_c).replace('체감 ', '')} />
            <Fact label="폭염 특보" value={data.heat_warning.known ? (data.heat_warning.active ? '발령 중' : '없음') : '확인 중'}
              color={heatCause && !alert ? pal.heat.fg : undefined} />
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
              {fc ? <Txt tone="sub">{`예보 출처: ${fc.source}`}</Txt> : null}
            </View>
          ) : null}
          {st.stale ? <StaleNote savedAt={st.savedAt} onRetry={st.reload} /> : null}
        </>
      ) : null}
    </Screen>
  );
}

function Fact({ label, value, color }: { label: string; value: string; color?: string }) {
  return (
    <View style={styles.fact} accessible accessibilityLabel={`${label} ${value}`}>
      <Txt tone="sub">{label}</Txt>
      <Txt v="bodyStrong" color={color}>{value}</Txt>
    </View>
  );
}

const styles = StyleSheet.create({
  guRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', minHeight: touch },
  guBtn: { flexDirection: 'row', alignItems: 'center', gap: space.xs, minHeight: touch },
  row: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  facts: { flexDirection: 'row', borderTopWidth: stroke.divider, borderBottomWidth: stroke.divider, paddingVertical: space.md },
  fact: { flex: 1, gap: space.xs },
  focus: { borderWidth: stroke.focus, borderRadius: radius, padding: space.lg },
  detailBtn: { flexDirection: 'row', alignItems: 'center', gap: space.xs, minHeight: touch },
  permLine: { flexDirection: 'row', alignItems: 'center', gap: space.sm, borderWidth: stroke.control, borderRadius: radius, padding: space.md, minHeight: touch },
});
