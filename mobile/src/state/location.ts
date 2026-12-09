/**
 * 위치: 화면을 열 때 1회만 조회(백그라운드 추적 없음). 결과는 메모리에만 두고 저장하지 않는다.
 */
import * as Location from 'expo-location';

let last: { lat: number; lon: number; t: number } | null = null;
/** 데모 중에는 GPS 대신 시나리오의 예시 위치(공개 좌표)를 쓴다. null이면 GPS */
let demoPos: { lat: number; lon: number } | null = null;
export const setDemoPosition = (p: { lat: number; lon: number } | null) => {
  demoPos = p;
};
export const demoPosition = () => demoPos;
export const lastPosition = () => demoPos ?? (last && Date.now() - last.t < 30 * 60 * 1000 ? { lat: last.lat, lon: last.lon } : null);

export type LocResult = { ok: true; lat: number; lon: number } | { ok: false; reason: 'denied' | 'unavailable' };

export async function permissionState(): Promise<'granted' | 'denied' | 'undetermined'> {
  if (demoPos) return 'granted';
  try {
    const p = await Location.getForegroundPermissionsAsync();
    return p.granted ? 'granted' : p.canAskAgain ? 'undetermined' : 'denied';
  } catch {
    return 'undetermined';
  }
}

export async function requestPermission(): Promise<boolean> {
  try {
    const p = await Location.requestForegroundPermissionsAsync();
    return p.granted;
  } catch {
    return false;
  }
}

/** 권한을 다시 물을 수 있는지(‘다시 묻지 않음’이면 false → 휴대폰 설정으로 보냄) */
export async function canAskLocation(): Promise<boolean> {
  try {
    const p = await Location.getForegroundPermissionsAsync();
    return p.granted || p.canAskAgain;
  } catch {
    return true;
  }
}

/** force=false면 30분 안에 잡은 위치를 다시 쓴다(배터리·시간 절약). */
export async function locateOnce(ask: boolean, force = true): Promise<LocResult> {
  if (demoPos) return { ok: true, ...demoPos };
  if (!force) {
    const p = lastPosition();
    if (p) return { ok: true, ...p };
  }
  try {
    let p = await Location.getForegroundPermissionsAsync();
    if (!p.granted && ask && p.canAskAgain) p = await Location.requestForegroundPermissionsAsync();
    if (!p.granted) return { ok: false, reason: 'denied' };
    // 실내·지하에서 응답이 오지 않을 수 있어 8초 제한, 그다음 10분 안의 마지막 위치
    const pos =
      (await Promise.race([
        Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced }),
        new Promise<null>((r) => setTimeout(() => r(null), 8000)),
      ])) ?? (await Location.getLastKnownPositionAsync({ maxAge: 10 * 60 * 1000 }));
    if (!pos) return { ok: false, reason: 'unavailable' };
    last = { lat: pos.coords.latitude, lon: pos.coords.longitude, t: Date.now() };
    return { ok: true, lat: last.lat, lon: last.lon };
  } catch {
    return { ok: false, reason: 'unavailable' };
  }
}
