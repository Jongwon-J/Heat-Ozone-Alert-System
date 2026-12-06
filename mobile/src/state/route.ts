/** 길찾기 열기(카카오맵 앱 → 없으면 카카오맵 웹). 다른 앱 고르기(카카오/네이버). */
import { ActionSheetIOS, Alert, Linking, Platform } from 'react-native';
import type { Shelter, TravelMode } from '../api/types';
import { routeLinks } from '../logic/deeplink';

export async function openRoute(it: Pick<Shelter, 'lat' | 'lon' | 'name' | 'address'>, origin: { lat: number; lon: number } | null, mode: TravelMode, which: 'kakao' | 'naver' = 'kakao') {
  const l = routeLinks({ lat: it.lat, lon: it.lon, name: it.name }, origin, mode);
  const [app, web] = which === 'kakao' ? [l.kakaoApp, l.kakaoWeb] : [l.naverApp, l.naverWeb];
  if (Platform.OS === 'web') return Linking.openURL(web);
  try {
    await Linking.openURL(app);
  } catch {
    Linking.openURL(web).catch(() => Alert.alert('길찾기를 열지 못했어요', it.address ?? it.name));
  }
}

export function chooseRouteApp(it: Pick<Shelter, 'lat' | 'lon' | 'name' | 'address'>, origin: { lat: number; lon: number } | null, mode: TravelMode) {
  if (Platform.OS === 'ios') {
    ActionSheetIOS.showActionSheetWithOptions({ options: ['카카오맵', '네이버 지도', '취소'], cancelButtonIndex: 2 }, (i) => {
      if (i === 0) openRoute(it, origin, mode, 'kakao');
      if (i === 1) openRoute(it, origin, mode, 'naver');
    });
  } else if (Platform.OS === 'web') {
    openRoute(it, origin, mode, 'naver');
  } else {
    Alert.alert('길찾기 앱 고르기', undefined, [{ text: '카카오맵', onPress: () => openRoute(it, origin, mode, 'kakao') }, { text: '네이버 지도', onPress: () => openRoute(it, origin, mode, 'naver') }, { text: '취소', style: 'cancel' }]);
  }
}
