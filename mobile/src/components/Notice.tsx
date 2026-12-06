import React from 'react';
import { StyleSheet, View } from 'react-native';
import { ago } from '../logic/status';
import { space, useTheme } from '../theme';
import { Button } from './Button';
import { Icon } from './Icon';
import { Txt } from './Txt';

/** 오프라인·오류 안내: 마지막 값과 받은 시각을 함께 보여 준다. */
export function StaleNote({ savedAt, onRetry }: { savedAt: number | null; onRetry: () => void }) {
  const { c } = useTheme();
  return (
    <View style={[styles.row, { borderColor: c.line }]}>
      <Icon name="WifiOff" color={c.textSub} />
      <View style={{ flex: 1 }}>
        <Txt v="label">연결이 끊겼어요</Txt>
        <Txt tone="sub">{savedAt ? `${ago(savedAt, Date.now())}에 받은 정보를 보여 드려요` : '받아 둔 정보가 없어요'}</Txt>
      </View>
      <Button kind="secondary" label="다시" onPress={onRetry} />
    </View>
  );
}

export function ErrorBox({ title, body, onRetry }: { title: string; body: string; onRetry: () => void }) {
  return (
    <View style={{ gap: space.md, paddingVertical: space.xl }}>
      <Txt v="heading">{title}</Txt>
      <Txt tone="sub">{body}</Txt>
      <Button kind="secondary" icon="RefreshCw" label="다시 시도" onPress={onRetry} />
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: space.md, borderWidth: 1, borderRadius: 8, padding: space.md },
});
