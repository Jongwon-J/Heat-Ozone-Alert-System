/**
 * 홈 '가까운 쉼터' 지도 카드: 내 위치 점 + 주변 쉼터 핀, 가장 가까운 1~3곳은 '도보 N분' 표시. 지도를 누르면 지도 탭.
 * 아래 행은 위 '길찾기' 버튼(skip)에 없는 다음 쉼터들이고, 행을 누르면 바로 지도에서 도보 경로(showRoute).
 * 지도를 못 쓰면(키 없음·불러오기 실패) 목록만 보인다.
 */
import { router } from 'expo-router';
import { useMemo, useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';
import type { Shelter } from '../api/types';
import type { LatLon, MapData } from '../logic/mapHtml';
import { distanceText } from '../logic/travel';
import { showRoute } from '../state/route';
import { cardPad, iconSize, radii, space, stroke, touch, useTheme } from '../theme';
import { Card } from './Card';
import { Icon } from './Icon';
import { KakaoMap } from './KakaoMap';
import { Txt } from './Txt';

/** 이름표용 짧은 이름: 괄호 속 상세(층·호실)를 뺀다 */
const shortName = (n: string) => n.replace(/\s*\(.*?\)\s*/g, '').slice(0, 14);

const SPAN = 0.0045;   // 내 위치 반경 약 500m(위도 0.0045° ≈ 500m)가 늘 보이게. 이름표는 가까운 3곳만(결정대기 31 확정)

export type Highlight = { id: number; name: string; lat: number; lon: number } | null;

export function NearbyMap({ pos, items, onAsk, status, highlight, skip }: {
  pos: { lat: number; lon: number } | null;
  items: Shelter[];
  status: 'none' | 'loading' | 'ready' | 'error';
  onAsk?: () => void;
  highlight?: Highlight;      // 알림을 눌러 들어왔을 때: 알림 속 쉼터를 강조
  skip?: number;              // 홈 '길찾기' 버튼에 이미 나온 쉼터(목록에서 뺀다)
}) {
  // 내 위치에서 2km 넘게 떨어진 쉼터(다른 동네 예시 알림)는 강조하지 않는다: 지도가 서울 전체로 넓어지지 않게
  if (highlight && pos && Math.hypot((highlight.lat - pos.lat) * 111, (highlight.lon - pos.lon) * 88.4) > 2) highlight = null;
  const { c } = useTheme();
  const [failed, setFailed] = useState(false);
  const top = items.slice(0, 3);
  const data = useMemo<MapData | null>(() => {
    if (!pos) return null;
    const me: LatLon = [pos.lat, pos.lon];
    const fit: LatLon[] = [[pos.lat - SPAN, pos.lon - SPAN * 1.25], [pos.lat + SPAN, pos.lon + SPAN * 1.25], ...top.map((s) => [s.lat, s.lon] as LatLon)];
    if (highlight) fit.push([highlight.lat, highlight.lon]);
    const label = (s: Shelter) => (s.minutes != null ? `도보 ${s.minutes}분` : distanceText(s.distance_m));
    const pins: MapData['pins'] = items.map((s, i) => {
      const sel = highlight?.id === s.id;
      return { id: s.id, z: sel ? 40 : 20 - i, lat: s.lat, lon: s.lon, hi: sel || (!highlight && i < 3) || (!!highlight && i < 2),
        selected: sel, label: sel ? `${shortName(s.name)} · ${label(s)}` : label(s), closed: s.open_now === false };
    });
    if (highlight && !items.some((s) => s.id === highlight.id)) {
      pins.push({ id: highlight.id, z: 40, lat: highlight.lat, lon: highlight.lon, hi: true, selected: true, label: shortName(highlight.name) });
    }
    return {
      viewKey: `${pos.lat.toFixed(4)},${pos.lon.toFixed(4)}:${top.map((s) => s.id).join(',')}:${highlight?.id ?? ''}`,
      fit, me, interactive: false, accent: c.accent, polyOpacity: 0, pins,
    };
  }, [pos?.lat, pos?.lon, items, c.accent, highlight?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const goMap = () => router.push('/map');
  const rest = top.filter((s) => s.id !== skip).slice(0, 2);
  return (
    <Card pad={0} style={{ overflow: 'hidden' }}>
      <View style={styles.head}>
        <Txt v="heading" accessibilityRole="header" style={{ flex: 1 }}>가까운 쉼터</Txt>
        <Pressable accessibilityRole="button" accessibilityLabel="지도에서 보기" onPress={goMap} style={styles.more}>
          <Txt v="label" color={c.accent}>지도</Txt>
          <Icon name="ChevronRight" color={c.accent} size={iconSize.sm} />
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
          <Pressable accessibilityRole="button" accessibilityLabel={`주변 쉼터 지도${top[0] ? `, 가장 가까운 곳 ${top[0].name} 도보 ${top[0].minutes}분` : ''}. 누르면 지도 탭`}
            onPress={goMap} style={StyleSheet.absoluteFill} />
        </View>
      ) : null}

      {pos && (failed || !data) ? <View style={{ height: space.xs }} /> : null}
      {pos && rest.length ? (
        <View style={styles.list}>
          {rest.map((s) => (
            <Pressable key={s.id} accessibilityRole="button" accessibilityLabel={`${s.name}, ${s.minutes != null ? `도보 ${s.minutes}분` : distanceText(s.distance_m)}. 길찾기`}
              accessibilityHint="지도에서 도보 경로를 보여 줘요" onPress={() => showRoute(s)} style={[styles.row, { borderTopColor: c.line }]}>
              <Icon name="Building2" color={c.accent} size={iconSize.sm} />
              <Txt v="bodyStrong" numberOfLines={1} style={{ flex: 1 }}>{s.name}</Txt>
              <Txt v="label">{s.minutes != null ? `도보 ${s.minutes}분` : distanceText(s.distance_m)}</Txt>
              <Icon name="ChevronRight" color={c.textSub} size={iconSize.sm} />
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
  head: { flexDirection: 'row', alignItems: 'center', paddingLeft: cardPad, paddingRight: space.sm, paddingTop: space.sm, minHeight: 52 },
  more: { flexDirection: 'row', alignItems: 'center', gap: space.xxs, minHeight: touch, paddingHorizontal: space.sm },
  mapBox: { height: 200, marginHorizontal: space.md, borderRadius: radii.control, overflow: 'hidden' },
  empty: { flexDirection: 'row', alignItems: 'center', gap: space.sm, marginHorizontal: space.md, marginBottom: space.md, padding: space.md, borderRadius: radii.control, minHeight: 64 },
  list: { paddingHorizontal: cardPad, paddingVertical: space.xs },
  row: { flexDirection: 'row', alignItems: 'center', gap: space.sm, minHeight: touch, borderTopWidth: stroke.divider },
  pad: { paddingHorizontal: cardPad, paddingVertical: space.md },
});
