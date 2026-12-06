import { Redirect, Tabs, usePathname } from 'expo-router';
import React from 'react';
import { Text, View } from 'react-native';
import { Icon, IconName } from '../../components/Icon';
import { useLive } from '../../state/live';
import { useSettings } from '../../state/settings';
import { iconSize, neutral, space, type as T, useTheme } from '../../theme';

const TAB: { name: string; title: string; icon: IconName }[] = [
  { name: 'index', title: '홈', icon: 'House' },
  { name: 'shelters', title: '쉼터', icon: 'Building2' },
  { name: 'map', title: '지도', icon: 'Map' },
  { name: 'settings', title: '설정', icon: 'Settings' },
];

/** 하단 탭 4개, 위치 고정. 홈이 경보 화면이면 탭바도 같은 어두운 팔레트. */
export default function TabsLayout() {
  const { ready, s } = useSettings();
  const { homeAlert } = useLive();
  const path = usePathname();
  const theme = useTheme();
  const c = homeAlert && path === '/' ? neutral.alert : theme.c;
  if (!ready) return null;
  if (!s.onboarded) return <Redirect href="/onboarding" />;
  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: c.text,
        tabBarInactiveTintColor: c.textSub,
        tabBarStyle: { backgroundColor: c.bg, borderTopColor: c.line, minHeight: 72, height: undefined, paddingTop: 0, paddingBottom: space.sm },
        tabBarItemStyle: { minHeight: 64, paddingTop: space.sm },
        tabBarIconStyle: { height: iconSize.md },
      }}
    >
      {TAB.map((t) => (
        <Tabs.Screen
          key={t.name}
          name={t.name}
          options={{
            title: t.title,
            tabBarAccessibilityLabel: t.title,
            // 선택한 탭은 색 말고도 위쪽 막대 + 굵은 글자로 구분. 막대는 절대 위치라 아이콘·글자 자리를 밀지 않는다.
            tabBarIcon: ({ color, focused }) => (
              <View style={{ alignItems: 'center' }}>
                <View style={{ position: 'absolute', top: -space.sm, width: 32, height: 3, borderRadius: 2, backgroundColor: focused ? c.text : 'transparent' }} />
                <Icon name={t.icon} color={String(color)} />
              </View>
            ),
            tabBarLabel: ({ color, focused }) => (
              <Text maxFontSizeMultiplier={1.3} style={{ color: String(color), fontSize: T.label.fontSize, lineHeight: T.label.lineHeight, marginTop: space.xs, fontWeight: focused ? T.label.fontWeight : '500' }}>{t.title}</Text>
            ),
          }}
        />
      ))}
    </Tabs>
  );
}
