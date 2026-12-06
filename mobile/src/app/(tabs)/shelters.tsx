/**
 * 쉼터: 화면을 열 때 위치 1회 조회 → 가까운 5곳. 이동 수단·실내·종류 토글. 경로 버튼(알림 → 목록 → 경로 = 2탭).
 * 위치를 거부하면 구를 골라 그 구 쉼터 목록.
 */
import { useFocusEffect, useLocalSearchParams } from 'expo-router';
import React, { useCallback, useState } from 'react';
import { ActionSheetIOS, Alert, Linking, Platform, Pressable, StyleSheet, View } from 'react-native';
import { api } from '../../api/endpoints';
import type { NearestResponse, Shelter, TravelMode } from '../../api/types';
import { Button } from '../../components/Button';
import { GuGrid } from '../../components/GuPicker';
import { Icon } from '../../components/Icon';
import { ErrorBox } from '../../components/Notice';
import { Screen } from '../../components/Screen';
import { Segmented } from '../../components/Segmented';
import { Toggle } from '../../components/Toggle';
import { Txt } from '../../components/Txt';
import { routeLinks } from '../../logic/deeplink';
import { distanceText, hoursText, indoorText, travelMain, travelNote } from '../../logic/travel';
import { useLive } from '../../state/live';
import { lastPosition, locateOnce } from '../../state/location';
import { useSettings } from '../../state/settings';
import { radius, space, touch, useTheme } from '../../theme';

type Phase = 'locating' | 'loading' | 'ready' | 'denied' | 'error';

export default function Shelters() {
  const { from } = useLocalSearchParams<{ from?: string }>();
  const { s, update } = useSettings();
  const { meta, reRegister } = useLive();
  const { c } = useTheme();
  const [mode, setMode] = useState<TravelMode>('walk');
  const [indoorOnly, setIndoorOnly] = useState(from === 'alert');
  const [workerOnly, setWorkerOnly] = useState(false);
  const [phase, setPhase] = useState<Phase>('locating');
  const [res, setRes] = useState<NearestResponse | null>(null);
  const [guList, setGuList] = useState<Shelter[] | null>(null);
  const [pos, setPos] = useState<{ lat: number; lon: number } | null>(null);

  const load = useCallback(
    async (opts?: { relocate?: boolean; m?: TravelMode; indoor?: boolean; worker?: boolean }) => {
      const m = opts?.m ?? mode;
      const indoor = opts?.indoor ?? indoorOnly;
      const worker = opts?.worker ?? workerOnly;
      let p = opts?.relocate ? null : pos ?? lastPosition();
      if (!p) {
        setPhase('locating');
        const r = await locateOnce(true);
        if (!r.ok) {
          setPhase(r.reason === 'denied' ? 'denied' : 'error');
          if (s.gu) api.byGu(s.gu).then((x) => setGuList(x.items)).catch(() => setGuList(null));
          return;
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
        setPhase('error');
      }
    },
    [mode, indoorOnly, workerOnly, pos, s.gu, s.shareLocation, reRegister],
  );

  // 화면에 들어올 때마다 1회(백그라운드 위치 추적 없음)
  useFocusEffect(
    useCallback(() => {
      if (from === 'alert') setIndoorOnly(true);
      load({ indoor: from === 'alert' ? true : undefined });
      // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [from]),
  );

  const change = (o: { m?: TravelMode; indoor?: boolean; worker?: boolean }) => {
    if (o.m) setMode(o.m);
    if (o.indoor !== undefined) setIndoorOnly(o.indoor);
    if (o.worker !== undefined) setWorkerOnly(o.worker);
    load(o);
  };

  const travelCfg = meta?.travel?.[mode] ?? res?.travel;
  const note = travelNote(mode, travelCfg);

  return (
    <Screen>
      <View style={styles.head}>
        <Txt v="title" accessibilityRole="header">가까운 쉼터</Txt>
        <Pressable accessibilityRole="button" accessibilityLabel="내 위치 다시 찾기" onPress={() => load({ relocate: true })} style={styles.iconBtn}>
          <Icon name="LocateFixed" color={c.text} />
        </Pressable>
      </View>

      <Segmented
        label="이동 수단"
        value={mode}
        onChange={(m) => change({ m })}
        items={[{ key: 'walk', label: '도보', icon: 'Footprints' }, { key: 'moto', label: '오토바이', icon: 'Motorbike' }, { key: 'car', label: '자동차', icon: 'Car' }]}
      />
      <View style={styles.toggles}>
        <Toggle label="실내만" on={indoorOnly} onPress={() => change({ indoor: !indoorOnly })} />
        <Toggle label="이동노동자 쉼터" on={workerOnly} onPress={() => change({ worker: !workerOnly })} />
        <Toggle label="편의점 동행쉼터" on={false} pending onPress={() => {}} />
        <Toggle label="이륜차 정비센터" on={false} pending onPress={() => {}} />
      </View>

      {phase === 'locating' || phase === 'loading' ? <Txt v="bodyLg" tone="sub">{phase === 'locating' ? '내 위치를 찾는 중…' : '가까운 쉼터를 찾는 중…'}</Txt> : null}

      {phase === 'error' ? (
        <ErrorBox title="쉼터를 불러오지 못했어요" body="위치나 인터넷 연결을 확인한 뒤 다시 시도해 주세요. 아래에서 구를 골라 볼 수도 있어요." onRetry={() => load({ relocate: true })} />
      ) : null}

      {phase === 'denied' || (phase === 'error' && guList) ? (
        <View style={{ gap: space.md }}>
          {phase === 'denied' ? (
            <>
              <Txt v="heading">위치 없이 구에서 찾기</Txt>
              <Txt tone="sub">위치를 허용하지 않아도 쓸 수 있어요. 허용하면 가까운 순으로 보여 드려요(설정 앱에서 바꿀 수 있어요).</Txt>
            </>
          ) : null}
          <GuGrid value={s.gu} onPick={(g) => { update({ gu: g }); api.byGu(g).then((x) => setGuList(x.items)).catch(() => setGuList([])); }} />
          {guList ? (
            <View>
              <Txt v="label" tone="sub">{`${s.gu} 쉼터 ${guList.length}곳 · 이동노동자 쉼터 먼저`}</Txt>
              {guList.slice(0, 30).map((it, i) => (
                <Row key={it.id} rank={i + 1} it={it} mode="walk" origin={null} straight hideTime />
              ))}
            </View>
          ) : null}
        </View>
      ) : null}

      {phase === 'ready' && res ? (
        <View>
          {res.approximate_cell ? <Txt tone="sub">지금 위치 바로 옆에 길 정보가 없어 가까운 길 기준으로 계산했어요.</Txt> : null}
          {res.fallback_straight ? <Txt tone="sub">조건에 맞는 쉼터가 경로 거리 안에 없어 직선거리로 가까운 곳을 보여 드려요.</Txt> : null}
          {res.items.length === 0 ? <Txt v="bodyLg">조건에 맞는 쉼터가 없어요. 위 선택을 줄여 보세요.</Txt> : null}
          {res.items.map((it, i) => (
            <Row key={it.id} rank={i + 1} it={it} mode={mode} origin={pos} straight={res.fallback_straight} />
          ))}
          {note ? <Txt tone="sub" style={{ marginTop: space.md }}>{note}</Txt> : null}
          <Txt tone="sub">위치는 이 계산에만 쓰고 저장하지 않아요.</Txt>
        </View>
      ) : null}
    </Screen>
  );
}

function Row({ rank, it, mode, origin, straight, hideTime }: { rank: number; it: Shelter; mode: TravelMode; origin: { lat: number; lon: number } | null; straight?: boolean; hideTime?: boolean }) {
  const { c } = useTheme();
  const t = travelMain(it, mode, straight);
  const open = async (which: 'kakao' | 'naver') => {
    const l = routeLinks({ lat: it.lat, lon: it.lon, name: it.name }, origin, mode);
    const [app, web] = which === 'kakao' ? [l.kakaoApp, l.kakaoWeb] : [l.naverApp, l.naverWeb];
    if (Platform.OS === 'web') return Linking.openURL(web);
    try {
      await Linking.openURL(app);
    } catch {
      Linking.openURL(web).catch(() => Alert.alert('길찾기를 열지 못했어요', it.address ?? it.name));
    }
  };
  const chooseApp = () => {
    if (Platform.OS === 'ios') {
      ActionSheetIOS.showActionSheetWithOptions({ options: ['카카오맵', '네이버 지도', '취소'], cancelButtonIndex: 2 }, (i) => {
        if (i === 0) open('kakao');
        if (i === 1) open('naver');
      });
    } else {
      Alert.alert('길찾기 앱 고르기', undefined, [{ text: '카카오맵', onPress: () => open('kakao') }, { text: '네이버 지도', onPress: () => open('naver') }, { text: '취소', style: 'cancel' }]);
    }
  };
  const meta = [indoorText(it.indoor), it.kind_label, hoursText(it.hours)].join(' · ');
  return (
    <View style={[styles.row, { borderBottomColor: c.line }]} accessible={false}>
      <View style={styles.rowTop}>
        <Txt v="heading" tone="sub" style={styles.rank}>{rank}</Txt>
        <View style={{ flex: 1, gap: 2 }}>
          <Txt v="heading" numberOfLines={2}>{it.name}</Txt>
          <Txt tone="sub">{meta}</Txt>
          {it.address ? <Txt tone="sub" numberOfLines={1}>{it.address.replace(/^서울특별시\s*/, '')}</Txt> : <Txt tone="sub">주소 준비 중</Txt>}
        </View>
        {!hideTime ? (
          <View style={styles.time}>
            <Txt v="heading">{t.main}</Txt>
            {t.provisional ? <Txt v="label" color={c.textSub}>임시값</Txt> : null}
            {!t.distanceOnly && it.distance_m != null ? <Txt tone="sub">{distanceText(it.distance_m)}</Txt> : null}
          </View>
        ) : null}
      </View>
      <View style={styles.rowBtns}>
        <View style={{ flex: 1 }}>
          <Button kind="secondary" icon="Navigation" label="경로 보기" a11yHint={`${it.name}까지 카카오맵 길찾기를 열어요`} onPress={() => open('kakao')} />
        </View>
        <Pressable accessibilityRole="button" accessibilityLabel="다른 지도 앱으로 길찾기" onPress={chooseApp} style={[styles.more, { borderColor: c.lineStrong }]}>
          <Txt v="label">다른 앱</Txt>
        </Pressable>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  head: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  iconBtn: { width: touch, height: touch, alignItems: 'center', justifyContent: 'center' },
  toggles: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
  row: { paddingVertical: space.lg, borderBottomWidth: 1, gap: space.md },
  rowTop: { flexDirection: 'row', gap: space.md },
  rank: { width: 24 },
  time: { alignItems: 'flex-end', maxWidth: 130 },
  rowBtns: { flexDirection: 'row', gap: space.sm, paddingLeft: 36 },
  more: { minHeight: touch, paddingHorizontal: space.lg, borderWidth: 1.5, borderRadius: radius, alignItems: 'center', justifyContent: 'center' },
});
