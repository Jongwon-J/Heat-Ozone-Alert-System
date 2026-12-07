import React from 'react';
import { StyleSheet, View } from 'react-native';
import { SERVER_TEXT } from '../api/client';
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

/** 불러오기 실패 안내 문장: 폰 인터넷이 끊겼는지, 서버만 안 되는지에 따라 */
export function failText(error: string | null): string {
  if (error === SERVER_TEXT) return '컴퓨터의 서버가 켜져 있는지 확인해 주세요';
  if (error && error.startsWith('서버 응답')) return '잠시 뒤 다시 시도해 주세요';
  return '인터넷 연결을 확인해 주세요';
}

/** 불러오기 실패: 카드 하나. */
export function ErrorBox({ title, body, onRetry, server }: { title: string; body: string; onRetry: () => void; big?: boolean; server?: boolean }) {
  const { c, s } = useTheme();
  return (
    <Card style={{ gap: space.md }}>
      <View accessible accessibilityRole="summary" accessibilityLabel={`${title}. ${body}`} style={{ flexDirection: 'row', gap: space.md, alignItems: 'center' }}>
        <IconCircle name={server ? 'ServerOff' : 'WifiOff'} color={s.unknown.fg} bg={c.surface} />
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
