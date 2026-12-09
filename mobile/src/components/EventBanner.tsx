import { usePathname } from 'expo-router';
import React, { useEffect } from 'react';
import { AccessibilityInfo, Pressable, StyleSheet, View } from 'react-native';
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
 */
export function EventBanner() {
  const { banner, dismissBanner } = useLive();
  const path = usePathname();
  const { c, s } = useTheme();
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
    <View accessibilityLiveRegion="assertive" style={[styles.wrap, { backgroundColor: c.card }]}>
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
    </View>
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
