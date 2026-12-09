import * as Haptics from 'expo-haptics';
import { usePathname } from 'expo-router';
import React, { useEffect } from 'react';
import { AccessibilityInfo, Pressable, StyleSheet, View } from 'react-native';
import { GestureDetector, usePanGesture } from 'react-native-gesture-handler';
import Animated, { Easing, useAnimatedStyle, useReducedMotion, useSharedValue, withSpring, withTiming } from 'react-native-reanimated';
import { scheduleOnRN } from 'react-native-worklets';
import { notifData, routeForNotification, useLive } from '../state/live';
import { iconSize, radii, screenPad, shadow, space, touch, useTheme } from '../theme';
import { Icon } from './Icon';
import { Badge } from './Section';
import { shelterName } from '../logic/travel';
import { Txt } from './Txt';

/**
 * 앱 안 알림 배너(웹·앱이 열려 있을 때의 알림): 두 줄로 짧게.
 * 1줄: 제목('[쉼표]' 뺌). 2줄: 쉼터가 있으면 '쉼터 이름 · 도보 N분'(1줄), 없으면(위치를 모름·해제·예보) 본문(2줄까지).
 * 푸시 문구(상태규칙_공유.md 3절)는 서버 것을 그대로 쓰고, 배너는 그중 제목과 '{쉼터 이름} 도보 N분'만 다시 보여 준다.
 * 위치를 모르면 서버가 쉼터를 빼므로 배너에도 쉼터 줄이 없다. 누르면 발령은 홈(맨 위 '알림 속 쉼터 [길찾기]'),
 * 예보는 홈 '내일', 해제는 홈(탭 1번). 쉼터 화면에서는 숨긴다. 실제 기록이 아닌 알림은 '예시' 배지.
 * 발령 + 쉼터면 누르는 즉시 지도 탭의 그 쉼터 도보 경로(routeForNotification → showRoute).
 * 닫기: 위로 밀기(손을 뗄 때 32px 넘게 올렸거나 위로 튕기면 닫힘, 아니면 제자리로 스프링) 또는 오른쪽 X(48×48).
 */
const EASE_OUT = Easing.bezier(0.23, 1, 0.32, 1);
const DISMISS_DIST = -32;      // 이만큼 위로 올리고 놓으면 닫음
const DISMISS_VEL = -600;      // 또는 이 속도(px/s)로 위로 튕기면 닫음
export function EventBanner() {
  const { banner, dismissBanner } = useLive();
  const path = usePathname();
  const { c, s } = useTheme();
  const reduced = useReducedMotion();
  const y = useSharedValue(0);
  const fade = useSharedValue(1);
  // 새 배너가 오면 제자리에서 시작
  useEffect(() => {
    y.set(0);
    fade.set(1);
  }, [banner?.id]); // eslint-disable-line react-hooks/exhaustive-deps
  const closeAfterSwipe = () => {
    if (process.env.EXPO_OS !== 'web') Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light).catch(() => {});
    dismissBanner();
  };
  // 위로 밀어 닫기: UI 스레드에서 따라가고, 닫을 때만 RN 쪽으로 한 번 넘긴다. 세로 10px 넘게 움직여야 시작(누르기는 그대로)
  const pan = usePanGesture({
    activeOffsetY: [-10, 10],
    onUpdate: (e) => {
      'worklet';
      // 아래로는 고무줄처럼 조금만
      y.set(e.translationY < 0 ? e.translationY : e.translationY * 0.2);
    },
    onDeactivate: (e) => {
      'worklet';
      if (e.translationY < DISMISS_DIST || e.velocityY < DISMISS_VEL) {
        const done = (fin?: boolean) => {
          'worklet';
          if (fin) scheduleOnRN(closeAfterSwipe);
        };
        // 동작 줄이기: 위로 날리지 않고 흐려지며 닫힘
        if (reduced) fade.set(withTiming(0, { duration: 150 }, done));
        else y.set(withTiming(-160, { duration: 200, easing: EASE_OUT }, done));
      } else {
        y.set(withSpring(0, { duration: 300, dampingRatio: 0.8, velocity: e.velocityY }));
      }
    },
  });
  const moving = useAnimatedStyle(() => ({
    transform: [{ translateY: y.get() }],
    opacity: fade.get() * (1 + Math.max(-1, y.get() / 160)),
  }));
  // 새 알림은 스크린리더가 바로 읽게
  useEffect(() => {
    if (banner) AccessibilityInfo.announceForAccessibility(`${banner.title}. ${banner.body}`);
  }, [banner?.id]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!banner) return null;
  if (path.startsWith('/shelters')) return null;
  const issueKey = banner.state === 'compound' || banner.state === 'heat' ? banner.state : 'blind';
  const tone = banner.kind === 'issue' ? s[issueKey] : banner.kind === 'release' ? s.safe : s.unknown;
  const icon = banner.kind === 'issue' ? (banner.state === 'heat' ? 'Thermometer' : banner.state === 'compound' ? 'OctagonAlert' : 'TriangleAlert') : banner.kind === 'release' ? 'CircleCheck' : 'Bell';
  const n = banner.nearest;
  const travel = n?.minutes != null ? `${n.mode === 'car' ? '차 약' : '도보'} ${n.minutes}분` : null;
  const body = banner.body.replace(/\s*\(예시 알림\)$/, '');
  const line2 = n && travel ? `${shelterName(n.name)} · ${travel}` : body;
  const go = () => {
    dismissBanner();
    routeForNotification(banner.kind, notifData(banner));
  };
  return (
    <GestureDetector gesture={pan}>
    <Animated.View accessibilityLiveRegion="assertive" accessibilityHint="위로 밀면 닫혀요" style={[styles.wrap, { backgroundColor: c.card }, moving]}>
      <Pressable accessibilityRole="button" accessibilityLabel={`${banner.title}. ${n && travel ? `가까운 쉼터 ${line2}` : line2}`} onPress={go} style={styles.main}>
        <Icon name={icon} color={tone.fg} size={iconSize.md} />
        {/* 푸시 제목의 '[쉼표]'는 앱 안에서는 빼고 보여 준다 */}
        <View style={{ flex: 1, gap: space.xxs }}>
          <View style={styles.titleRow}>
            <Txt v="bodyStrong" numberOfLines={1} style={{ flexShrink: 1 }}>{banner.title.replace(/^\[쉼표\]\s*/, '')}</Txt>
            {banner.example ? <Badge label="예시" color={c.textSub} bg={c.surface} /> : null}
          </View>
          {n && travel ? (
            // 이름이 길면 이름만 줄이고 '· 도보 N분'은 늘 보이게
            <View style={styles.titleRow}>
              <Icon name="Building2" color={c.accent} size={iconSize.sm} />
              <Txt v="label" color={c.accent} numberOfLines={1} style={styles.shrink}>{shelterName(n.name)}</Txt>
              <Txt v="label" color={c.accent} numberOfLines={1} style={styles.keep}>{`· ${travel}`}</Txt>
            </View>
          ) : (
            // 쉼터가 없는 알림(해제·예보·위치 모름)은 본문이 둘째 줄: '폭염경보는 계속돼요'처럼 뒷말이 중요해 2줄까지
            <Txt v="callout" tone="sub" numberOfLines={2}>{body}</Txt>
          )}
        </View>
        <Icon name="ChevronRight" color={c.textSub} size={iconSize.md} />
      </Pressable>
      <Pressable accessibilityRole="button" accessibilityLabel="알림 닫기" onPress={dismissBanner} style={styles.close}>
        <Icon name="X" color={c.textSub} size={iconSize.md} />
      </Pressable>
    </Animated.View>
    </GestureDetector>
  );
}

const styles = StyleSheet.create({
  wrap: { flexDirection: 'row', alignItems: 'center', marginHorizontal: screenPad, marginTop: space.sm, borderRadius: radii.control, ...shadow },
  main: { flex: 1, flexDirection: 'row', alignItems: 'center', gap: space.sm, paddingLeft: space.lg, paddingVertical: space.sm, minHeight: touch },
  titleRow: { flexDirection: 'row', alignItems: 'center', gap: space.xs },
  shrink: { flexShrink: 1, minWidth: 0 },
  keep: { flexShrink: 0 },
  close: { width: touch, height: touch, alignItems: 'center', justifyContent: 'center' },
});
