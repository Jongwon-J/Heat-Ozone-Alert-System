import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { LiveProvider, useColdStartNotification } from '../state/live';
import { SettingsProvider } from '../state/settings';
import { ThemeScope } from '../theme';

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
  return (
    <SafeAreaProvider>
      <ThemeScope>
        <SettingsProvider>
          <LiveProvider>
            <StatusBar style="auto" />
            <Nav />
          </LiveProvider>
        </SettingsProvider>
      </ThemeScope>
    </SafeAreaProvider>
  );
}
