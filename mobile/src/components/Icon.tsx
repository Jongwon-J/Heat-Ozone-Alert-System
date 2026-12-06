/** 라인 아이콘 한 세트(lucide, 선 두께 2). 이모지 아이콘은 쓰지 않는다. */
import {
  Bell, Car, Check, ChevronDown, ChevronRight, CircleCheck, CircleHelp, Footprints, House, Info, LocateFixed, Map, MapPin,
  Motorbike, Navigation, OctagonAlert, Play, RefreshCw, Settings, Square, Thermometer, TriangleAlert, WifiOff, X,
} from 'lucide-react-native';
import React from 'react';
import { Platform } from 'react-native';
import { iconSize, iconStroke } from '../theme';

const ICONS = {
  Bell, Car, Check, ChevronDown, ChevronRight, CircleCheck, CircleHelp, Footprints, House, Info, LocateFixed, Map, MapPin,
  Motorbike, Navigation, OctagonAlert, Play, RefreshCw, Settings, Square, Thermometer, TriangleAlert, WifiOff, X,
};
export type IconName = keyof typeof ICONS;

export function Icon({ name, color, size = iconSize.md }: { name: IconName; color: string; size?: number }) {
  const C = ICONS[name];
  // 장식용: 접근성 이름은 함께 쓰는 글자/버튼에 있다
  return <C color={color} size={size} strokeWidth={iconStroke} {...(Platform.OS === 'web' ? { 'aria-hidden': true } : { accessibilityElementsHidden: true, importantForAccessibility: 'no' as const })} />;
}
