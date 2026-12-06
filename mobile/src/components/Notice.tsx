import React from 'react';
import { StyleSheet, View } from 'react-native';
import { ago } from '../logic/status';
import { radius, space, stroke, useTheme } from '../theme';
import { Button } from './Button';
import { Icon } from './Icon';
import { Txt } from './Txt';

/** 연결이 끊겼을 때 마지막으로 받은 값의 시각 */
export function StaleNote({ savedAt, onRetry }: { savedAt: number | null; onRetry: () => void }) {
  const { c } = useTheme();
  return (
    <View style={[styles.row, { borderColor: c.line }]}>
      <Icon name="WifiOff" color={c.textSub} />
      <Txt tone="sub" style={{ flex: 1 }}>{savedAt ? `${ago(savedAt, Date.now())}에 받은 정보예요` : '받아 둔 정보가 없어요'}</Txt>
      <Button kind="secondary" label="다시" onPress={onRetry} />
    </View>
  );
}

/** 불러오기 실패: 홈·지도 같은 모양. big이면 홈 상태 자리(큰 제목). */
export function ErrorBox({ title, body, onRetry, big }: { title: string; body: string; onRetry: () => void; big?: boolean }) {
  const { s: pal } = useTheme();
  return (
    <View style={{ gap: space.md }}>
      <View accessible accessibilityRole="summary" accessibilityLabel={`${title}. ${body}`} style={{ gap: space.sm }}>
        <Icon name="CircleHelp" color={pal.unknown.fg} size={big ? 32 : 24} />
        <Txt v={big ? 'display' : 'heading'}>{title}</Txt>
        <Txt v={big ? 'bodyLg' : 'body'} tone="sub">{body}</Txt>
      </View>
      <Button kind="secondary" icon="RefreshCw" label="다시 불러오기" onPress={onRetry} />
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: space.md, borderWidth: stroke.divider, borderRadius: radius, padding: space.md },
});
