/**
 * 홈: 맨 위 현재 구·갱신 시각 → 상태 카드(큰 상태 이름 + 오존 등급·체감온도·폭염특보 3칸 + 오존주의보 한 줄)
 * → '가장 가까운 쉼터 · 도보 N분 [길찾기]' 버튼(경보면 파란 채움) → 가까운 쉼터 지도 → 내일 예보.
 * 위험 상태면 상태 카드 전체가 위험색(흰 글자 7:1 이상). 오늘 측정값이 없으면 마지막 값과 시각을 '지난 값'으로(판정에는 안 씀).
 */
import * as Haptics from 'expo-haptics';
import { router, useFocusEffect, useLocalSearchParams } from 'expo-router';
import { useCallback, useEffect, useRef, useState } from 'react';
import { AccessibilityInfo, Linking, Pressable, StyleSheet, View } from 'react-native';
import { api } from '../../api/endpoints';
import type { GuStatus, Shelter, StatusResponse, Tomorrow } from '../../api/types';
import type { StateKey } from '../../theme';
import { Button } from '../../components/Button';
import { PlaceBar } from '../../components/PlaceBar';
import { Card } from '../../components/Card';
import { Icon, IconCircle } from '../../components/Icon';
import { ErrorBox, failText, StaleNote } from '../../components/Notice';
import { SERVER_TEXT } from '../../api/client';
import { Screen } from '../../components/Screen';
import { Badge } from '../../components/Section';
import { NearbyMap, type Highlight } from '../../components/NearbyMap';
import { NearestAction, type NearestTarget } from '../../components/NearestAction';
import { Txt } from '../../components/Txt';
import { clockOf, escalatedToAlert, isAlertState, STATE_ICON } from '../../logic/status';
import { useCachedFetch } from '../../state/cache';
import { useLive } from '../../state/live';
import { supported } from '../../state/notifications';
import { usePlace } from '../../state/place';
import { useSettings } from '../../state/settings';
import { iconSize, space, stroke, touch, useTheme } from '../../theme';

type St = ReturnType<typeof useCachedFetch<StatusResponse>>;
type Tm = ReturnType<typeof useCachedFetch<Tomorrow>>;

export default function Home() {
  const { s } = useSettings();
  const { tick, meta, dataKey } = useLive();
  const { focus, sid, sname, slat, slon } = useLocalSearchParams<{ focus?: string; sid?: string; sname?: string; slat?: string; slon?: string }>();
  const [highlight, setHighlight] = useState<Highlight>(null);
  const demoRunning = !!meta?.demo?.running && meta.demo.phase !== 'ended';
  // 저장값 이름에 데모 날짜/실서비스를 넣는다: 실제 현재 시각 값(예: '예보 기간 아님')이 데모 화면에 섞이지 않게
  const st = useCachedFetch<StatusResponse>(s.gu && dataKey ? `status:${s.gu}:${dataKey}` : null, () => api.status(s.gu!), demoRunning ? tick : Math.floor(tick / 5));
  const tm = useCachedFetch<Tomorrow>(dataKey ? `tomorrow:${dataKey}` : null, () => api.tomorrow(), demoRunning ? tick : Math.floor(tick / 30));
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
    // 발령 알림을 눌러 들어오면: 알림 속 쉼터를 지도 카드에서 강조
    if (focus === 'shelter') {
      setFocusT(false);
      setHighlight(sid && slat && slon ? { id: Number(sid), name: sname ?? '', lat: Number(slat), lon: Number(slon) } : null);
      router.setParams({ focus: undefined, sid: undefined, sname: undefined, slat: undefined, slon: undefined });
    }
  }, [focus]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (alert) setFocusT(false);
  }, [alert]);
  return (
    <>
      <HomeBody st={st} tm={tm} item={item} picker={picker} setPicker={setPicker} focusTomorrow={focusT} highlight={highlight}
        prevEvening={meta?.demo?.running === true && meta.demo.phase === 'prev_evening'} />
    </>
  );
}

function HomeBody({ st, tm, item, picker, setPicker, focusTomorrow, prevEvening, highlight }: {
  st: St; tm: Tm; item: GuStatus | undefined; picker: boolean; setPicker: (v: boolean) => void; focusTomorrow: boolean; prevEvening: boolean;
  highlight: Highlight;
}) {
  const onPickGu = () => setPicker(true);
  const place = usePlace();
  const { c, s: pal } = useTheme();
  const { s } = useSettings();
  const { notifPerm, meta } = useLive();
  // 데모: 가상 시각의 '시'가 바뀌면 쉼터 열림·닫힘을 다시 받는다
  const demoHour = meta?.demo?.running ? meta.now.slice(0, 13) : '';
  const example = !!meta?.demo?.running && !!meta.demo.scenario?.prev_evening_example;
  const data = st.data;
  const state = item?.state ?? 'unknown';
  const tone = pal[state];
  const danger = state !== 'safe' && state !== 'unknown';      // 위험 상태면 상태 카드 전체를 위험색으로
  const [near, setNear] = useState<{ items: Shelter[]; status: 'none' | 'loading' | 'ready' | 'error' }>({ items: [], status: 'none' });
  const [detail, setDetail] = useState(false);
  const prevState = useRef<{ gu: string; state: StateKey } | null>(null);

  useEffect(() => {
    const prev = prevState.current;
    if (item && prev && prev.state !== item.state) AccessibilityInfo.announceForAccessibility(`${s.gu} ${item.state_label}. ${item.subline}`);
    // 같은 구가 경보(사각지대·복합)로 올라가는 순간 한 번: 카드 색 전환이 시작되는 렌더와 같은 때.
    // 햅틱은 보조 신호일 뿐(꺼진 폰·안드로이드 일부는 무음) — 색·아이콘·글자·낭독이 그대로 전달한다.
    if (item && process.env.EXPO_OS !== 'web' && escalatedToAlert(prev, item)) {
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Warning).catch(() => {});
    }
    // 잠깐 값이 비어도(다시 불러오는 중) 지난 상태를 지우지 않는다. 구가 바뀐 것은 escalatedToAlert가 거른다.
    if (item) prevState.current = { gu: item.gu, state: item.state };
  }, [item?.gu, item?.state]); // eslint-disable-line react-hooks/exhaustive-deps

  // 가까운 쉼터: 위치가 잡히면 도보 기준으로 한 번(좌표는 요청 본문으로만)
  const pos = place.pos && place.status === 'ok' ? place.pos : null;
  useEffect(() => {
    if (!pos) return setNear({ items: [], status: place.status === 'locating' ? 'loading' : 'none' });
    let alive = true;
    setNear((n) => ({ ...n, status: n.items.length ? n.status : 'loading' }));
    api.nearest(pos.lat, pos.lon, 'walk', false, [])
      .then((r) => alive && setNear({ items: r.items, status: 'ready' }))
      .catch(() => alive && setNear({ items: [], status: 'error' }));
    return () => {
      alive = false;
    };
  }, [pos?.lat, pos?.lon, place.status, demoHour]); // eslint-disable-line react-hooks/exhaustive-deps

  const bar = <PlaceBar open={picker} onOpenChange={setPicker} right={data && !prevEvening ? <Txt tone="sub">{`${clockOf(data.as_of)} 갱신`}</Txt> : null} />;
  // 실사용 모드에서 서울 밖이거나 위치를 못 써서 구가 없을 때만 구 고르기를 띄운다(수십 km 직선거리는 보여 주지 않음).
  // 데모 모드에서는 구 고르기 없이 데모 예시 위치가 잡힐 때까지 기다린다
  const demoMode = meta?.mode === 'demo';
  const outside = !demoMode && place.status === 'outside' && s.guSource === 'gps';
  if (!s.gu || outside) {
    return (
      <Screen>
        {bar}
        <Card style={{ gap: space.md }}>
          <IconCircle name="MapPin" color={c.accent} bg={c.accentSoft} />
          <Txt v="heading">{outside ? '현재 위치가 서울 밖이에요' : demoMode || place.status === 'locating' ? '현재 위치를 찾는 중…' : '볼 구를 골라 주세요'}</Txt>
          {!demoMode ? <Txt tone="sub">{outside ? '서울 구를 고르면 그 구 상태를 보여 줘요' : '위치를 켜면 지금 있는 구로 바뀌어요'}</Txt> : null}
          {!demoMode ? <Button kind="primary" label="구 고르기" onPress={onPickGu} /> : null}
        </Card>
      </Screen>
    );
  }

  // 예보: 지금 이미 폭염 특보 중이면 '폭염도 가능' 대신 오존만 말한다
  const fc = tm.data;
  const fcWarn = fc?.status === 'possible' || fc?.status === 'heat_possible';
  const fcToday = !!fc?.label.startsWith('오늘');
  const fcMessage = fc?.status === 'heat_possible' && fcToday && data?.heat_warning.active ? '오후엔 오존도 나빠질 수 있어요' : fc?.message;
  const fcTone = fc?.status === 'possible' ? pal.blind : fc?.status === 'heat_possible' ? pal.heat : null;
  const forecastCard = (
    <Card style={[{ gap: space.sm }, (focusTomorrow || prevEvening) && { borderWidth: stroke.focus, borderColor: c.accent }]}>
      <View style={styles.fcHead}>
        <Txt v="label" tone="sub" accessibilityRole="header">{prevEvening ? '어제 저녁 7시 · 내일 예보' : fc?.label ?? '내일 예보'}</Txt>
        {(prevEvening && example) || (!prevEvening && fc?.example) ? <Badge label="예시" color={c.textSub} bg={c.surface} /> : null}
      </View>
      {fc ? (
        <View style={styles.fcRow}>
          <IconCircle name={fcWarn ? 'TriangleAlert' : fc.status === 'no_forecast' || fc.status === 'weather_missing' ? 'CircleHelp' : 'CircleCheck'}
            color={fcTone?.fg ?? c.textSub} bg={fcTone?.soft ?? c.surface} size="sm" />
          <View style={{ flex: 1, gap: space.xxs }}>
            <Txt v="bodyStrong">{fcMessage}</Txt>
            {fc.at_max != null && fc.status !== 'no_forecast' ? <Txt tone="sub">{`낮 최고 체감 ${Math.round(fc.at_max)}℃`}</Txt> : null}
          </View>
        </View>
      ) : (
        <Txt tone="sub">{tm.error ? '예보를 받지 못했어요' : '불러오는 중…'}</Txt>
      )}
      {fc?.status === 'possible' ? <Txt tone="sub">특보 없이 오존만 나쁠 수 있어요</Txt> : null}
    </Card>
  );

  const oz = item?.ozone;
  const today = data?.as_of.slice(0, 10);
  const ozWhen = oz?.label_hour != null ? `${oz.date && today && oz.date < today ? '어제 ' : ''}${oz.label_hour}시 기준` : null;
  const onSolid = danger ? tone.onSolid : c.text;
  const onSub = danger ? tone.onSolidSub : c.textSub;
  // 지금 할 일: 알림으로 들어왔으면 알림 속 쉼터, 아니면 가장 가까운 쉼터(도보)
  // 내 위치에서 2km 넘게 떨어진 알림 속 쉼터(다른 동네 예시 알림)는 쓰지 않는다(지도 카드와 같은 기준)
  const hl = highlight && (!pos || Math.hypot((highlight.lat - pos.lat) * 111, (highlight.lon - pos.lon) * 88.4) <= 2) ? highlight : null;
  const target: NearestTarget | undefined = (hl && near.items.find((x) => x.id === hl.id)) || hl || near.items[0];
  const warnText = !data ? '' : !data.heat_warning.known ? '확인 중' : data.heat_warning.active ? (data.heat_warning.level && data.heat_warning.level !== '특보' ? data.heat_warning.level : '발령') : '없음';

  return (
    <Screen>
      {bar}

      {s.alerts && supported && notifPerm === 'denied' ? (
        <Card onPress={() => Linking.openSettings()} style={styles.permLine} pad={space.md}>
          <Icon name="Bell" color={c.textSub} size={iconSize.md} />
          <Txt style={{ flex: 1 }}>휴대폰 알림이 꺼져 있어요</Txt>
          <Txt v="label" color={c.accent}>설정 열기</Txt>
        </Card>
      ) : null}

      {focusTomorrow || prevEvening ? forecastCard : null}
      {prevEvening ? <Txt tone="sub">오늘 측정값은 아침부터 나와요</Txt> : null}

      {!prevEvening && !data && st.loading ? <Card><Txt v="heading" tone="sub">불러오는 중…</Txt></Card> : null}
      {!prevEvening && !data && st.error ? <ErrorBox big title={st.error === SERVER_TEXT ? SERVER_TEXT : '지금 상태를 못 불러왔어요'} body={failText(st.error)} server={st.error === SERVER_TEXT} onRetry={st.reload} /> : null}

      {!prevEvening && item && data ? (
        <Card bg={danger ? tone.solid : undefined} colorTransition style={{ gap: space.lg }}>
          <View accessible accessibilityRole="summary" accessibilityLiveRegion="polite"
            accessibilityLabel={`${s.gu} ${item.state_label}. ${item.subline}`} style={styles.stateHead}>
            <IconCircle name={STATE_ICON[state]} color={danger ? tone.onSolid : tone.fg} bg={danger ? c.onSolidCircle : tone.soft} size="md" />
            <View style={{ flex: 1, gap: space.xxs }}>
              <Txt v="hero" color={onSolid}>{item.state_label}</Txt>
              <Txt color={onSub}>{item.subline}</Txt>
            </View>
          </View>
          <View style={[styles.cells, { borderTopColor: danger ? c.onSolidCircle : c.line }]}>
            {/* 오존은 등급(말)을 크게, ppm 숫자는 작게: 일하는 사람의 판단 기준은 '나쁨'이다 */}
            <Cell label="오존" color={onSolid} sub={onSub}
              value={oz?.ppm == null ? '–' : oz.grade ?? oz.ppm.toFixed(3)}
              foot={oz?.ppm == null ? '측정값 없음' : `${oz.grade ? `${oz.ppm.toFixed(3)}ppm` : 'ppm'}${oz.stale && ozWhen ? ` · ${ozWhen}` : ''}`}
              badge={oz?.stale ? '지난 값' : undefined} danger={danger} solid={tone.solid} />
            <View style={[styles.vline, { backgroundColor: danger ? c.onSolidCircle : c.line }]} />
            <Cell label="체감온도" color={onSolid} sub={onSub} danger={danger}
              value={data.weather.feels_like_c != null ? `${Math.round(data.weather.feels_like_c)}` : '–'} unit={data.weather.feels_like_c != null ? '℃' : undefined}
              foot={data.weather.label_hour != null ? `${data.weather.label_hour}시 기준` : ''} />
            <View style={[styles.vline, { backgroundColor: danger ? c.onSolidCircle : c.line }]} />
            <Cell label="폭염특보" color={onSolid} sub={onSub} danger={danger} value={warnText} foot="서울" />
          </View>
          {/* 공식 오존주의보는 카드 밖 알약이 아니라 카드 안 한 줄(위계 하나로) */}
          {data.ozone_advisory?.active ? (
            <View accessible accessibilityRole="text" accessibilityLabel={`공식 오존주의보 발령 중, ${data.ozone_advisory.area} ${data.ozone_advisory.from}시 발령, ${data.ozone_advisory.source}`}
              style={[styles.advisory, { borderTopColor: danger ? c.onSolidCircle : c.line }]}>
              <Icon name="Wind" color={danger ? onSolid : pal.blind.fg} size={iconSize.md} />
              <Txt v="label" color={danger ? onSolid : pal.blind.fg} style={{ flex: 1 }}>
                {`오존주의보 발령 중 · ${data.ozone_advisory.area} ${data.ozone_advisory.from}시`}
              </Txt>
            </View>
          ) : null}
        </Card>
      ) : null}

      {!prevEvening && item && data && target ? <NearestAction it={target} alert={danger} fromAlert={!!hl && target.id === hl.id} /> : null}

      {!prevEvening && item && data ? <NearbyMap pos={pos} items={near.items} status={near.status} highlight={highlight} skip={target?.id} onAsk={() => place.refresh({ ask: true })} /> : null}

      {!prevEvening && !focusTomorrow ? forecastCard : null}

      {!prevEvening && item && data ? (
        <>
          <Pressable accessibilityRole="button" accessibilityState={{ expanded: detail }} onPress={() => setDetail(!detail)} style={styles.detailBtn}>
            <Txt v="label" tone="sub">자료 출처</Txt>
            <Icon name={detail ? 'ChevronUp' : 'ChevronDown'} color={c.textSub} size={iconSize.sm} />
          </Pressable>
          {detail ? (
            <View style={{ gap: space.xs }}>
              <Txt v="caption" tone="sub">{data.notice}</Txt>
              <Txt v="caption" tone="sub">{`오존: ${item.ozone.station} 1시간 평균, 나쁨 기준 0.091ppm`}</Txt>
              <Txt v="caption" tone="sub">{`체감온도: ${data.weather.station}`}</Txt>
              <Txt v="caption" tone="sub">{`폭염특보: ${data.heat_warning.method}`}</Txt>
              {fc ? <Txt v="caption" tone="sub">{`예보: ${fc.source}`}</Txt> : null}
            </View>
          ) : null}
          {st.stale ? <StaleNote savedAt={st.savedAt} onRetry={st.reload} /> : null}
        </>
      ) : null}
    </Screen>
  );
}

/** 상태 카드의 숫자 칸: 작은 이름 → 큰 숫자(+단위) → 작은 설명. */
function Cell({ label, value, unit, foot, badge, color, sub, danger, solid }: {
  label: string; value: string; unit?: string; foot?: string | null; badge?: string; color: string; sub: string; danger: boolean; solid?: string;
}) {
  const { c } = useTheme();
  return (
    <View style={styles.cell} accessible accessibilityLabel={`${label} ${value}${unit ?? ''}${foot ? `, ${foot}` : ''}${badge ? `, ${badge}` : ''}`}>
      {/* 카드 안 글자는 15px 이상(햇빛 아래에서 13px 보조 글자가 먼저 사라짐) */}
      <Txt v="callout" color={sub}>{label}</Txt>
      <View style={styles.numRow}>
        <Txt v="num" color={color} numberOfLines={1} adjustsFontSizeToFit>{value}</Txt>
        {unit ? <Txt v="callout" color={sub}>{unit}</Txt> : null}
      </View>
      {foot ? <Txt v="callout" color={sub} numberOfLines={2}>{foot}</Txt> : null}
      {badge ? <Badge big label={badge} color={danger && solid ? solid : c.textSub} bg={danger ? color : c.surface} /> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  stateHead: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  cells: { flexDirection: 'row', borderTopWidth: stroke.divider, paddingTop: space.md },
  cell: { flex: 1, gap: space.xxs, paddingHorizontal: space.xs },
  vline: { width: stroke.divider, marginVertical: space.xs },
  numRow: { flexDirection: 'row', alignItems: 'baseline', gap: 3 },
  fcRow: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  fcHead: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  detailBtn: { flexDirection: 'row', alignItems: 'center', gap: space.xs, minHeight: touch, alignSelf: 'flex-start' },
  advisory: { flexDirection: 'row', alignItems: 'center', gap: space.sm, borderTopWidth: stroke.divider, paddingTop: space.md, marginTop: -space.xs },
  permLine: { flexDirection: 'row', alignItems: 'center', gap: space.sm, minHeight: touch },
});
