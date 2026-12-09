import Constants from 'expo-constants';
import type { ViewStyle } from 'react-native';
import type { MapData, MapMsg } from '../logic/mapHtml';

export const kakaoKey = (): string => (Constants.expoConfig?.extra as { kakaoJsKey?: string } | undefined)?.kakaoJsKey ?? '';

export type KakaoMapProps = {
  data: MapData;
  style?: ViewStyle;
  onMsg?: (m: MapMsg) => void;
  onFail?: () => void;
  a11yLabel?: string;
};
