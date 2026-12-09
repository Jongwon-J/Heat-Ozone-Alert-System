/**
 * 쉼터: 맨 위 '현재 위치: OO동 · N분 전 확인' + 위치 새로고침. 도보/차, 거리 순(닫힌 곳도 자리 그대로, 흐리게 + '닫힘').
 * 쉼터들은 카드 하나 안에 구분선으로 묶은 목록(쉼터마다 카드를 따로 두지 않음). 행 오른쪽에 '도보 4분 · 320m'를 크게,
 * 아래 파란 '길찾기' 주 버튼(이 화면의 주된 일). 다른 지도 앱은 '…' 또는 길찾기 길게 누르기. 필터 칩은 한 줄 가로 스크롤.
 * 위치를 못 쓰거나 서울 밖이면 구별 목록. 연결이 끊기면 저장해 둔 목록을 직선거리로.
 */
import { router, useFocusEffect, useLocalSearchParams } from 'expo-router';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Linking, Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { api } from '../../api/endpoints';
import type { ByGuResponse, NearestResponse, Shelter, TravelMode } from '../../api/types';
import { Button } from '../../components/Button';
import { Card } from '../../components/Card';
import { GuPicker } from '../../components/GuPicker';
import { Icon } from '../../components/Icon';
import { Screen } from '../../components/Screen';
import { Badge, ScreenTitle } from '../../components/Section';
import { Segmented } from '../../components/Segmented';
import { Toggle } from '../../components/Toggle';
import { Txt } from '../../components/Txt';
import { ago } from '../../logic/status';
import { distanceText, hoursText, indoorText, MODE_LABEL, shelterName, TRAVEL_ITEMS, travelMain, travelNote } from '../../logic/travel';
import { useLive } from '../../state/live';
import { canAskLocation, requestPermission } from '../../state/location';
import { usePlace } from '../../state/place';
import { chooseRouteApp, openRoute } from '../../state/route';
import { useSettings } from '../../state/settings';
import { filterShelters, loadAllShelters, nearestOffline } from '../../state/shelterCache';
import { cardPad, iconSize, radii, screenPad, space, stroke, touch, useTheme } from '../../theme';

type Phase = 'locating' | 'loading' | 'ready' | 'denied' | 'byGu' | 'offline' | 'error' | 'outside';
type Opts = { relocate?: boolean; m?: TravelMode; indoor?: boolean; worker?: boolean };

/** 같은 주소(괄호 속 상세 제외)가 목록에 둘 이상이면 '같은 건물' */
const addrKey = (a: string | null) => (a ? a.replace(/^서울특별시\s*/, '').replace(/\s*\(.*\)\s*$/, '').replace(/\s+/g, ' ').trim() : '');

export default function Shelters() {
  const params = useLocalSearchParams<{ from?: string; gu?: string }>();
  const { s, update } = useSettings();
  const { meta, reRegister, dismissBanner, banner, tick, conn } = useLive();
  const place = usePlace();
  const { c } = useTheme();
  const mode = s.travelMode;
  const [indoorOnly, setIndoorOnly] = useState(params.from === 'alert');
  const [workerOnly, setWorkerOnly] = useState(false);
  const [openOnly, setOpenOnly] = useState(false);
  const [phase, setPhase] = useState<Phase>('locating');
  const [res, setRes] = useState<NearestResponse | null>(null);
  const [list, setList] = useState<Shelter[]>([]);
  const [origin, setOrigin] = useState<ByGuResponse['origin']>(null);
  const [listGu, setListGu] = useState<string | null>(params.gu ?? s.gu);
  const [picker, setPicker] = useState(false);
  const [showAll, setShowAll] = useState(false);
  const seq = useRef(0);          // 늦게 온 이전 응답 무시
  const pos = place.status === 'ok' ? place.pos : null;

  const myCell = place.status === 'ok' ? place.cell : null;
  const latest = useRef({ mode, indoorOnly, workerOnly, listGu, phase, cell: myCell });
  latest.current = { mode, indoorOnly, workerOnly, listGu, phase, cell: myCell };

  // 구 목록: 서울 안 위치(칸)가 있으면 내 위치 기준, 없으면(서울 밖·위치 없음) 그 구 구청 기준 거리 순
  const loadGu = useCallback(async (gu: string | null, indoor: boolean, worker: boolean, cell?: string | null, m?: TravelMode) => {
    const my = ++seq.current;
    setShowAll(false);
    if (!gu) return setList([]);
    try {
      const r = await api.byGu(gu, m ?? latest.current.mode, cell ?? null);
      if (my !== seq.current) return;
      setOrigin(r.origin);
      setList(filterShelters(r.items, indoor, worker));
    } catch {
      const all = (await loadAllShelters()) ?? [];
      if (my !== seq.current) return;
      setOrigin(null);
      setList(filterShelters(all.filter((x) => x.gu === gu), indoor, worker));
    }
  }, []);

  const load = useCallback(async (o: Opts = {}) => {
    const L = latest.current;
    const m = o.m ?? L.mode;
    const indoor = o.indoor ?? L.indoorOnly;
    const worker = o.worker ?? L.workerOnly;
    // 위치를 거부했거나 구 목록을 보는 중이면 다시 묻지 않는다('위치 새로고침'을 누를 때만)
    if ((L.phase === 'denied' || L.phase === 'byGu' || L.phase === 'outside') && !o.relocate) return loadGu(L.listGu, indoor, worker, L.phase === 'byGu' ? L.cell : null, m);
    const my = ++seq.current;
    setPhase('locating');
    const p = await place.refresh({ ask: true, force: !!o.relocate });
    if (my !== seq.current) return;
    if (p.status === 'outside') {
      setPhase('outside');
      return loadGu(L.listGu, indoor, worker, null, m);
    }
    if (!p.pos || (p.status !== 'ok' && p.status !== 'error')) {
      setPhase(p.status === 'denied' ? 'denied' : 'error');
      return loadGu(L.listGu, indoor, worker, null, m);
    }
    if (o.relocate && s.shareLocation) reRegister();
    setPhase('loading');
    try {
      const r = await api.nearest(p.pos.lat, p.pos.lon, m, indoor, worker ? ['mobile_worker'] : []);
      if (my !== seq.current) return;
      if (r.out_of_seoul) {
        setPhase('outside');
        return loadGu(L.listGu, indoor, worker, null, m);
      }
      setRes(r);
      setPhase('ready');
    } catch {
      const all = await loadAllShelters();
      if (my !== seq.current) return;
      if (all?.length) {
        setList(nearestOffline(filterShelters(all, indoor, worker), p.pos));
        setPhase('offline');
      } else setPhase('error');
    }
  }, [loadGu, reRegister, s.shareLocation, place.refresh]); // eslint-disable-line react-hooks/exhaustive-deps

  // 화면에 들어올 때 1회(백그라운드 위치 추적 없음). 파라미터는 ref로 한 번만 읽고 지운다.
  const paramsRef = useRef(params);
  paramsRef.current = params;
  const run = useCallback(() => {
    const pr = paramsRef.current;
    if (banner?.kind === 'issue') dismissBanner();
    if (pr.gu) {
      setListGu(pr.gu);
      setPhase('byGu');
      latest.current.phase = 'byGu';
      loadGu(pr.gu, latest.current.indoorOnly, latest.current.workerOnly, latest.current.cell);
      router.setParams({ gu: undefined });
    } else if (pr.from === 'alert') {
      setIndoorOnly(true);
      latest.current.indoorOnly = true;
      if (latest.current.phase === 'byGu') latest.current.phase = 'locating';
      load({ indoor: true });
      router.setParams({ from: undefined });
    } else load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [banner?.kind, loadGu, load]);
  const runRef = useRef(run);
  runRef.current = run;
  useFocusEffect(useCallback(() => runRef.current(), []));
  useEffect(() => {
    if (params.gu || params.from) run();
  }, [params.gu, params.from]); // eslint-disable-line react-hooks/exhaustive-deps

  // 데모: 가상 시각의 '시'가 바뀌면 열림·닫힘을 다시 받는다
  const demoHour = meta?.demo?.running ? meta.now.slice(0, 13) : '';
  const firstHour = useRef(true);
  useEffect(() => {
    if (firstHour.current) {
      firstHour.current = false;
      return;
    }
    if (demoHour) load();
  }, [demoHour]); // eslint-disable-line react-hooks/exhaustive-deps

  const change = (o: { m?: TravelMode; indoor?: boolean; worker?: boolean }) => {
    if (o.m) update({ travelMode: o.m });
    if (o.indoor !== undefined) setIndoorOnly(o.indoor);
    if (o.worker !== undefined) setWorkerOnly(o.worker);
    load(o);
  };

  const travelCfg = meta?.travel?.[mode] ?? res?.travel;
  const note = travelNote(mode, travelCfg);
  const byGuMode = phase === 'denied' || phase === 'error' || phase === 'byGu' || phase === 'outside';
  const near = (res?.items ?? []).filter((x) => !openOnly || x.open_now === true);
  const guList = list.filter((x) => !openOnly || x.open_now === true);
  const shown = showAll ? guList : guList.slice(0, 30);
  const same = useMemo(() => {
    const cnt: Record<string, number> = {};
    for (const x of [...(res?.items ?? []), ...list]) {
      const k = addrKey(x.address);
      if (k) cnt[k] = (cnt[k] ?? 0) + 1;
    }
    return (x: Shelter) => (cnt[addrKey(x.address)] ?? 0) > 1;
  }, [res, list]);
  void tick;    // '몇 분 전'을 주기적으로 다시 그리기

  const locLine = place.at && place.dong
    ? `현재 위치: ${place.dong} · ${ago(place.at, Date.now())} 확인`
    : phase === 'locating' ? '현재 위치를 찾는 중…' : phase === 'outside' ? '현재 위치: 서울 밖' : phase === 'denied' ? '위치를 쓰지 않는 중' : '현재 위치를 모름';

  return (
    <Screen>
      <ScreenTitle title={byGuMode ? '쉼터' : '가까운 쉼터'} />
      <View style={styles.locRow}>
        <Icon name="MapPin" color={c.textSub} size={iconSize.sm} />
        <Txt tone="sub" style={{ flex: 1 }} numberOfLines={1} accessibilityLiveRegion="polite">{locLine}</Txt>
        <Pressable accessibilityRole="button" accessibilityLabel="위치 새로고침" hitSlop={{ top: 6, bottom: 6 }} onPress={async () => {
          if (phase === 'denied' && !(await canAskLocation())) return Linking.openSettings();
          if (phase === 'denied') await requestPermission();
          latest.current.phase = 'locating';
          load({ relocate: true });
        }} style={[styles.refresh, { backgroundColor: c.card, borderColor: c.line }]}>
          <Icon name="RefreshCw" color={c.accent} size={iconSize.sm} />
          <Txt v="label" color={c.accent}>위치 새로고침</Txt>
        </Pressable>
      </View>

      <Segmented label="이동 수단" value={mode} onChange={(m) => change({ m })} items={TRAVEL_ITEMS} />
      {/* 필터 칩은 한 줄(가로로 밀기): 위쪽 조작이 두 줄로 늘어나 첫 쉼터를 밀어내지 않게 */}
      <ScrollView horizontal showsHorizontalScrollIndicator={false} style={styles.chipScroll} contentContainerStyle={styles.toggles}>
        <Toggle label="지금 열린 곳만" on={openOnly} onPress={() => setOpenOnly(!openOnly)} />
        <Toggle label="실내만" on={indoorOnly} onPress={() => change({ indoor: !indoorOnly })} />
        <Toggle label="이동노동자 쉼터" on={workerOnly} onPress={() => change({ worker: !workerOnly })} />
      </ScrollView>

      {(phase === 'locating' || phase === 'loading') && !res ? <Txt v="bodyLg" tone="sub">가까운 쉼터를 찾는 중…</Txt> : null}

      {byGuMode ? (
        <View style={{ gap: space.md }}>
          {phase === 'outside' ? (
            <Card style={{ gap: space.xs }}>
              <Txt v="heading">현재 위치가 서울 밖이에요</Txt>
              <Txt tone="sub">서울 구를 골라 쉼터를 볼 수 있어요</Txt>
            </Card>
          ) : null}
          {phase === 'denied' ? (
            <Card style={{ gap: space.sm }}>
              <Txt v="heading">위치를 켜면 가까운 순으로 보여요</Txt>
              <Button kind="primary" icon="LocateFixed" label="위치 켜기" onPress={async () => {
                if (!(await canAskLocation())) return Linking.openSettings();
                await requestPermission();
                latest.current.phase = 'locating';
                load({ relocate: true });
              }} />
            </Card>
          ) : null}
          <View style={styles.guRow}>
            <View style={{ flex: 1 }}>
              <Txt v="heading">{`${listGu ?? '구 미선택'} 쉼터 ${guList.length}곳`}</Txt>
              <Txt tone="sub" accessibilityLiveRegion="polite">{origin ? `${origin.kind === 'office' ? origin.name : '내 위치'} 기준 거리 · 가까운 순` : '지금 열린 곳부터'}</Txt>
            </View>
            {meta?.mode !== 'demo' ? <Button small label="다른 구" onPress={() => setPicker(true)} /> : null}
          </View>
          {phase === 'byGu' ? <Button icon="LocateFixed" label="내 주변으로 돌아가기" onPress={() => { latest.current.phase = 'locating'; load({ relocate: true }); }} /> : null}
          <List>{shown.map((it, i) => <Row key={it.id} it={it} mode={mode} origin={pos} hideTime={!origin} straight={it.straight} same={same(it)} last={i === shown.length - 1} />)}</List>
          {guList.length > shown.length ? <Button label={`나머지 ${guList.length - shown.length}곳 더 보기`} onPress={() => setShowAll(true)} /> : null}
        </View>
      ) : null}

      {phase === 'offline' ? (
        <View>
          <Txt tone="sub" style={{ marginBottom: space.sm }}>{conn === 'offline' ? '인터넷이 끊겨 저장된 목록을 직선거리 순으로 보여요' : '서버에 연결할 수 없어 저장된 목록을 직선거리 순으로 보여요'}</Txt>
          <List>{list.map((it, i) => <Row key={it.id} it={it} mode={mode} origin={pos} straight same={same(it)} last={i === list.length - 1} />)}</List>
        </View>
      ) : null}

      {(phase === 'ready' || phase === 'loading' || phase === 'locating') && res ? (
        <View style={{ opacity: phase === 'ready' ? 1 : 0.6 }}>
          {res.approximate_cell ? <Txt tone="sub" style={styles.note}>바로 옆에 길 정보가 없어 가까운 길 기준으로 쟀어요</Txt> : null}
          {res.fallback_straight ? <Txt tone="sub" style={styles.note}>조건에 맞는 쉼터가 가까이 없어 직선거리로 쟀어요</Txt> : null}
          {near.length === 0 ? <Txt v="bodyLg">{openOnly && res.items.length ? '가까운 쉼터가 지금 모두 닫혀 있어요' : '조건에 맞는 쉼터가 없어요'}</Txt> : null}
          {near.length ? <List>{near.map((it, i) => <Row key={it.id} it={it} mode={mode} origin={pos} straight={res.fallback_straight} same={same(it)} last={i === near.length - 1} />)}</List> : null}
        </View>
      ) : null}

      <View style={{ gap: space.xs }}>
        {note ? <Txt v="caption" tone="sub">{note}</Txt> : null}
        {byGuMode && origin ? <Txt v="caption" tone="sub">거리는 보행 길 기준이에요</Txt> : null}
        <Txt v="caption" tone="sub">공휴일엔 운영시간이 다를 수 있어요</Txt>
      </View>

      <GuPicker visible={picker} value={listGu} onClose={() => setPicker(false)}
        onPick={(g) => { setListGu(g); loadGu(g, indoorOnly, workerOnly, phase === 'byGu' ? myCell : null); }} />
    </Screen>
  );
}

/** 쉼터 묶음: 흰 카드 하나 안에 행을 구분선으로(Everything's a Card 피하기) */
function List({ children }: { children: React.ReactNode }) {
  return <Card pad={0}>{children}</Card>;
}

function Row({ it, mode, origin, straight, hideTime, same, last }: {
  it: Shelter; mode: TravelMode; origin: { lat: number; lon: number } | null; straight?: boolean; hideTime?: boolean; same?: boolean; last?: boolean;
}) {
  const { c } = useTheme();
  const t = travelMain(it, mode, straight);
  const closed = it.open_now === false;
  const meta = [indoorText(it.indoor), it.kind_label].join(' · ');
  const addr = it.address ? it.address.replace(/^서울특별시\s*/, '').replace(/\s*\(.*\)\s*$/, '') : null;
  const dist = !t.distanceOnly && it.distance_m != null ? distanceText(it.distance_m) : null;
  const more = () => chooseRouteApp(it, origin, mode);
  return (
    <View style={[styles.row, !last && { borderBottomWidth: stroke.divider, borderBottomColor: c.line }]}>
      <View accessible accessibilityLabel={`${shelterName(it.name)}${closed ? ', 지금 닫힘' : ''}${hideTime ? '' : `, ${t.main}${dist ? ` ${dist}` : ''}`}${same ? ', 같은 건물에 다른 쉼터 있음' : ''}, ${meta}, ${hoursText(it.hours)}`}
        style={styles.rowTop}>
        {/* 닫힌 곳: 이름·시간을 회색으로(배지는 읽히게 흐리지 않음) */}
        <View style={{ flex: 1, gap: space.xs }}>
          <Txt v="bodyStrong" numberOfLines={2} color={closed ? c.textSub : undefined}>{shelterName(it.name)}</Txt>
          {closed || same ? (
            <View style={styles.badges}>
              {closed ? <Badge label="닫힘" color={c.text} bg={c.surface} /> : null}
              {same ? <Badge label="같은 건물" color={c.accent} bg={c.accentSoft} /> : null}
            </View>
          ) : null}
          <Txt v="caption" tone="sub">{`${meta} · ${hoursText(it.hours)}`}</Txt>
        </View>
        {!hideTime ? (
          <View style={styles.time}>
            <Txt v="heading" color={closed ? c.textSub : undefined} style={{ textAlign: 'right' }}>{t.main}</Txt>
            {dist ? <Txt tone="sub">{dist}</Txt> : null}
          </View>
        ) : null}
      </View>
      <View style={styles.rowBottom}>
        <Txt v="caption" tone="sub" numberOfLines={1} style={{ flex: 1 }}>{addr ?? '주소 준비 중'}</Txt>
        <Pressable accessibilityRole="button" accessibilityLabel={`${it.name}, 다른 지도 앱으로 길찾기`} onPress={more} style={styles.moreBtn}>
          <Icon name="Ellipsis" color={c.textSub} size={iconSize.md} />
        </Pressable>
        <Button small kind="primary" icon="Navigation" label="길찾기" a11yLabel={`${it.name} ${MODE_LABEL[mode]} 길찾기`} a11yHint="카카오맵으로 열어요. 길게 누르면 다른 지도 앱"
          onPress={() => openRoute(it, origin, mode)} onLongPress={more} />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  locRow: { flexDirection: 'row', alignItems: 'center', gap: space.xs, marginTop: -space.sm },
  refresh: { flexDirection: 'row', alignItems: 'center', gap: space.xs, minHeight: 36, paddingHorizontal: space.md, borderRadius: radii.pill, borderWidth: 1 },
  chipScroll: { flexGrow: 0, marginHorizontal: -screenPad },
  toggles: { flexDirection: 'row', gap: space.sm, paddingHorizontal: screenPad },
  guRow: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  note: { marginBottom: space.sm },
  row: { gap: space.sm, paddingHorizontal: cardPad, paddingTop: space.lg, paddingBottom: space.sm },
  rowTop: { flexDirection: 'row', gap: space.md },
  badges: { flexDirection: 'row', gap: space.xs },
  time: { alignItems: 'flex-end', minWidth: 72 },
  rowBottom: { flexDirection: 'row', alignItems: 'center', gap: space.xs, minHeight: touch },
  moreBtn: { width: touch, height: touch, alignItems: 'center', justifyContent: 'center' },
});
