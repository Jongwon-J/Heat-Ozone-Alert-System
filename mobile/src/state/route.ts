/** 길찾기 열기(카카오맵 앱 → 없으면 카카오맵 웹). 다른 앱 고르기(카카오/네이버). */
import { router } from 'expo-router';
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

/**
 * 앱 안 길찾기: 지도 탭을 열고 그 쉼터까지 도보 경로를 바로 그린다(홈 쉼터 버튼·행, 알림 배너·알림 누르기).
 * 이렇게 들어온 경로 화면의 '<'와 뒤로 가기는 홈으로 간다(탭 backBehavior: firstRoute).
 * 구를 모르면 지도가 좌표로 구를 찾는다. 서버에는 지금처럼 내 칸 번호와 쉼터 번호만 간다.
 */
export function showRoute(it: { id: number; lat: number; lon: number; gu?: string | null }, from: 'home' | 'alert' = 'home') {
  router.navigate({ pathname: '/map', params: { sid: String(it.id), slat: String(it.lat), slon: String(it.lon), from, ...(it.gu ? { sgu: it.gu } : {}) } });
}
