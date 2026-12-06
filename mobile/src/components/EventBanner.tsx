import { router, usePathname } from 'expo-router';
import React, { useEffect } from 'react';
import { AccessibilityInfo, Pressable, StyleSheet, View } from 'react-native';
import { useLive } from '../state/live';
import { useSettings } from '../state/settings';
import { space, touch, useTheme } from '../theme';
import { Icon } from './Icon';
import { Txt } from './Txt';

/**
 * 앱 안 알림 배너: 한 줄(제목만, 높이 48). 누르면 발령은 쉼터, 예보는 홈 '내일', 해제는 홈(탭 1번).
 * 홈이 같은 구 경보를 이미 크게 보여 줄 때와 쉼터 화면에서는 숨긴다(같은 말 반복 금지, 1차 리뷰 C2·C8).
 */
export function EventBanner() {
  const { banner, dismissBanner, homeAlert } = useLive();
  const { s: st } = useSettings();
  const path = usePathname();
  const { c, s } = useTheme();
  // 새 알림은 스크린리더가 바로 읽게(2차 리뷰 A7)
  useEffect(() => {
    if (banner) AccessibilityInfo.announceForAccessibility(`${banner.title}. ${banner.body}`);
  }, [banner?.id]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!banner) return null;
  if (path.startsWith('/shelters')) return null;
  if (path === '/' && banner.kind === 'issue' && banner.gu === st.gu && homeAlert) return null;
  if (path === '/map' && banner.kind === 'issue' && banner.gu === st.gu) return null;   // 지도 위 내 구 카드와 중복(2차 리뷰 C14)
  const tone = banner.kind === 'issue' ? s[banner.state === 'compound' ? 'compound' : 'blind'] : banner.kind === 'release' ? s.safe : s.unknown;
  const go = () => {
    dismissBanner();
    if (banner.kind === 'issue') router.push({ pathname: '/shelters', params: { from: 'alert' } });
    else router.push({ pathname: '/', params: banner.kind === 'forecast' ? { focus: 'tomorrow' } : {} });
  };
  return (
    <View accessibilityLiveRegion="assertive" style={[styles.wrap, { borderBottomColor: c.line, backgroundColor: c.surface }]}>
      <Pressable accessibilityRole="button" accessibilityLabel={`${banner.title}. ${banner.body}`} onPress={go} style={styles.main}>
        <Icon name={banner.kind === 'issue' ? 'TriangleAlert' : banner.kind === 'release' ? 'CircleCheck' : 'Bell'} color={tone.fg} size={20} />
        <Txt v="label" numberOfLines={1} style={{ flex: 1 }}>{banner.title}</Txt>
        <Icon name="ChevronRight" color={c.textSub} size={20} />
      </Pressable>
      <Pressable accessibilityRole="button" accessibilityLabel="알림 닫기" onPress={dismissBanner} style={styles.close}>
        <Icon name="X" color={c.textSub} size={20} />
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { flexDirection: 'row', alignItems: 'center', borderBottomWidth: 1 },
  main: { flex: 1, flexDirection: 'row', alignItems: 'center', gap: space.sm, paddingLeft: 20, minHeight: touch },
  close: { width: touch, height: touch, alignItems: 'center', justifyContent: 'center' },
});
