/**
 * 라인 아이콘 한 세트(lucide, 선 두께 2). 한 아이콘 = 한 뜻:
 * Building2 쉼터, LocateFixed 내 위치, Navigation 길찾기, ExternalLink 다른 앱, Bell 알림, History 과거 자료 재생,
 * CircleCheck 안전, Thermometer 폭염, TriangleAlert 오존 나쁨, OctagonAlert 폭염+오존, CircleHelp 자료 없음
 */
import {
  Bell, Building2, Car, Check, ChevronDown, ChevronRight, ChevronUp, Circle, CircleCheck, CircleHelp, ExternalLink, Footprints, History, House,
  LocateFixed, Map, Motorbike, Navigation, OctagonAlert, Play, RefreshCw, Settings, Square, Thermometer, TriangleAlert, WifiOff, X,
} from 'lucide-react-native';
import React from 'react';
import { Platform } from 'react-native';
import { iconSize, iconStroke } from '../theme';

const ICONS = {
  Bell, Building2, Car, Check, ChevronDown, ChevronRight, ChevronUp, Circle, CircleCheck, CircleHelp, ExternalLink, Footprints, History, House,
  LocateFixed, Map, Motorbike, Navigation, OctagonAlert, Play, RefreshCw, Settings, Square, Thermometer, TriangleAlert, WifiOff, X,
};
export type IconName = keyof typeof ICONS;

export function Icon({ name, color, size = iconSize.md }: { name: IconName; color: string; size?: number }) {
  const C = ICONS[name];
  // 장식용: 접근성 이름은 함께 쓰는 글자/버튼에 있다
  return <C color={color} size={size} strokeWidth={iconStroke} {...(Platform.OS === 'web' ? { 'aria-hidden': true } : { accessibilityElementsHidden: true, importantForAccessibility: 'no' as const })} />;
}
