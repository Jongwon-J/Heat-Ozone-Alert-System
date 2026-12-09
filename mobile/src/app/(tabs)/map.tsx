/**
 * 지도: 카카오 지도 위 25개 구를 상태색(반투명) + 상태 아이콘으로. 전체/오존/폭염 바꾸기, 범례 다섯 칸(정보 없음 포함).
 * 처음 화면은 내 위치(데모 중엔 데모 예시 위치)의 구를 가운데로. 위험한 구마다 아이콘 하나(내 구·고른 구만 큰 원, 나머지는 작은 기호).
 * 구를 누르면 확대 + 아래 시트(구 요약·쉼터), 쉼터 핀·행을 누르면 경로(도보: 보행망 최단경로, 차: 카카오 길찾기).
 * 홈 '길찾기'·쉼터 행에서 들어오면(sid 파라미터) 그 쉼터까지 도보 경로를 바로 그린다.
 * 카카오 지도를 못 쓰면 SVG 구 지도로 대신한다.
 */
import { router, useFocusEffect, useLocalSearchParams } from 'expo-router';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { api } from '../../api/endpoints';
import type { ByGuResponse, GuStatus, RouteResponse, Shelter, StatusResponse, TravelMode } from '../../api/types';
import guLL from '../../assets/seoul_gu_ll.json';
import { Button } from '../../components/Button';
import { Card } from '../../components/Card';
import { Icon, IconCircle } from '../../components/Icon';
import { KakaoMap } from '../../components/KakaoMap';
import { ErrorBox, failText } from '../../components/Notice';
import { SERVER_TEXT } from '../../api/client';
import { Screen } from '../../components/Screen';
import { Badge, ScreenTitle } from '../../components/Section';
import { Segmented } from '../../components/Segmented';
import { SvgGuMap } from '../../components/SvgGuMap';
import { Toggle } from '../../components/Toggle';
import { Txt } from '../../components/Txt';
import type { LatLon, MapData } from '../../logic/mapHtml';
import { isDanger, layerKey, legendFor, measuredCaption, polyStyle, type Layer } from '../../logic/mapLayer';
import { STATE_ICON } from '../../logic/status';
import { distanceText, hoursText, shelterName, travelMain } from '../../logic/travel';
import { useCachedFetch } from '../../state/cache';
import { useLive } from '../../state/live';
import { usePlace } from '../../state/place';
import { openRoute } from '../../state/route';
import { useSettings } from '../../state/settings';
import { iconSize, mapFillOpacity, radii, shadow, space, touch, useTheme } from '../../theme';

type Gu = { gu: string; rings: LatLon[][]; c: LatLon; bbox: number[] };
const GUS = guLL.items as unknown as Gu[];
// 서울 전체: 25개 구 경계 상자를 합친 범위
const SEOUL_FIT: LatLon[] = [
  [Math.min(...GUS.map((g) => g.bbox[0])), Math.min(...GUS.map((g) => g.bbox[1]))],
  [Math.max(...GUS.map((g) => g.bbox[2])), Math.max(...GUS.map((g) => g.bbox[3]))],
];
/** 처음 화면: 내 구 경계 상자가 지도를 채우게(아주 조금만 넓혀 경계선이 가장자리에 붙지 않게) */
function homeFit(g: { bbox: number[] }, grow = 0.04): LatLon[] {
  const [a, b, c, d] = g.bbox;
  const dy = (c - a) * grow;
  const dx = (d - b) * grow;
  return [[a - dy, b - dx], [c + dy, d + dx]];
}
/** 좌표가 들어 있는 구(알림 속 쉼터처럼 구를 모를 때). 고리 안팎 판정(ray casting) */
function guAt(lat: number, lon: number): string | null {
  const inside = (r: LatLon[]) => {
    let hit = false;
    for (let i = 0, j = r.length - 1; i < r.length; j = i++) {
      const [yi, xi] = r[i];
      const [yj, xj] = r[j];
      if (yi > lat !== yj > lat && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) hit = !hit;
    }
    return hit;
  };
  return GUS.find((g) => g.rings.some(inside))?.gu ?? null;
}

type RouteState = { status: 'idle' | 'loading' | 'done'; r?: RouteResponse | null; mode: TravelMode };

export default function MapScreen() {
  const { s } = useSettings();
  const { tick, meta, dataKey } = useLive();
  const { c, s: pal } = useTheme();
  const place = usePlace();
  const [layer, setLayer] = useState<Layer>('overlap');
  const [sel, setSel] = useState<string | null>(null);
  const [shelters, setShelters] = useState<Shelter[]>([]);
  const [pin, setPin] = useState<Shelter | null>(null);
  const [route, setRoute] = useState<RouteState>({ status: 'idle', mode: s.travelMode });
  const [failed, setFailed] = useState(false);
  const [sheetH, setSheetH] = useState(0);
  const [origin, setOrigin] = useState<ByGuResponse['origin']>(null);
  // 홈·알림에서 들어온 경로는 탭을 떠나면(뒤로 가기 포함) 접는다: 다음에 지도 탭을 열면 처음 화면
  const entryRef = useRef<string | null>(null);
  useFocusEffect(useCallback(() => () => {
    if (!entryRef.current) return;
    entryRef.current = null;
    setEntry(null);
    setPin(null);
    setSel(null);
  }, []));
  // 홈·쉼터 행에서 넘어온 '이 쉼터까지 길찾기'. 그 구 쉼터를 받은 뒤 경로를 그린다
  const params = useLocalSearchParams<{ sid?: string; slat?: string; slon?: string; sgu?: string; from?: string }>();
  const [want, setWant] = useState<number | null>(null);
  // 홈·알림에서 경로로 바로 들어왔는지: 그렇다면 경로 시트의 '<'는 구 요약이 아니라 홈으로
  const [entry, setEntry] = useState<string | null>(null);
  useEffect(() => {
    if (!params.sid) return;
    const gu = params.sgu || guAt(Number(params.slat), Number(params.slon));
    router.setParams({ sid: undefined, slat: undefined, slon: undefined, sgu: undefined, from: undefined });
    if (!gu) return;
    setEntry(params.from ?? 'home');
    entryRef.current = params.from ?? 'home';
    setWant(Number(params.sid));
    setSel(gu);
  }, [params.sid]); // eslint-disable-line react-hooks/exhaustive-deps
  const demoRunning = !!meta?.demo?.running;
  // 데모 중엔 데모 시각 값만(저장값 이름에 데모 날짜를 넣어 실제 현재 시각 값이 섞이지 않게)
  const st = useCachedFetch<StatusResponse>(dataKey ? `status:all:${dataKey}` : null, () => api.status(), demoRunning ? tick : Math.floor(tick / 5));
  const byGu = useMemo(() => Object.fromEntries((st.data?.items ?? []).map((i) => [i.gu, i])) as Record<string, GuStatus>, [st.data]);
  const warn = !!st.data?.heat_warning.active;
  const warnKnown = st.data?.heat_warning.known !== false;
  const caption = st.data ? measuredCaption(st.data.items, st.data.as_of.slice(0, 10)) : null;
  const me = place.status === 'ok' && place.pos ? ([place.pos.lat, place.pos.lon] as LatLon) : null;
  // 내 구: 위치(데모 중엔 데모 예시 위치)로 잡힌 구. 위치가 없으면 서울 전체로 연다
  const myGu = place.status === 'ok' && place.gu ? GUS.find((x) => x.gu === place.gu) ?? null : null;

  // 구를 고르면 그 구 쉼터를 불러와 핀으로
  useEffect(() => {
    setPin(null);
    setShelters([]);
  }, [sel]);
  useEffect(() => {
    if (want == null) return;
    const it = shelters.find((x) => x.id === want);
    if (!it) return;
    setWant(null);
    setPin(it);
    loadRoute(it, 'walk');      // 홈 버튼이 '도보 N분'이라 도보 경로로 연다
  }, [want, shelters]); // eslint-disable-line react-hooks/exhaustive-deps
  // 데모: 가상 시각의 '시'가 바뀌면 열림·닫힘을 다시 받는다(고른 핀은 그대로)
  const demoHour = meta?.demo?.running ? meta.now.slice(0, 13) : '';
  useEffect(() => {
    if (!sel) return;
    let alive = true;
    // 거리 순(내 100m 칸 기준, 위치가 없으면 그 구 구청 기준). 좌표는 보내지 않는다
    api.byGu(sel, s.travelMode, place.status === 'ok' ? place.cell : null)
      .then((r) => alive && (setShelters(r.items), setOrigin(r.origin))).catch(() => {});
    return () => {
      alive = false;
    };
  }, [sel, s.travelMode, place.cell, demoHour]); // eslint-disable-line react-hooks/exhaustive-deps

  // 핀을 고르면 경로(내 위치 칸 번호 + 쉼터 번호만 보냄)
  const loadRoute = (it: Shelter, mode: TravelMode) => {
    setRoute({ status: place.cell ? 'loading' : 'done', r: null, mode });
    if (!place.cell) return;
    api.route(mode, place.cell, it.id)
      .then((r) => setRoute((p) => (p.mode === mode ? { status: 'done', r, mode } : p)))
      .catch(() => setRoute((p) => (p.mode === mode ? { status: 'done', r: null, mode } : p)));
  };
  const pickPin = (id: number) => {
    const it = shelters.find((x) => x.id === id);
    if (!it) return;
    setEntry(null);
    entryRef.current = null;
    setPin(it);
    loadRoute(it, route.mode);
  };

  const data = useMemo<MapData>(() => {
    const g = sel ? GUS.find((x) => x.gu === sel) : null;
    const r = route.r;
    let line: MapData['route'] = null;
    if (pin && me) {
      // 경로는 내 칸 가운데에서 시작하므로, 실제 내 위치 점에서 시작점까지 짧은 점선을 잇는다
      if (r?.available && r.coords?.length) line = { coords: r.coords, dashed: false, lead: [me, r.coords[0]] };
      else if (route.status === 'done' && route.mode === 'walk') line = { coords: [me, [pin.lat, pin.lon]], dashed: true, note: '실제 경로 아님' };
    }
    return {
      // 경로가 있으면 경로, 없으면(차 경로 실패 등) 내 위치와 쉼터, 그다음 구, 서울 전체
      viewKey: `${pin ? `pin:${pin.id}:${route.mode}:${line ? (line.dashed ? 'd' : 'r') : 'n'}` : g ? `gu:${g.gu}` : myGu ? `home:${myGu.gu}` : 'seoul'}:${sheetH}`,
      fit: pin && line ? line.coords
        : pin ? (me ? [me, [pin.lat, pin.lon]] : [[pin.lat - 0.003, pin.lon - 0.004], [pin.lat + 0.003, pin.lon + 0.004]])
          : g ? [[g.bbox[0], g.bbox[1]], [g.bbox[2], g.bbox[3]]] : myGu ? homeFit(myGu) : SEOUL_FIT,
      polys: GUS.map((x) => {
        const k = layerKey(byGu[x.gu], layer, warn, warnKnown);
        // 큰 원 아이콘은 내 구·고른 구만, 나머지 위험한 구는 작은 기호 하나(같은 큰 원이 20개씩 반복되지 않게)
        return { gu: x.gu, rings: x.rings, c: x.c, ...polyStyle(k), iconColor: pal[k].fg, selected: x.gu === sel, iconBig: x.gu === sel || x.gu === myGu?.gu };
      }).filter(() => !pin),      // 경로를 볼 때는 구 색을 빼서 길과 지도 글자가 잘 보이게
      pins: shelters.map((x) => ({ id: x.id, lat: x.lat, lon: x.lon, closed: x.open_now === false, selected: pin?.id === x.id,
        hi: pin?.id === x.id, label: pin?.id === x.id ? shelterName(x.name) : undefined })),
      pad: sel ? [24, 24, sheetH + 24, 24] : [20, 16, 20, 16],
      fill: !pin && !g && !!myGu,      // 처음 화면: 내 구가 지도를 채우게
      me, route: line, interactive: true, cluster: !!sel, accent: c.accent, polyOpacity: sel ? mapFillOpacity - 0.15 : mapFillOpacity,
    };
  }, [sel, pin, route, shelters, byGu, layer, warn, warnKnown, sheetH, me?.[0], me?.[1], myGu?.gu]); // eslint-disable-line react-hooks/exhaustive-deps

  const cur = sel ? byGu[sel] : undefined;
  // 시트 목록: 서버가 준 거리 순(내 위치 또는 구청 기준)
  const nearFirst = shelters;
  const alerts = (st.data?.items ?? []).filter((i) => isDanger(layerKey(i, layer, warn, warnKnown))).map((i) => i.gu);
  const toggle = (
    <Segmented label="지도에 보여 줄 것" value={layer} onChange={setLayer}
      items={[{ key: 'overlap', label: '전체' }, { key: 'ozone', label: '오존' }, { key: 'heat', label: '폭염' }]} />
  );

  if (failed) {
    // 대체: SVG 구 지도(스크롤 화면)
    return (
      <Screen>
        <ScreenTitle title="서울 지도" sub={caption ?? undefined} />
        {toggle}
        {!st.data && st.error ? <ErrorBox title={st.error === SERVER_TEXT ? SERVER_TEXT : '지도를 못 불러왔어요'} body={failText(st.error)} server={st.error === SERVER_TEXT} onRetry={st.reload} /> : null}
        {cur && st.data ? (
          <>
            <GuSummary g={cur} data={st.data} onClose={() => setSel(null)} />
            <Button small icon="Building2" label={`${cur.gu} 쉼터 목록`} onPress={() => router.push({ pathname: '/shelters', params: { gu: cur.gu } })} />
          </>
        ) : <Txt tone="sub">구를 누르면 그 구 상태가 나와요</Txt>}
        <SvgGuMap byGu={byGu} layer={layer} warn={warn} warnKnown={warnKnown} sel={sel} onPick={setSel} />
        <Legend layer={layer} />
      </Screen>
    );
  }

  return (
    <Screen scroll={false}>
      <ScreenTitle title="서울 지도" sub={caption ?? undefined} />
      {toggle}
      <View style={[styles.mapWrap, { backgroundColor: c.surface }]}>
        <KakaoMap data={data} style={StyleSheet.absoluteFill} onFail={() => setFailed(true)}
          a11yLabel={`서울 구별 상태 지도. ${alerts.length ? `주의가 필요한 구: ${alerts.join(', ')}` : '주의가 필요한 구 없음'}`}
          onMsg={(m) => {
            if (m.type === 'gu') {
              if (pin) return;
              setSel(m.gu);
            }
            if (m.type === 'pin') pickPin(m.id);
          }} />
        {sel && st.data ? (
          <View style={[styles.sheet, { backgroundColor: c.card }, shadow]} onLayout={(e) => setSheetH(Math.round(e.nativeEvent.layout.height))}>
            {pin ? (
              <PinSheet it={pin} route={route} hasPos={!!place.cell} home={!!entry}
                onBack={() => {
                  if (!entry) return setPin(null);
                  // 홈·알림에서 들어온 경로: 홈으로 돌아가고 지도는 처음 화면으로
                  setEntry(null);
                  setPin(null);
                  setSel(null);
                  router.navigate('/');
                }}
                onMode={(m) => loadRoute(pin, m)} onOpen={() => openRoute(pin, place.pos, route.mode)} />
            ) : cur ? (
              <>
                <GuSummary g={cur} data={st.data} onClose={() => setSel(null)} flat />
                <Txt v="caption" tone="sub" style={{ marginTop: space.sm }}>{shelters.length ? `쉼터 ${shelters.length}곳 · ${origin?.kind === 'office' ? `${origin.name} 기준 거리` : '가까운 순'} · 핀을 누르면 경로` : '쉼터 불러오는 중…'}</Txt>
                <ScrollView style={{ maxHeight: 88 }}>
                  {nearFirst.slice(0, 12).map((x) => (
                    <Pressable key={x.id} accessibilityRole="button" onPress={() => pickPin(x.id)} style={[styles.shRow, { borderBottomColor: c.line }]}>
                      <Icon name="Building2" color={x.open_now === false ? c.disabled : c.accent} size={iconSize.sm} />
                      <Txt numberOfLines={1} style={{ flex: 1 }} color={x.open_now === false ? c.textSub : c.text}>{shelterName(x.name)}</Txt>
                      {x.open_now === false ? <Badge label="닫힘" /> : null}
                      {x.minutes != null ? <Txt v="label" tone={x.open_now === false ? 'sub' : 'text'}>{travelMain(x, s.travelMode).main}</Txt> : null}
                    </Pressable>
                  ))}
                </ScrollView>
                <Button small label={`${cur.gu} 쉼터 목록`} onPress={() => router.push({ pathname: '/shelters', params: { gu: cur.gu } })} />
              </>
            ) : null}
          </View>
        ) : null}
      </View>
      {/* 범례는 지도 카드 밖 아래(지도 아래쪽을 가리지 않게). 좁으면 두 줄로 접힘 */}
      {!sel ? <Legend layer={layer} /> : null}
    </Screen>
  );
}

function Legend({ layer }: { layer: Layer }) {
  const { c, s: pal } = useTheme();
  return (
    <View style={styles.legend} accessibilityRole="text" accessibilityLabel={`범례: ${legendFor(layer).map((l) => l.t).join(', ')}`}>
      {legendFor(layer).map((l) => {
        const ps = polyStyle(l.k);
        return (
          <View key={l.k} style={styles.legItem}>
            {ps.fill ? (
              <View style={[styles.swatch, { backgroundColor: ps.fill }]}>
                <Icon name={STATE_ICON[l.k]} color={pal[l.k].onSolid} size={iconSize.xs} strokeWidth={2.4} />
              </View>
            ) : (
              <View style={[styles.swatch, { backgroundColor: c.card, borderWidth: 1.5, borderColor: ps.stroke, borderStyle: ps.dashed ? 'dashed' : 'solid' }]} />
            )}
            <Txt v="caption" style={{ color: l.k === 'safe' || l.k === 'unknown' ? c.textSub : pal[l.k].fg }}>{l.t}</Txt>
          </View>
        );
      })}
    </View>
  );
}

function GuSummary({ g, data, onClose, flat }: { g: GuStatus; data: StatusResponse; onClose: () => void; flat?: boolean }) {
  const { c, s: pal } = useTheme();
  const tone = pal[g.state];
  const today = data.as_of.slice(0, 10);
  const when = g.ozone.label_hour != null ? `${g.ozone.date && g.ozone.date < today ? '어제 ' : ''}${g.ozone.label_hour}시 측정` : null;
  const body = (
    <View style={{ gap: space.sm }}>
      <View style={styles.sumHead} accessible accessibilityLabel={`${g.gu}, ${g.state_label}`}>
        <IconCircle name={STATE_ICON[g.state]} color={tone.fg} bg={tone.soft} size="sm" />
        <View style={{ flex: 1 }}>
          <Txt v="heading">{g.gu}</Txt>
          <Txt v="label" color={tone.fg}>{g.state_label}</Txt>
        </View>
        <Pressable accessibilityRole="button" accessibilityLabel="닫기" onPress={onClose} style={styles.close}>
          <Icon name="X" color={c.textSub} size={iconSize.md} />
        </Pressable>
      </View>
      <View style={styles.facts}>
        <Txt>{`오존 ${g.ozone.ppm != null ? `${g.ozone.ppm.toFixed(3)}ppm` : '정보 없음'}${when ? ` · ${when}` : ''}`}</Txt>
        {g.ozone.stale ? <Badge label="지난 값" /> : null}
      </View>
      <Txt tone="sub">{`체감 ${data.weather.feels_like_c != null ? `${Math.round(data.weather.feels_like_c)}℃` : '정보 없음'} · 폭염특보 ${data.heat_warning.active ? (data.heat_warning.level && data.heat_warning.level !== '특보' ? data.heat_warning.level : '발령') : '없음'}`}</Txt>
    </View>
  );
  return flat ? body : <Card>{body}</Card>;
}

function PinSheet({ it, route, hasPos, home, onBack, onMode, onOpen }: {
  it: Shelter; route: RouteState; hasPos: boolean; home?: boolean; onBack: () => void; onMode: (m: TravelMode) => void; onOpen: () => void;
}) {
  const { c } = useTheme();
  const r = route.r;
  const ok = !!r?.available && r.minutes != null;
  const word = route.mode === 'walk' ? '도보' : '차';
  const main = !hasPos ? '내 위치를 켜면 경로가 나와요'
    : route.status === 'loading' ? '경로 찾는 중…'
      : ok ? `${word} ${route.mode === 'car' ? '약 ' : ''}${r!.minutes}분 · ${distanceText(r!.distance_m)}`
        : route.mode === 'walk' ? '보행 경로를 찾지 못했어요(점선은 실제 경로 아님)' : '차 경로를 불러오지 못했어요';
  return (
    <View style={{ gap: space.sm }}>
      <View style={styles.sumHead}>
        <Pressable accessibilityRole="button" accessibilityLabel={home ? '홈으로' : '구 요약으로'} onPress={onBack} style={styles.close}>
          <Icon name="ChevronLeft" color={c.text} size={iconSize.md} />
        </Pressable>
        <View style={{ flex: 1 }}>
          <Txt v="bodyStrong" numberOfLines={1}>{shelterName(it.name)}</Txt>
          <Txt v="caption" tone="sub" numberOfLines={1}>{`${it.indoor ?? '실내·야외 확인 중'} · ${hoursText(it.hours)}`}</Txt>
        </View>
        {it.open_now === false ? <Badge label="닫힘" /> : null}
      </View>
      <View style={styles.modes}>
        <Toggle label="도보" on={route.mode === 'walk'} onPress={() => onMode('walk')} />
        <Toggle label="차" on={route.mode === 'car'} onPress={() => onMode('car')} />
      </View>
      <Txt v={ok ? 'heading' : 'body'} tone={ok ? 'text' : 'sub'} accessibilityLiveRegion="polite">{main}</Txt>
      {ok && route.mode === 'car' ? <Txt v="caption" tone="sub">카카오 길찾기 경로 · 시간은 서울 평균 속도(22km/h) 기준</Txt> : null}
      <Button kind="primary" icon="Navigation" label="카카오맵에서 보기" onPress={onOpen} />
    </View>
  );
}

const styles = StyleSheet.create({
  mapWrap: { flex: 1, borderRadius: radii.card, overflow: 'hidden', minHeight: 360 },
  legend: { flexDirection: 'row', flexWrap: 'wrap', rowGap: space.xs, columnGap: space.md, marginTop: -space.sm, marginBottom: -space.lg },
  legItem: { flexDirection: 'row', alignItems: 'center', gap: space.xs, minHeight: 22 },
  swatch: { width: 18, height: 18, borderRadius: 5, alignItems: 'center', justifyContent: 'center' },
  sheet: { position: 'absolute', left: space.sm, right: space.sm, bottom: space.sm, borderRadius: radii.card, padding: space.lg, gap: space.xs },
  sumHead: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  close: { width: touch, height: touch, alignItems: 'center', justifyContent: 'center' },
  facts: { flexDirection: 'row', alignItems: 'center', gap: space.sm, flexWrap: 'wrap' },
  shRow: { flexDirection: 'row', alignItems: 'center', gap: space.sm, minHeight: touch, borderBottomWidth: 1 },
  modes: { flexDirection: 'row', gap: space.sm },
});
