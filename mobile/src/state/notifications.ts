/** 알림 권한·채널·토큰·로컬 알림. 웹에서는 알림 API가 없어 앱 안 배너로만 보여 준다. */
import Constants from 'expo-constants';
import * as Device from 'expo-device';
import * as Notifications from 'expo-notifications';
import { Platform } from 'react-native';

export const supported = Platform.OS !== 'web';

export function setupNotifications() {
  if (!supported) return;
  Notifications.setNotificationHandler({
    handleNotification: async () => ({ shouldShowBanner: true, shouldShowList: true, shouldPlaySound: true, shouldSetBadge: false }),
  });
  if (Platform.OS === 'android') {
    Notifications.setNotificationChannelAsync('alerts', {
      name: '오존·폭염 알림',
      importance: Notifications.AndroidImportance.HIGH,
    }).catch(() => {});
  }
}

export async function notificationPermission(): Promise<'granted' | 'denied' | 'undetermined'> {
  if (!supported) return 'denied';
  const p = await Notifications.getPermissionsAsync();
  return p.granted ? 'granted' : p.canAskAgain ? 'undetermined' : 'denied';
}

export async function askNotification(): Promise<boolean> {
  if (!supported) return false;
  try {
    const p = await Notifications.requestPermissionsAsync();
    return p.granted;
  } catch {
    return false;
  }
}

/** Expo 원격 푸시 토큰. Expo Go(Android)·EAS projectId 없음 등에서는 null(로컬 알림으로 대신). */
export async function pushToken(): Promise<string | null> {
  if (!supported || !Device.isDevice) return null;
  try {
    const projectId = (Constants.expoConfig?.extra as { eas?: { projectId?: string } } | undefined)?.eas?.projectId;
    if (!projectId) return null;
    const t = await Notifications.getExpoPushTokenAsync({ projectId });
    return t.data;
  } catch {
    return null;
  }
}

export async function showLocal(title: string, body: string, data: Record<string, unknown>) {
  if (!supported) return;
  try {
    await Notifications.scheduleNotificationAsync({ content: { title, body, data, sound: 'default' }, trigger: null });
  } catch {}
}
