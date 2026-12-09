/**
 * 홈 상태 카드 바로 아래 '지금 할 일' 버튼 한 개: 가장 가까운 쉼터(또는 알림 속 쉼터) · 도보 N분 [길찾기].
 * 경보 상태면 파란 채움(화면에서 가장 눈에 띄게), 안전이면 흰 바탕 보조 버튼으로 낮춘다.
 * 누르면 지도 탭에서 그 쉼터까지 도보 경로를 바로 그린다(showRoute).
 */
import { Pressable, StyleSheet, View } from 'react-native';
import { distanceText, shelterName } from '../logic/travel';
import { showRoute } from '../state/route';
import { cardPad, iconSize, radii, shadow, space, stroke, useTheme } from '../theme';
import { Icon } from './Icon';
import { Txt } from './Txt';

export type NearestTarget = { id: number; name: string; lat: number; lon: number; gu?: string | null; minutes?: number | null; distance_m?: number | null; open_now?: boolean | null };

export function NearestAction({ it, alert, fromAlert }: { it: NearestTarget; alert: boolean; fromAlert?: boolean }) {
  const { c } = useTheme();
  const fg = alert ? c.onAccent : c.text;
  const sub = alert ? c.onAccent : c.textSub;
  const act = alert ? c.onAccent : c.accent;
  const time = it.minutes != null ? `도보 ${it.minutes}분` : it.distance_m != null ? distanceText(it.distance_m) : null;
  const head = `${fromAlert ? '알림 속 쉼터' : '가장 가까운 쉼터'}${time ? ` · ${time}` : ''}`;
  return (
    <Pressable accessibilityRole="button" accessibilityLabel={`${head}, ${it.name}${it.open_now === false ? ', 지금 닫힘' : ''}. 길찾기`}
      accessibilityHint="지도에서 도보 경로를 보여 줘요" onPress={() => showRoute(it)}
      style={({ pressed }) => [styles.base, alert ? { backgroundColor: c.accent } : { backgroundColor: c.card, borderWidth: stroke.focus, borderColor: c.accent },
        { opacity: pressed ? 0.88 : 1 }]}>
      <View style={{ flex: 1, gap: space.xxs }}>
        <Txt v="callout" color={sub} numberOfLines={1}>{head}</Txt>
        <Txt v="bodyLg" color={fg} numberOfLines={1} style={{ fontWeight: '700' }}>{shelterName(it.name)}{it.open_now === false ? ' (지금 닫힘)' : ''}</Txt>
      </View>
      <View style={styles.go}>
        <Icon name="Navigation" color={act} size={iconSize.md} />
        <Txt v="label" color={act}>길찾기</Txt>
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  base: { flexDirection: 'row', alignItems: 'center', gap: space.md, minHeight: 72, paddingHorizontal: cardPad, paddingVertical: space.md, borderRadius: radii.card, ...shadow },
  go: { alignItems: 'center', gap: space.xxs },
});
