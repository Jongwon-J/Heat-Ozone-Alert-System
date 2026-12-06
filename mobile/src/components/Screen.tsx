import React from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { screenPad, space, useTheme } from '../theme';
import { DemoBanner } from './DemoBanner';
import { EventBanner } from './EventBanner';

/** 화면 틀: 상단 데모 띠(항상) + 앱 안 알림 배너 + 스크롤 본문 + 하단 고정 영역(엄지 닿는 곳). */
export function Screen({ children, footer, scroll = true }: { children: React.ReactNode; footer?: React.ReactNode; scroll?: boolean }) {
  const { c } = useTheme();
  return (
    <SafeAreaView edges={['top']} style={[styles.root, { backgroundColor: c.bg }]}>
      <DemoBanner />
      <EventBanner />
      {scroll ? (
        <ScrollView contentContainerStyle={styles.body} keyboardShouldPersistTaps="handled">{children}</ScrollView>
      ) : (
        <View style={[styles.body, { flex: 1 }]}>{children}</View>
      )}
      {footer ? <View style={[styles.footer, { borderTopColor: c.line, backgroundColor: c.bg }]}>{footer}</View> : null}
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  body: { paddingHorizontal: screenPad, paddingTop: space.lg, paddingBottom: space.xxl, gap: space.lg },
  footer: { paddingHorizontal: screenPad, paddingVertical: space.md, borderTopWidth: StyleSheet.hairlineWidth },
});
