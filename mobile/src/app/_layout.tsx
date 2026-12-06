import { useFonts } from 'expo-font';
import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import React, { useEffect, useState } from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { LiveProvider, useColdStartNotification } from '../state/live';
import { PlaceProvider } from '../state/place';
import { SettingsProvider } from '../state/settings';
import { FONT_FILES, ThemeScope } from '../theme';

function Nav() {
  useColdStartNotification();
  return (
    <Stack screenOptions={{ headerShown: false }}>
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
    <SafeAreaProvider>
      <ThemeScope fonts={loaded && !error}>
        <SettingsProvider>
          <PlaceProvider>
            <LiveProvider>
              <StatusBar style="dark" />
              <Nav />
            </LiveProvider>
          </PlaceProvider>
        </SettingsProvider>
      </ThemeScope>
    </SafeAreaProvider>
  );
}
