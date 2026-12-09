import type { TravelMode } from '../api/types';

export type Pos = { lat: number; lon: number };
export type Dest = Pos & { name: string };

/**
 * 길찾기 링크. 오토바이 경로는 지도 앱에 없어서 자동차 경로로 연다(README 한계에 명시).
 * 카카오맵: kakaomap://route?sp=위도,경도&ep=위도,경도&by=FOOT|CAR  (앱 없으면 웹 map.kakao.com/link/to)
 * 네이버맵: nmap://route/walk|car?slat&slng&dlat&dlng&dname&appname  (앱 없으면 웹 검색)
 */
export function routeLinks(dest: Dest, origin: Pos | null, mode: TravelMode) {
  const by = mode === 'walk' ? 'FOOT' : 'CAR';
  const sp = origin ? `sp=${origin.lat},${origin.lon}&` : '';
  const kakaoApp = `kakaomap://route?${sp}ep=${dest.lat},${dest.lon}&by=${by}`;
  const kakaoWeb = `https://map.kakao.com/link/to/${encodeURIComponent(dest.name)},${dest.lat},${dest.lon}`;
  const nType = mode === 'walk' ? 'walk' : 'car';
  const so = origin ? `slat=${origin.lat}&slng=${origin.lon}&` : '';
  const naverApp = `nmap://route/${nType}?${so}dlat=${dest.lat}&dlng=${dest.lon}&dname=${encodeURIComponent(dest.name)}&appname=kr.hufs.ssiat.ozoneheat`;
  const naverWeb = `https://map.naver.com/p/search/${encodeURIComponent(dest.name)}`;
  return { kakaoApp, kakaoWeb, naverApp, naverWeb };
}
