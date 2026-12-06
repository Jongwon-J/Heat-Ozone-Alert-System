import { Redirect, Tabs } from 'expo-router';
import React from 'react';
import { Icon, IconName } from '../../components/Icon';
import { useSettings } from '../../state/settings';
import { useTheme } from '../../theme';

const TAB: { name: string; title: string; icon: IconName }[] = [
  { name: 'index', title: '홈', icon: 'House' },
  { name: 'shelters', title: '쉼터', icon: 'MapPin' },
  { name: 'map', title: '지도', icon: 'Map' },
  { name: 'settings', title: '설정', icon: 'Settings' },
];

/** 하단 탭 4개, 위치 고정. */
export default function TabsLayout() {
  const { ready, s } = useSettings();
  const { c } = useTheme();
  if (!ready) return null;
  if (!s.onboarded) return <Redirect href="/onboarding" />;
  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: c.text,
        tabBarInactiveTintColor: c.textSub,
        tabBarStyle: { backgroundColor: c.bg, borderTopColor: c.line, height: 72, paddingTop: 6, paddingBottom: 10 },
        tabBarLabelStyle: { fontSize: 16, fontWeight: '700' },
        tabBarItemStyle: { minHeight: 56 },
      }}
    >
      {TAB.map((t) => (
        <Tabs.Screen key={t.name} name={t.name} options={{ title: t.title, tabBarAccessibilityLabel: t.title, tabBarIcon: ({ color }) => <Icon name={t.icon} color={String(color)} /> }} />
      ))}
    </Tabs>
  );
}
