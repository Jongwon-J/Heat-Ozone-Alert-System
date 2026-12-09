import { useFonts } from 'expo-font';
import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import React, { useEffect, useState } from 'react';
import { GestureHandlerRootView } from 'react-native-gesture-handler';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { LiveProvider, useColdStartNotification } from '../state/live';
import { PlaceProvider } from '../state/place';
import { SettingsProvider } from '../state/settings';
import { FONT_FILES, neutral, ThemeScope } from '../theme';

function Nav({ fonts }: { fonts: boolean }) {
  useColdStartNotification();
  // 처리방침·라이선스·개발자 메뉴 머리글: 흰 바탕 + 본문과 같은 글꼴
  return (
    <Stack screenOptions={{ headerShown: false, headerShadowVisible: false, headerTintColor: neutral.text,
      headerStyle: { backgroundColor: neutral.card }, headerTitleStyle: fonts ? { fontFamily: 'Pretendard-SemiBold', fontSize: 17 } : { fontWeight: '600', fontSize: 17 } }}>
      <Stack.Screen name="(tabs)" />
      <Stack.Screen name="onboarding" options={{ presentation: 'fullScreenModal', gestureEnabled: false }} />
    </Stack>
  );
}

export default function Root() {
  // Pretendard: 불러오면 쓰고, 실패하거나 3초 안에 안 되면 시스템 글꼴로 먼저 그린다
  const [loaded, error] = useFonts(FONT_FILES);
  const [waited, setWaited] = useState(false);
  useEffect(() => {
    const t = setTimeout(() => setWaited(true), 3000);
    return () => clearTimeout(t);
  }, []);
  if (!loaded && !error && !waited) return null;
  return (
    // 알림 배너 위로 밀어 닫기(gesture-handler)가 동작하려면 앱 전체를 감싸야 한다
    <GestureHandlerRootView style={{ flex: 1 }}>
    <SafeAreaProvider>
      <ThemeScope fonts={loaded && !error}>
        <SettingsProvider>
          <PlaceProvider>
            <LiveProvider>
              <StatusBar style="dark" />
              <Nav fonts={!!loaded && !error} />
            </LiveProvider>
          </PlaceProvider>
        </SettingsProvider>
      </ThemeScope>
    </SafeAreaProvider>
    </GestureHandlerRootView>
  );
}
