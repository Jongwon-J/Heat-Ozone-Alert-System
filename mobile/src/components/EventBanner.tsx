import { router } from 'expo-router';
import React from 'react';
import { Pressable, StyleSheet, View } from 'react-native';
import { useLive } from '../state/live';
import { radius, space, touch, useTheme } from '../theme';
import { Icon } from './Icon';
import { Txt } from './Txt';

/** 앱 안 알림 배너. 누르면 발령은 쉼터, 예보·해제는 홈으로(탭 1번). */
export function EventBanner() {
  const { banner, dismissBanner } = useLive();
  const { c, s } = useTheme();
  if (!banner) return null;
  const tone = banner.kind === 'issue' ? s[banner.state === 'compound' ? 'compound' : 'blind'] : banner.kind === 'release' ? s.safe : s.unknown;
  const go = () => {
    dismissBanner();
    if (banner.kind === 'issue') router.push({ pathname: '/shelters', params: { from: 'alert' } });
    else router.push('/');
  };
  return (
    <View style={[styles.wrap, { borderColor: tone.solid, backgroundColor: c.surface }]}>
      <Pressable accessibilityRole="button" accessibilityLabel={`${banner.title}. ${banner.body}`} onPress={go} style={styles.main}>
        <Icon name={banner.kind === 'issue' ? 'TriangleAlert' : banner.kind === 'release' ? 'CircleCheck' : 'Bell'} color={tone.fg} />
        <View style={{ flex: 1 }}>
          <Txt v="label">{banner.title}</Txt>
          <Txt v="body" tone="sub">{banner.body}</Txt>
        </View>
      </Pressable>
      <Pressable accessibilityRole="button" accessibilityLabel="알림 닫기" onPress={dismissBanner} style={styles.close}>
        <Icon name="X" color={c.textSub} />
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { flexDirection: 'row', alignItems: 'center', marginHorizontal: 20, marginTop: space.sm, borderWidth: 2, borderRadius: radius },
  main: { flex: 1, flexDirection: 'row', alignItems: 'center', gap: space.md, padding: space.md, minHeight: touch },
  close: { width: touch, height: touch, alignItems: 'center', justifyContent: 'center' },
});
