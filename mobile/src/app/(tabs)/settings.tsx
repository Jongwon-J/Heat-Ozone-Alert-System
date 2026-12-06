/** 설정: 내 구, 위치 공유, 알림 종류, 데모 모드, 서버 주소, 자료 출처. */
import { router } from 'expo-router';
import React, { useState } from 'react';
import { Pressable, StyleSheet, Switch, TextInput, View } from 'react-native';
import { apiBase } from '../../api/client';
import { Button } from '../../components/Button';
import { GuPicker } from '../../components/GuPicker';
import { Icon } from '../../components/Icon';
import { Screen } from '../../components/Screen';
import { Segmented } from '../../components/Segmented';
import { Txt } from '../../components/Txt';
import { useLive } from '../../state/live';
import { locateOnce } from '../../state/location';
import { askNotification, supported } from '../../state/notifications';
import { useSettings } from '../../state/settings';
import { radius, space, touch, useTheme } from '../../theme';

export default function SettingsScreen() {
  const { s, update } = useSettings();
  const { meta, startDemo, stopDemo, online, reRegister } = useLive();
  const { c } = useTheme();
  const [picker, setPicker] = useState(false);
  const [url, setUrl] = useState(s.apiUrl ?? '');
  const [busy, setBusy] = useState(false);
  const demo = meta?.demo;

  const setShare = async (v: boolean) => {
    update({ shareLocation: v });
    if (v) {
      const r = await locateOnce(true);
      if (!r.ok) update({ shareLocation: false });
      else reRegister();
    }
  };
  const setAlerts = async (k: 'alerts' | 'forecast', v: boolean) => {
    if (v && supported) await askNotification();
    update({ [k]: v });
  };

  return (
    <Screen>
      <Txt v="title" accessibilityRole="header">설정</Txt>

      <Section title="내 구">
        <Pressable accessibilityRole="button" accessibilityLabel={`내 구 ${s.gu ?? '없음'}, 바꾸기`} onPress={() => setPicker(true)} style={[styles.row, { borderBottomColor: c.line }]}>
          <Txt v="bodyLg" style={{ flex: 1 }}>{s.gu ?? '고르지 않음'}</Txt>
          <Icon name="ChevronRight" color={c.textSub} />
        </Pressable>
      </Section>

      <Section title="알림">
        <SwitchRow label="오존 발령·해제" sub="내 구 오존이 높아지거나 내려가면 알려 드려요(하루 최대 2번)" value={s.alerts} onChange={(v) => setAlerts('alerts', v)} />
        <SwitchRow label="전날 저녁 예보" sub="매일 19시, 내일 오존 사각지대 가능성을 공식 예보로 알려 드려요" value={s.forecast} onChange={(v) => setAlerts('forecast', v)} />
        <SwitchRow label="위치 공유" sub="켜면 알림에 가까운 쉼터를 함께 보내 드려요. 정확한 위치 대신 100m 칸 번호만 3시간 동안 서버 메모리에 두고 저장하지 않아요" value={s.shareLocation} onChange={setShare} />
        {!supported ? <Txt tone="sub">이 기기(웹)에서는 휴대폰 알림 대신 앱 안 배너로 보여 드려요.</Txt> : null}
      </Section>

      <Section title="데모 모드">
        <Txt tone="sub">{demo ? `발표용으로 ${demo.date} 하루(10~18시)를 빠르게 재생해요. 재생 중에는 화면 위에 표시돼요.` : '서버가 실제 자료 모드라 데모를 쓸 수 없어요.'}</Txt>
        {demo ? (
          <>
            <Segmented label="재생 속도(1시간당)" value={String(s.demoSecondsPerHour) as '10' | '20' | '40'} onChange={(v) => update({ demoSecondsPerHour: Number(v) })}
              items={[{ key: '10', label: '10초' }, { key: '20', label: '20초' }, { key: '40', label: '40초' }]} />
            <Button
              icon={demo.running ? 'Square' : 'Play'}
              label={demo.running ? '재생 멈추기' : '재생 시작'}
              disabled={busy}
              onPress={async () => {
                setBusy(true);
                try {
                  if (demo.running) await stopDemo();
                  else {
                    await startDemo();
                    router.push('/');
                  }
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
          style={[styles.input, { borderColor: c.lineStrong, color: c.text }]}
        />
        <Button kind="secondary" label="서버 주소 저장" onPress={() => update({ apiUrl: url.trim() || null })} />
      </Section>

      <Section title="자료와 한계">
        <Txt tone="sub">오존: 에어코리아 구별 도시대기측정소 1시간값. 실시간 자료는 확정 전 자료라 나중에 바뀔 수 있어요.</Txt>
        <Txt tone="sub">폭염 특보·예보: 기상청. 내일 예보는 에어코리아 대기질 예보와 기상청 단기예보만 써요(자체 예측 없음).</Txt>
        <Txt tone="sub">쉼터: 서울시 무더위쉼터·이동노동자 쉼터 1,045곳. 편의점 동행쉼터·이륜차 정비센터는 준비 중이에요.</Txt>
        <Txt tone="sub">이동 시간: 도보 분당 80m. 자동차는 서울 평균 통행속도로 계산한 임시값, 오토바이는 거리만 보여 드려요. 오토바이 길찾기는 자동차 경로로 열려요.</Txt>
        <Button kind="secondary" label="처음 안내 다시 보기" onPress={() => { update({ onboarded: false }); router.replace('/onboarding'); }} />
      </Section>

      <GuPicker visible={picker} value={s.gu} onClose={() => setPicker(false)} onPick={(g) => update({ gu: g })} />
    </Screen>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <View style={{ gap: space.sm, marginTop: space.sm }}>
      <Txt v="label" tone="sub" accessibilityRole="header">{title}</Txt>
      {children}
    </View>
  );
}

function SwitchRow({ label, sub, value, onChange }: { label: string; sub: string; value: boolean; onChange: (v: boolean) => void }) {
  const { c } = useTheme();
  return (
    <Pressable accessibilityRole="switch" accessibilityState={{ checked: value }} accessibilityLabel={label} accessibilityHint={sub} onPress={() => onChange(!value)} style={[styles.row, { borderBottomColor: c.line }]}>
      <View style={{ flex: 1, gap: 2 }}>
        <Txt v="bodyLg">{label}</Txt>
        <Txt tone="sub">{sub}</Txt>
      </View>
      <Switch value={value} onValueChange={onChange} accessibilityElementsHidden importantForAccessibility="no" />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: space.md, minHeight: touch + 8, paddingVertical: space.sm, borderBottomWidth: 1 },
  input: { minHeight: touch, borderWidth: 1.5, borderRadius: radius, paddingHorizontal: space.md, fontSize: 16 },
});
