/**
 * 홈 '가까운 쉼터' 지도 카드: 내 위치 점 + 주변 쉼터 핀, 가장 가까운 1~3곳은 '도보 N분' 표시. 카드를 누르면 지도 탭.
 * 지도를 못 쓰면(키 없음·불러오기 실패) 가까운 3곳 목록으로 대신한다.
 */
import { router } from 'expo-router';
import { useMemo, useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';
import type { Shelter } from '../api/types';
import type { LatLon, MapData } from '../logic/mapHtml';
import { distanceText } from '../logic/travel';
import { radii, space, useTheme } from '../theme';
import { Card } from './Card';
import { Icon } from './Icon';
import { KakaoMap } from './KakaoMap';
import { Txt } from './Txt';

const SPAN = 0.0045;   // 내 위치 반경 약 500m(위도 0.0045° ≈ 500m)가 늘 보이게. 이름표는 가까운 3곳만(결정대기 31 확정)

export function NearbyMap({ pos, items, onAsk, status }: {
  pos: { lat: number; lon: number } | null;
  items: Shelter[];
  status: 'none' | 'loading' | 'ready' | 'error';
  onAsk?: () => void;
}) {
  const { c } = useTheme();
  const [failed, setFailed] = useState(false);
  const top = items.slice(0, 3);
  const data = useMemo<MapData | null>(() => {
    if (!pos) return null;
    const me: LatLon = [pos.lat, pos.lon];
    const fit: LatLon[] = [[pos.lat - SPAN, pos.lon - SPAN * 1.25], [pos.lat + SPAN, pos.lon + SPAN * 1.25], ...top.map((s) => [s.lat, s.lon] as LatLon)];
    return {
      viewKey: `${pos.lat.toFixed(4)},${pos.lon.toFixed(4)}:${top.map((s) => s.id).join(',')}`,
      fit, me, interactive: false, accent: c.accent, polyOpacity: 0,
      pins: items.map((s, i) => ({ id: s.id, z: 20 - i, lat: s.lat, lon: s.lon, hi: i < 3, label: s.minutes != null ? `도보 ${s.minutes}분` : distanceText(s.distance_m), closed: s.open_now === false })),
    };
  }, [pos?.lat, pos?.lon, items, c.accent]); // eslint-disable-line react-hooks/exhaustive-deps

  const goMap = () => router.push('/map');
  const first = top[0];
  return (
    <Card pad={0} style={{ overflow: 'hidden' }}>
      <View style={styles.head}>
        <Txt v="heading" accessibilityRole="header" style={{ flex: 1 }}>가까운 쉼터</Txt>
        <Pressable accessibilityRole="button" accessibilityLabel="지도에서 보기" onPress={goMap} style={styles.more}>
          <Txt v="label" color={c.accent}>지도</Txt>
          <Icon name="ChevronRight" color={c.accent} size={18} />
        </Pressable>
      </View>

      {!pos ? (
        <Pressable accessibilityRole="button" onPress={onAsk} style={[styles.empty, { backgroundColor: c.surface }]}>
          <Icon name="LocateFixed" color={c.accent} />
          <Txt tone="sub" style={{ flex: 1 }}>{status === 'loading' ? '위치 찾는 중…' : '위치를 켜면 가까운 쉼터가 지도에 보여요'}</Txt>
          {status !== 'loading' ? <Txt v="label" color={c.accent}>위치 켜기</Txt> : null}
        </Pressable>
      ) : data && !failed ? (
        <View style={styles.mapBox}>
          <KakaoMap data={data} style={StyleSheet.absoluteFill} onFail={() => setFailed(true)} />
          {/* 작은 지도는 움직이지 않고, 누르면 지도 탭으로 */}
          <Pressable accessibilityRole="button" accessibilityLabel={`주변 쉼터 지도${first ? `, 가장 가까운 곳 ${first.name} 도보 ${first.minutes}분` : ''}. 누르면 지도 탭`}
            onPress={goMap} style={StyleSheet.absoluteFill} />
        </View>
      ) : null}

      {pos && (failed || !data) ? <View style={{ height: space.xs }} /> : null}
      {pos && top.length ? (
        <View style={styles.list}>
          {(failed ? top : top.slice(0, 1)).map((s, i) => (
            <Pressable key={s.id} accessibilityRole="button" onPress={goMap} style={styles.row}>
              <View style={[styles.num, { backgroundColor: i === 0 ? c.accent : c.accentSoft }]}>
                <Txt v="caption" color={i === 0 ? c.onAccent : c.accent} style={{ fontWeight: '700' }}>{i + 1}</Txt>
              </View>
              <Txt v="bodyStrong" numberOfLines={1} style={{ flex: 1 }}>{s.name}</Txt>
              <Txt v="label">{s.minutes != null ? `도보 ${s.minutes}분` : distanceText(s.distance_m)}</Txt>
            </Pressable>
          ))}
        </View>
      ) : pos && status === 'ready' ? (
        <Txt tone="sub" style={styles.pad}>주변에 쉼터 자료가 없어요</Txt>
      ) : pos && status === 'error' ? (
        <Txt tone="sub" style={styles.pad}>쉼터를 불러오지 못했어요</Txt>
      ) : null}
    </Card>
  );
}

const styles = StyleSheet.create({
  head: { flexDirection: 'row', alignItems: 'center', paddingLeft: space.lg + 4, paddingRight: space.sm, paddingTop: space.sm, minHeight: 52 },
  more: { flexDirection: 'row', alignItems: 'center', gap: 2, minHeight: 44, paddingHorizontal: space.sm },
  mapBox: { height: 200, marginHorizontal: space.md, borderRadius: radii.control, overflow: 'hidden' },
  empty: { flexDirection: 'row', alignItems: 'center', gap: space.sm, marginHorizontal: space.md, marginBottom: space.md, padding: space.md, borderRadius: radii.control, minHeight: 64 },
  list: { paddingHorizontal: space.lg + 4, paddingVertical: space.xs },
  row: { flexDirection: 'row', alignItems: 'center', gap: space.sm, minHeight: 48 },
  num: { width: 22, height: 22, borderRadius: 11, alignItems: 'center', justifyContent: 'center' },
  pad: { paddingHorizontal: space.lg + 4, paddingVertical: space.md },
});
