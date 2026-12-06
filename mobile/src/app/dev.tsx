/** 숨은 개발자 메뉴(설정 > 앱 정보 > 버전 7번 누르기): 데모(과거 자료 재생), 서버 주소. */
import { router, Stack } from 'expo-router';
import { useState } from 'react';
import { Alert, Pressable, StyleSheet, TextInput, View } from 'react-native';
import { apiBase } from '../api/client';
import { Button } from '../components/Button';
import { Icon } from '../components/Icon';
import { Screen } from '../components/Screen';
import { Section } from '../components/Section';
import { Segmented } from '../components/Segmented';
import { Txt } from '../components/Txt';
import { demoDateText } from '../logic/status';
import { useLive } from '../state/live';
import { useSettings } from '../state/settings';
import { radius, space, stroke, touch, type as T, useTheme } from '../theme';

export default function Dev() {
  const { s, update } = useSettings();
  const { meta, startDemo, stopDemo, online } = useLive();
  const { c } = useTheme();
  const [url, setUrl] = useState(s.apiUrl ?? '');
  const [busy, setBusy] = useState(false);
  const demo = meta?.demo;
  return (
    <Screen>
      <Stack.Screen options={{ title: '개발자 메뉴', headerShown: true }} />
      <Section title="데모(과거 자료 재생)" first>
        <Txt tone="sub">{demo ? '과거 하루를 전날 저녁 7시부터 빠르게 재생해요' : '서버가 실제 자료 모드예요'}</Txt>
        {demo ? (
          <>
            {(demo.dates ?? []).length > 1 ? (
              <View style={{ gap: space.xs }}>
                {demo.dates.map((d) => {
                  const on = (s.demoDate ?? demo.date) === d.date;
                  return (
                    <Pressable key={d.date} accessibilityRole="radio" accessibilityState={{ checked: on }} onPress={() => update({ demoDate: d.date })}
                      style={[styles.dateRow, on ? { borderColor: c.accent, backgroundColor: c.accentSoft } : { borderColor: c.line, backgroundColor: c.card }]}>
                      <Icon name={on ? 'CircleCheck' : 'Circle'} color={on ? c.accent : c.textSub} size={20} />
                      <View style={{ flex: 1 }}>
                        <Txt v="label">{demoDateText(d.date)}</Txt>
                        <Txt tone="sub">{d.title}</Txt>
                      </View>
                    </Pressable>
                  );
                })}
              </View>
            ) : null}
            <Segmented label="재생 속도(1시간당)" value={String(s.demoSecondsPerHour) as '10' | '20' | '40'} onChange={(v) => update({ demoSecondsPerHour: Number(v) })}
              items={[{ key: '10', label: '10초' }, { key: '20', label: '20초' }, { key: '40', label: '40초' }]} />
            <Button
              kind="primary"
              icon={demo.running ? 'Square' : 'Play'}
              label={demo.running ? '재생 멈추기' : '재생 시작'}
              disabled={busy}
              onPress={async () => {
                setBusy(true);
                try {
                  if (demo.running) await stopDemo();
                  else {
                    await startDemo(s.demoDate ?? demo.date);
                    router.push('/');
                  }
                } catch (e) {
                  Alert.alert(demo.running ? '데모를 멈추지 못했어요' : '데모를 시작하지 못했어요', e instanceof Error ? e.message : undefined);
                } finally {
                  setBusy(false);
                }
              }}
            />
          </>
        ) : null}
      </Section>

      <Section title="서버 연결">
        <Txt tone="sub">{online ? `연결됨 · ${apiBase()}` : `연결 안 됨 · ${apiBase()}`}</Txt>
        <TextInput
          value={url}
          onChangeText={setUrl}
          placeholder="예: http://192.168.0.10:8000 (비우면 자동)"
          placeholderTextColor={c.textSub}
          autoCapitalize="none"
          autoCorrect={false}
          accessibilityLabel="서버 주소"
          style={[styles.input, { borderColor: c.lineStrong, color: c.text, backgroundColor: c.card }]}
        />
        <Button kind="secondary" label="서버 주소 저장" onPress={() => update({ apiUrl: url.trim() || null })} />
      </Section>

    </Screen>
  );
}

const styles = StyleSheet.create({
  dateRow: { flexDirection: 'row', alignItems: 'center', gap: space.sm, borderRadius: radius, padding: space.md, minHeight: touch, borderWidth: stroke.focus },
  input: { minHeight: touch, borderWidth: stroke.control, borderRadius: radius, paddingHorizontal: space.md, ...T.body },
});
