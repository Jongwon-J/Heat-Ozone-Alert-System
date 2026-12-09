/**
 * 얇은 선 아이콘 한 세트(lucide, 두께 1.75). 한 아이콘 = 한 뜻:
 * Building2 쉼터, LocateFixed 내 위치, MapPin 현재 위치 구, Navigation 길찾기, Ellipsis 더 보기, Bell 알림,
 * CircleCheck 안전, Thermometer 폭염, Wind 오존(공기), TriangleAlert 오존 나쁨, OctagonAlert 폭염+오존, CircleHelp 정보 없음
 */
import {
  Bell, Building2, Car, Check, ChevronDown, ChevronLeft, ChevronRight, ChevronUp, Circle, CircleCheck, CircleHelp, Clock, Ellipsis, ExternalLink,
  FileText, Footprints, History, House, Info, LocateFixed, Map, MapPin, Navigation, OctagonAlert, Pause, Play, RefreshCw, RotateCcw, ServerOff, Settings, ShieldCheck,
  SkipForward, Square, Thermometer, TriangleAlert, WifiOff, Wind, X,
} from 'lucide-react-native';
import React from 'react';
import { Platform, View } from 'react-native';
import { circleSize, iconSize, iconStroke } from '../theme';

const ICONS = {
  Bell, Building2, Car, Check, ChevronDown, ChevronLeft, ChevronRight, ChevronUp, Circle, CircleCheck, CircleHelp, Clock, Ellipsis, ExternalLink,
  FileText, Footprints, History, House, Info, LocateFixed, Map, MapPin, Navigation, OctagonAlert, Pause, Play, RefreshCw, RotateCcw, ServerOff, Settings, ShieldCheck,
  SkipForward, Square, Thermometer, TriangleAlert, WifiOff, Wind, X,
};
export type IconName = keyof typeof ICONS;

const HIDE = Platform.OS === 'web' ? { 'aria-hidden': true } : { accessibilityElementsHidden: true, importantForAccessibility: 'no' as const };

export function Icon({ name, color, size = iconSize.md, strokeWidth = iconStroke }: { name: IconName; color: string; size?: number; strokeWidth?: number }) {
  const C = ICONS[name];
  // 장식용: 접근성 이름은 함께 쓰는 글자/버튼에 있다
  return <C color={color} size={size} strokeWidth={strokeWidth} {...HIDE} />;
}

/** 연한 색 원 안의 선 아이콘(카드 머리·목록 앞). 같은 아이콘을 모든 카드에 반복하지 않는다. */
const GLYPH = { sm: iconSize.md, md: iconSize.lg, lg: iconSize.xl } as const;
export function IconCircle({ name, color, bg, size = 'sm' }: { name: IconName; color: string; bg: string; size?: keyof typeof circleSize }) {
  const d = circleSize[size];
  return (
    <View style={{ width: d, height: d, borderRadius: d / 2, backgroundColor: bg, alignItems: 'center', justifyContent: 'center' }} {...HIDE}>
      <Icon name={name} color={color} size={GLYPH[size]} />
    </View>
  );
}
