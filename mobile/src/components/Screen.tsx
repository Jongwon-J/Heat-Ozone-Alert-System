import React from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { OFFLINE_TEXT, SERVER_TEXT } from '../api/client';
import { useLive } from '../state/live';
import { iconSize, screenPad, space, useTheme } from '../theme';
import { DemoBanner } from './DemoBanner';
import { EventBanner } from './EventBanner';
import { Icon } from './Icon';
import { Txt } from './Txt';

/** 연결이 안 되면 모든 화면 위에 한 줄. 폰 인터넷이 끊겼을 때만 '인터넷 연결 없음', 서버만 안 될 때는 '서버에 연결할 수 없어요' */
function OfflineBand() {
  const { conn } = useLive();
  const { c } = useTheme();
  if (conn === 'ok') return null;
  return (
    <View accessibilityLiveRegion="polite" style={[styles.offline, { backgroundColor: c.surface }]}>
      <Icon name={conn === 'offline' ? 'WifiOff' : 'ServerOff'} color={c.textSub} size={iconSize.sm} />
      <Txt v="caption" tone="sub">{conn === 'offline' ? OFFLINE_TEXT : SERVER_TEXT}</Txt>
    </View>
  );
}

/** 화면 틀: 연한 바탕 + 상단 데모 띠·알림 배너 + 스크롤 본문(카드들) + 하단 고정 영역. */
export function Screen({ children, footer, scroll = true }: { children: React.ReactNode; footer?: React.ReactNode; scroll?: boolean }) {
  const { c } = useTheme();
  return (
    <SafeAreaView edges={['top']} style={[styles.root, { backgroundColor: c.bg }]}>
      <DemoBanner />
      <OfflineBand />
      <EventBanner />
      {scroll ? (
        <ScrollView contentContainerStyle={styles.body} keyboardShouldPersistTaps="handled">{children}</ScrollView>
      ) : (
        <View style={[styles.body, { flex: 1 }]}>{children}</View>
      )}
      {footer ? <View style={[styles.footer, { backgroundColor: c.bg }]}>{footer}</View> : null}
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  body: { paddingHorizontal: screenPad, paddingTop: space.md, paddingBottom: space.xxl, gap: space.lg },
  offline: { flexDirection: 'row', alignItems: 'center', gap: space.sm, paddingHorizontal: screenPad, paddingVertical: space.sm },
  footer: { paddingHorizontal: screenPad, paddingVertical: space.md },
});
