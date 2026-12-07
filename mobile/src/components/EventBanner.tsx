import { router, usePathname } from 'expo-router';
import React, { useEffect } from 'react';
import { AccessibilityInfo, Pressable, StyleSheet, View } from 'react-native';
import { useLive } from '../state/live';
import { useSettings } from '../state/settings';
import { radii, screenPad, shadow, space, touch, useTheme } from '../theme';
import { Icon } from './Icon';
import { Txt } from './Txt';

/**
 * 앱 안 알림 배너: 한 줄(제목만, 높이 48). 누르면 발령은 쉼터, 예보는 홈 '내일', 해제는 홈(탭 1번).
 * 홈이 같은 구 경보를 이미 크게 보여 줄 때와 쉼터 화면에서는 숨긴다.
 */
export function EventBanner() {
  const { banner, dismissBanner } = useLive();
  const { s: st } = useSettings();
  const path = usePathname();
  const { c, s } = useTheme();
  // 새 알림은 스크린리더가 바로 읽게
  useEffect(() => {
    if (banner) AccessibilityInfo.announceForAccessibility(`${banner.title}. ${banner.body}`);
  }, [banner?.id]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!banner) return null;
  if (path.startsWith('/shelters')) return null;
  if (path === '/' && banner.kind === 'issue' && banner.gu === st.gu) return null;   // 홈 상태 카드가 이미 크게 보여 줌
  if (path === '/map' && banner.kind === 'issue' && banner.gu === st.gu) return null;   // 지도 위 내 구 카드와 중복
  const issueKey = banner.state === 'compound' || banner.state === 'heat' ? banner.state : 'blind';
  const tone = banner.kind === 'issue' ? s[issueKey] : banner.kind === 'release' ? s.safe : s.unknown;
  const icon = banner.kind === 'issue' ? (banner.state === 'heat' ? 'Thermometer' : 'TriangleAlert') : banner.kind === 'release' ? 'CircleCheck' : 'Bell';
  const go = () => {
    dismissBanner();
    if (banner.kind === 'issue') router.push({ pathname: '/shelters', params: { from: 'alert' } });
    else router.push({ pathname: '/', params: banner.kind === 'forecast' ? { focus: 'tomorrow' } : {} });
  };
  return (
    <View accessibilityLiveRegion="assertive" style={[styles.wrap, { backgroundColor: c.card }]}>
      <Pressable accessibilityRole="button" accessibilityLabel={`${banner.title}. ${banner.body}`} onPress={go} style={styles.main}>
        <Icon name={icon} color={tone.fg} size={20} />
        {/* 푸시 제목의 '[쉼표]'는 앱 안에서는 빼고 보여 준다 */}
        <Txt v="label" numberOfLines={1} style={{ flex: 1 }}>{banner.title.replace(/^\[쉼표\]\s*/, '')}</Txt>
        <Icon name="ChevronRight" color={c.textSub} size={20} />
      </Pressable>
      <Pressable accessibilityRole="button" accessibilityLabel="알림 닫기" onPress={dismissBanner} style={styles.close}>
        <Icon name="X" color={c.textSub} size={20} />
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { flexDirection: 'row', alignItems: 'center', marginHorizontal: screenPad, marginTop: space.sm, borderRadius: radii.control, ...shadow },
  main: { flex: 1, flexDirection: 'row', alignItems: 'center', gap: space.sm, paddingLeft: space.lg, minHeight: touch },
  close: { width: touch, height: touch, alignItems: 'center', justifyContent: 'center' },
});
