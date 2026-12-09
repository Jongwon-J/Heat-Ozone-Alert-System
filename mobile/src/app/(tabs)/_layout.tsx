import { Redirect, Tabs } from 'expo-router';
import React from 'react';
import { Text } from 'react-native';
import { Icon, IconName } from '../../components/Icon';
import { useLive } from '../../state/live';
import { useSettings } from '../../state/settings';
import { familyFor, space, type as T, useTheme } from '../../theme';

const TAB: { name: string; title: string; icon: IconName }[] = [
  { name: 'index', title: '홈', icon: 'House' },
  { name: 'shelters', title: '쉼터', icon: 'Building2' },
  { name: 'map', title: '지도', icon: 'Map' },
  { name: 'settings', title: '설정', icon: 'Settings' },
];

/** 하단 탭 4개: 흰 바탕, 얇은 선 아이콘, 선택한 탭만 파랑(글자도 굵게). */
export default function TabsLayout() {
  const { ready, s } = useSettings();
  const { meta, metaChecked } = useLive();
  const { c, fonts } = useTheme();
  if (!ready) return null;
  // 발표 데모(서버가 데모 모드)면 첫 실행 안내 없이 바로 홈. 서버에 묻는 동안(첫 실행)은 잠깐 기다린다
  if (!s.onboarded && !metaChecked && !meta) return null;
  if (!s.onboarded && meta?.mode !== 'demo') return <Redirect href="/onboarding" />;
  return (
    <Tabs
      backBehavior="firstRoute"
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: c.accent,
        tabBarInactiveTintColor: c.textSub,
        tabBarStyle: { backgroundColor: c.card, borderTopColor: c.line, minHeight: 68, height: undefined, paddingTop: space.xs, paddingBottom: space.sm },
        tabBarItemStyle: { minHeight: 56, paddingTop: space.xs },
      }}
    >
      {TAB.map((t) => (
        <Tabs.Screen
          key={t.name}
          name={t.name}
          options={{
            title: t.title,
            tabBarAccessibilityLabel: t.title,
            tabBarIcon: ({ color, focused }) => <Icon name={t.icon} color={String(color)} strokeWidth={focused ? 2 : 1.6} />,
            tabBarLabel: ({ color, focused }) => {
              const w = focused ? '700' : '500';
              return (
                <Text maxFontSizeMultiplier={1.3} style={{ color: String(color), fontSize: T.caption.fontSize, lineHeight: T.caption.lineHeight, marginTop: space.xxs,
                  fontWeight: w, ...(fonts ? { fontFamily: familyFor(w) } : null) }}>{t.title}</Text>
              );
            },
          }}
        />
      ))}
    </Tabs>
  );
}
