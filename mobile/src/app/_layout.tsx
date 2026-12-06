import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { LiveProvider } from '../state/live';
import { SettingsProvider } from '../state/settings';
import { ThemeScope } from '../theme';

export default function Root() {
  return (
    <SafeAreaProvider>
      <ThemeScope>
        <SettingsProvider>
          <LiveProvider>
            <StatusBar style="auto" />
            <Stack screenOptions={{ headerShown: false }}>
              <Stack.Screen name="(tabs)" />
              <Stack.Screen name="onboarding" options={{ presentation: 'fullScreenModal', gestureEnabled: false }} />
            </Stack>
          </LiveProvider>
        </SettingsProvider>
      </ThemeScope>
    </SafeAreaProvider>
  );
}
