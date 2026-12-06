import React from 'react';
import { StyleSheet, View } from 'react-native';
import { ago } from '../logic/status';
import { space, useTheme } from '../theme';
import { Button } from './Button';
import { Card } from './Card';
import { IconCircle } from './Icon';
import { Txt } from './Txt';

/** 연결이 끊겼을 때 마지막으로 받은 값의 시각 */
export function StaleNote({ savedAt, onRetry }: { savedAt: number | null; onRetry: () => void }) {
  const { c } = useTheme();
  return (
    <View style={[styles.row, { backgroundColor: c.surface }]}>
      <Txt v="caption" tone="sub" style={{ flex: 1 }}>{savedAt ? `${ago(savedAt, Date.now())} 정보` : '받아 둔 정보 없음'}</Txt>
      <Button small kind="ghost" label="다시 받기" onPress={onRetry} />
    </View>
  );
}

/** 불러오기 실패: 카드 하나. */
export function ErrorBox({ title, body, onRetry }: { title: string; body: string; onRetry: () => void; big?: boolean }) {
  const { c, s } = useTheme();
  return (
    <Card style={{ gap: space.md }}>
      <View accessible accessibilityRole="summary" accessibilityLabel={`${title}. ${body}`} style={{ flexDirection: 'row', gap: space.md, alignItems: 'center' }}>
        <IconCircle name="WifiOff" color={s.unknown.fg} bg={c.surface} />
        <View style={{ flex: 1 }}>
          <Txt v="heading">{title}</Txt>
          <Txt tone="sub">{body}</Txt>
        </View>
      </View>
      <Button icon="RefreshCw" label="다시 불러오기" onPress={onRetry} />
    </Card>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: space.sm, borderRadius: 999, paddingLeft: space.lg },
});
