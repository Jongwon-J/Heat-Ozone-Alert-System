/**
 * 쉼터: 화면을 열 때 위치 1회 조회 → 가까운 5곳(지금 연 곳 먼저). 이동 수단(기억)·실내·이동노동자 쉼터 토글. 경로 버튼.
 * 알림 → 쉼터 → 경로 = 2탭. 위치를 거부하면 위치를 다시 묻지 않고 구 목록(실내·종류 필터는 앱에서 적용).
 * 연결이 끊기면 저장해 둔 쉼터 목록을 직선거리로 정렬해 보여 준다.
 */
import { router, useFocusEffect, useLocalSearchParams } from 'expo-router';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';
import { api } from '../../api/endpoints';
import type { NearestResponse, Shelter, TravelMode } from '../../api/types';
import { Button } from '../../components/Button';
import { GuPicker } from '../../components/GuPicker';
import { Icon } from '../../components/Icon';
import { Screen } from '../../components/Screen';
import { Segmented } from '../../components/Segmented';
import { Toggle } from '../../components/Toggle';
import { Txt } from '../../components/Txt';
import { distanceText, hoursText, indoorText, MODE_LABEL, openText, travelMain, travelNote } from '../../logic/travel';
import { useLive } from '../../state/live';
import { lastPosition, locateOnce, requestPermission } from '../../state/location';
import { chooseRouteApp, openRoute } from '../../state/route';
import { useSettings } from '../../state/settings';
import { filterShelters, loadAllShelters, nearestOffline } from '../../state/shelterCache';
import { space, touch, useTheme } from '../../theme';

type Phase = 'locating' | 'loading' | 'ready' | 'denied' | 'offline' | 'error';
type Opts = { relocate?: boolean; m?: TravelMode; indoor?: boolean; worker?: boolean };

export default function Shelters() {
  const params = useLocalSearchParams<{ from?: string; gu?: string }>();
  const { s, update } = useSettings();
  const { meta, reRegister, dismissBanner, banner } = useLive();
  const { c } = useTheme();
  const mode = s.travelMode;
  const [indoorOnly, setIndoorOnly] = useState(params.from === 'alert');
  const [workerOnly, setWorkerOnly] = useState(false);
  const [phase, setPhase] = useState<Phase>('locating');
  const [res, setRes] = useState<NearestResponse | null>(null);
  const [list, setList] = useState<Shelter[]>([]);
  const [listGu, setListGu] = useState<string | null>(params.gu ?? s.gu);
  const [picker, setPicker] = useState(false);
  const [pos, setPos] = useState<{ lat: number; lon: number } | null>(null);

  // 최신 값으로 불러오기(화면 재진입 때 예전 조건을 쓰지 않게, 1차 리뷰 A7)
  const latest = useRef({ mode, indoorOnly, workerOnly, pos, listGu, phase });
  latest.current = { mode, indoorOnly, workerOnly, pos, listGu, phase };

  const loadGu = useCallback(async (gu: string | null, indoor: boolean, worker: boolean) => {
    if (!gu) return setList([]);
    try {
      const r = await api.byGu(gu);
      setList(filterShelters(r.items, indoor, worker));
    } catch {
      const all = (await loadAllShelters()) ?? [];
      setList(filterShelters(all.filter((x) => x.gu === gu), indoor, worker));
    }
  }, []);

  const load = useCallback(async (o: Opts = {}) => {
    const L = latest.current;
    const m = o.m ?? L.mode;
    const indoor = o.indoor ?? L.indoorOnly;
    const worker = o.worker ?? L.workerOnly;
    // 위치를 거부한 상태에서는 다시 묻지 않는다(토글은 구 목록에 바로 적용, 1차 리뷰 A8)
    if (L.phase === 'denied' && !o.relocate) return loadGu(L.listGu, indoor, worker);
    let p = o.relocate ? null : L.pos ?? lastPosition();
    if (!p) {
      setPhase('locating');
      const r = await locateOnce(!!o.relocate || L.phase !== 'denied');
      if (!r.ok) {
        setPhase(r.reason === 'denied' ? 'denied' : 'error');
        return loadGu(L.listGu, indoor, worker);
      }
      p = { lat: r.lat, lon: r.lon };
      setPos(p);
      if (s.shareLocation) reRegister();
    }
    setPhase('loading');
    try {
      setRes(await api.nearest(p.lat, p.lon, m, indoor, worker ? ['mobile_worker'] : []));
      setPhase('ready');
    } catch {
      const all = await loadAllShelters();
      if (all?.length) {
        setList(nearestOffline(filterShelters(all, indoor, worker), p));
        setPhase('offline');
      } else setPhase('error');
    }
  }, [loadGu, reRegister, s.shareLocation]);

  // 화면에 들어올 때마다 1회(백그라운드 위치 추적 없음). 알림으로 들어왔으면 '실내만'을 켜고 파라미터를 지운다.
  useFocusEffect(
    useCallback(() => {
      if (banner?.kind === 'issue') dismissBanner();
      if (params.from === 'alert') {
        setIndoorOnly(true);
        load({ indoor: true });
        router.setParams({ from: undefined });
      } else load();
      // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [params.from]),
  );

  // 지도에서 '이 구 쉼터 보기'로 들어온 경우
  useEffect(() => {
    if (params.gu) {
      setListGu(params.gu);
      setPhase('denied');
      loadGu(params.gu, latest.current.indoorOnly, latest.current.workerOnly);
      router.setParams({ gu: undefined });
    }
  }, [params.gu, loadGu]);

  const change = (o: { m?: TravelMode; indoor?: boolean; worker?: boolean }) => {
    if (o.m) update({ travelMode: o.m });
    if (o.indoor !== undefined) setIndoorOnly(o.indoor);
    if (o.worker !== undefined) setWorkerOnly(o.worker);
    load(o);
  };

  const travelCfg = meta?.travel?.[mode] ?? res?.travel;
  const note = travelNote(mode, travelCfg);
  const byGuMode = phase === 'denied' || phase === 'error';

  return (
    <Screen>
      <View style={styles.head}>
        <Txt v="title" accessibilityRole="header">가까운 쉼터</Txt>
        <Pressable accessibilityRole="button" accessibilityLabel="내 위치 다시 찾기" onPress={() => load({ relocate: true })} style={[styles.locBtn, { borderColor: c.lineStrong }]}>
          <Icon name="LocateFixed" color={c.text} size={20} />
          <Txt v="label">내 위치</Txt>
        </Pressable>
      </View>

      {!byGuMode ? (
        <Segmented label="이동 수단" value={mode} onChange={(m) => change({ m })}
          items={[{ key: 'walk', label: '도보', icon: 'Footprints' }, { key: 'moto', label: '오토바이', icon: 'Motorbike' }, { key: 'car', label: '자동차', icon: 'Car' }]} />
      ) : null}
      <View style={styles.toggles}>
        <Toggle label="실내만" on={indoorOnly} onPress={() => change({ indoor: !indoorOnly })} />
        <Toggle label="이동노동자 쉼터" on={workerOnly} onPress={() => change({ worker: !workerOnly })} />
      </View>

      {phase === 'locating' || phase === 'loading' ? <Txt v="bodyLg" tone="sub">{phase === 'locating' ? '내 위치를 찾는 중…' : '가까운 쉼터를 찾는 중…'}</Txt> : null}

      {byGuMode ? (
        <View style={{ gap: space.md }}>
          <Txt tone="sub">
            {phase === 'denied' && !params.gu ? '위치 없이 구 목록으로 보여 드려요. 위치를 허용하면 가까운 순으로 바뀌어요.' : '가까운 순으로 찾지 못해 구 목록으로 보여 드려요.'}
          </Txt>
          <View style={styles.guRow}>
            <Txt v="heading" style={{ flex: 1 }}>{`${listGu ?? '구 미선택'} 쉼터 ${list.length}곳`}</Txt>
            <Button kind="secondary" label="다른 구" onPress={() => setPicker(true)} />
          </View>
          {phase === 'denied' ? <Button kind="secondary" icon="LocateFixed" label="위치 허용하기" onPress={async () => { await requestPermission(); load({ relocate: true }); }} /> : null}
          <View>
            {list.slice(0, 30).map((it, i) => <Row key={it.id} rank={i + 1} it={it} mode="walk" origin={null} hideTime />)}
          </View>
        </View>
      ) : null}

      {phase === 'offline' ? (
        <View>
          <Txt tone="sub">인터넷이 연결되지 않아 저장해 둔 목록을 직선거리로 보여 드려요.</Txt>
          {list.map((it, i) => <Row key={it.id} rank={i + 1} it={it} mode={mode} origin={pos} straight primary={i === 0} />)}
        </View>
      ) : null}

      {phase === 'ready' && res ? (
        <View>
          {res.approximate_cell ? <Txt tone="sub">지금 위치 바로 옆에 길 정보가 없어 가까운 길 기준으로 계산했어요.</Txt> : null}
          {res.fallback_straight ? <Txt tone="sub">조건에 맞는 쉼터가 가까이에 없어 직선거리로 보여 드려요.</Txt> : null}
          {res.items.length === 0 ? <Txt v="bodyLg">조건에 맞는 쉼터가 없어요. 위 선택을 줄여 보세요.</Txt> : null}
          {res.items.map((it, i) => <Row key={it.id} rank={i + 1} it={it} mode={mode} origin={pos} straight={res.fallback_straight} primary={i === 0} />)}
        </View>
      ) : null}

      <View style={{ gap: space.xs }}>
        {note && !byGuMode ? <Txt tone="sub">{note}</Txt> : null}
        <Txt tone="sub">편의점 동행쉼터·이륜차 정비센터는 자료를 준비 중이에요. 운영시간은 공휴일을 반영하지 못해요.</Txt>
        <Txt tone="sub">위치는 이 계산에만 쓰고 저장하지 않아요.</Txt>
      </View>

      <GuPicker visible={picker} value={listGu} onClose={() => setPicker(false)}
        onPick={(g) => { setListGu(g); loadGu(g, indoorOnly, workerOnly); }} />
    </Screen>
  );
}

function Row({ rank, it, mode, origin, straight, hideTime, primary }: { rank: number; it: Shelter; mode: TravelMode; origin: { lat: number; lon: number } | null; straight?: boolean; hideTime?: boolean; primary?: boolean }) {
  const { c } = useTheme();
  const t = travelMain(it, mode, straight);
  const closed = it.open_now === false;
  const meta = [openText(it.open_now), indoorText(it.indoor), it.kind_label].join(' · ');
  return (
    <View style={[styles.row, { borderBottomColor: c.line }]}>
      <View style={[styles.rowTop, closed && { opacity: 0.7 }]}>
        <Txt tone="sub" style={styles.rank}>{rank}</Txt>
        <View style={{ flex: 1, gap: 2 }}>
          <Txt v="bodyStrong" numberOfLines={2}>{it.name}</Txt>
          <Txt tone={closed ? 'sub' : 'text'}>{meta}</Txt>
          <Txt tone="sub">{hoursText(it.hours)}</Txt>
          {it.address ? <Txt tone="sub" numberOfLines={1}>{it.address.replace(/^서울특별시\s*/, '')}</Txt> : <Txt tone="sub">주소 준비 중</Txt>}
        </View>
        {!hideTime ? (
          <View style={styles.time}>
            <Txt v="heading">{t.main}</Txt>
            {t.provisional ? <Txt v="label" tone="sub">임시값</Txt> : null}
            {!t.distanceOnly && it.distance_m != null ? <Txt tone="sub">{distanceText(it.distance_m)}</Txt> : null}
          </View>
        ) : null}
      </View>
      <View style={styles.rowBtns}>
        <View style={{ flex: 1 }}>
          <Button kind={primary ? 'primary' : 'secondary'} icon="Navigation" label="경로 보기"
            a11yHint={`${it.name}까지 ${mode === 'walk' ? '도보' : '자동차'} 길찾기를 카카오맵으로 열어요`} onPress={() => openRoute(it, origin, mode)} />
        </View>
        <Button kind="secondary" label="다른 앱" onPress={() => chooseRouteApp(it, origin, mode)} />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  head: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  locBtn: { minHeight: touch, flexDirection: 'row', alignItems: 'center', gap: space.xs, paddingHorizontal: space.md, borderWidth: 1.5, borderRadius: 8 },
  toggles: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
  guRow: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  row: { paddingVertical: space.lg, borderBottomWidth: 1, gap: space.md },
  rowTop: { flexDirection: 'row', gap: space.md },
  rank: { width: space.xl },
  time: { alignItems: 'flex-end', maxWidth: 140 },
  rowBtns: { flexDirection: 'row', gap: space.sm, paddingLeft: space.xl + space.md },
});

export const _modeLabel = MODE_LABEL;
