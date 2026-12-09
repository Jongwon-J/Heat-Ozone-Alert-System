import { usePathname } from 'expo-router';
import React, { useEffect } from 'react';
import { AccessibilityInfo, Pressable, StyleSheet, View } from 'react-native';
import { notifData, routeForNotification, useLive } from '../state/live';
import { iconSize, radii, screenPad, shadow, space, touch, useTheme } from '../theme';
import { Icon } from './Icon';
import { Badge } from './Section';
import { Txt } from './Txt';

/**
 * 앱 안 알림 배너(웹·앱이 열려 있을 때의 알림): 제목 + 본문 한 줄. 누르면 발령은 홈(그 쉼터가 강조된 지도 카드),
 * 예보는 홈 '내일', 해제는 홈(탭 1번). 쉼터 화면에서는 숨긴다. 실제 기록이 아닌 알림은 '예시' 배지.
 */
export function EventBanner() {
  const { banner, dismissBanner } = useLive();
  const path = usePathname();
  const { c, s } = useTheme();
  // 새 알림은 스크린리더가 바로 읽게
  useEffect(() => {
    if (banner) AccessibilityInfo.announceForAccessibility(`${banner.title}. ${banner.body}`);
  }, [banner?.id]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!banner) return null;
  if (path.startsWith('/shelters')) return null;
  const issueKey = banner.state === 'compound' || banner.state === 'heat' ? banner.state : 'blind';
  const tone = banner.kind === 'issue' ? s[issueKey] : banner.kind === 'release' ? s.safe : s.unknown;
  const icon = banner.kind === 'issue' ? (banner.state === 'heat' ? 'Thermometer' : banner.state === 'compound' ? 'OctagonAlert' : 'TriangleAlert') : banner.kind === 'release' ? 'CircleCheck' : 'Bell';
  const go = () => {
    dismissBanner();
    routeForNotification(banner.kind, notifData(banner));
  };
  return (
    <View accessibilityLiveRegion="assertive" style={[styles.wrap, { backgroundColor: c.card }]}>
      <Pressable accessibilityRole="button" accessibilityLabel={`${banner.title}. ${banner.body}`} onPress={go} style={styles.main}>
        <Icon name={icon} color={tone.fg} size={iconSize.md} />
        {/* 푸시 제목의 '[쉼표]'는 앱 안에서는 빼고 보여 준다 */}
        <View style={{ flex: 1, gap: space.xxs }}>
          <View style={styles.titleRow}>
            <Txt v="label" numberOfLines={1} style={{ flexShrink: 1 }}>{banner.title.replace(/^\[쉼표\]\s*/, '')}</Txt>
            {banner.example ? <Badge label="예시" color={c.textSub} bg={c.surface} /> : null}
          </View>
          <Txt v="caption" tone="sub" numberOfLines={3}>{banner.body.replace(/\s*\(예시 알림\)$/, '')}</Txt>
        </View>
        <Icon name="ChevronRight" color={c.textSub} size={iconSize.md} />
      </Pressable>
      <Pressable accessibilityRole="button" accessibilityLabel="알림 닫기" onPress={dismissBanner} style={styles.close}>
        <Icon name="X" color={c.textSub} size={iconSize.md} />
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { flexDirection: 'row', alignItems: 'center', marginHorizontal: screenPad, marginTop: space.sm, borderRadius: radii.control, ...shadow },
  main: { flex: 1, flexDirection: 'row', alignItems: 'center', gap: space.sm, paddingLeft: space.lg, paddingVertical: space.sm, minHeight: touch },
  titleRow: { flexDirection: 'row', alignItems: 'center', gap: space.xs },
  close: { width: touch, height: touch, alignItems: 'center', justifyContent: 'center' },
});
