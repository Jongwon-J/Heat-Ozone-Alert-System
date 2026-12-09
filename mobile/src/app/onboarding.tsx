/**
 * 첫 실행 안내: 위치 권한 → (위치를 못 쓰거나 서울 밖이면) 구 고르기 → 알림 권한. 모든 단계에서 건너뛰기 가능.
 * 구는 GPS로 자동으로 정하므로 '주로 일하는 구' 단계는 없다(설정의 선택 항목).
 */
import { router } from 'expo-router';
import React, { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Button } from '../components/Button';
import { Switch } from '../components/Switch';
import { GuGrid } from '../components/GuPicker';
import { IconCircle } from '../components/Icon';
import { Txt } from '../components/Txt';
import { usePlace } from '../state/place';
import { askNotification, supported } from '../state/notifications';
import { useSettings } from '../state/settings';
import { radii, screenPad, space, stroke, touch, useTheme } from '../theme';

type Step = 'location' | 'gu' | 'notify';

export default function Onboarding() {
  const { s, update } = useSettings();
  const place = usePlace();
  const { c } = useTheme();
  const [step, setStep] = useState<Step>('location');
  const [why, setWhy] = useState<'outside' | 'denied' | null>(null);
  const [gu, setGu] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // 알림에 가까운 쉼터(기본 꺼짐): 위치 단계에서 본인이 고른다
  const [nearIn, setNearIn] = useState(false);
  const steps: Step[] = step === 'gu' || why ? ['location', 'gu', 'notify'] : ['location', 'notify'];
  const idx = steps.indexOf(step);

  const finish = () => {
    // 직접 고른 구가 있으면 그 구, 아니면 GPS가 정한 구(없으면 홈에서 다시 묻는다)
    update({ onboarded: true, ...(gu ? { gu, guSource: 'manual' as const } : {}) });
    router.replace('/');
  };

  const allowLocation = async () => {
    setBusy(true);
    const p = await place.refresh({ ask: true, force: true });
    setBusy(false);
    if (p.status === 'ok') {
      if (nearIn) update({ shareLocation: true });
      return setStep('notify');
    }
    setWhy(p.status === 'outside' ? 'outside' : 'denied');
    setStep('gu');
  };

  return (
    <SafeAreaView style={[styles.root, { backgroundColor: c.bg }]}>
      <View style={styles.top}>
        <View style={styles.dots} accessible accessibilityLabel={`${steps.length}단계 중 ${idx + 1}단계`}>
          {steps.map((k, i) => <View key={k} style={[styles.dot, { backgroundColor: i === idx ? c.accent : c.lineStrong, width: i === idx ? 20 : 8 }]} />)}
        </View>
        <Pressable accessibilityRole="button" accessibilityLabel="안내 건너뛰기" onPress={finish} style={styles.skip}>
          <Txt v="label" tone="sub">건너뛰기</Txt>
        </Pressable>
      </View>
      <ScrollView contentContainerStyle={styles.body}>
        {step === 'location' ? (
          <>
            <IconCircle name="LocateFixed" color={c.accent} bg={c.accentSoft} size="lg" />
            <Txt v="title" accessibilityRole="header">지금 있는 곳 기준으로 보여 줘요</Txt>
            <Txt v="bodyLg" tone="sub">구 상태와 가까운 쉼터를 위치로 찾아요. 위치는 저장하지 않아요.</Txt>
            <Pressable accessibilityRole="switch" accessibilityState={{ checked: nearIn }} accessibilityLabel="알림에 가까운 쉼터 같이 받기"
              accessibilityHint="켜면 알림에 가장 가까운 쉼터와 도보 시간이 같이 와요" onPress={() => setNearIn(!nearIn)}
              style={[styles.choice, { backgroundColor: c.card, borderColor: nearIn ? c.accent : c.line }]}>
              <View style={{ flex: 1, gap: space.xxs }}>
                <Txt v="bodyLg">알림에 가까운 쉼터 같이 받기</Txt>
                <Txt tone="sub">켜면 알림에 가장 가까운 쉼터와 도보 시간이 같이 와요</Txt>
              </View>
              <Switch value={nearIn} onChange={setNearIn} />
            </Pressable>
          </>
        ) : null}
        {step === 'gu' ? (
          <>
            <Txt v="title" accessibilityRole="header">{why === 'outside' ? '현재 위치가 서울 밖이에요' : '볼 구를 골라 주세요'}</Txt>
            <Txt tone="sub">{why === 'outside' ? '서울 구를 고르면 그 구 상태를 보여 줘요' : '위치 없이도 고른 구의 상태를 볼 수 있어요'}</Txt>
            <GuGrid value={gu} onPick={setGu} />
          </>
        ) : null}
        {step === 'notify' ? (
          <>
            <IconCircle name="Bell" color={c.accent} bg={c.accentSoft} size="lg" />
            <Txt v="title" accessibilityRole="header">오존이 나빠지면 알려 줘요</Txt>
            <Txt v="bodyLg" tone="sub">{place.gu ? `${place.gu} 기준 · 발령·해제와 전날 저녁 예보` : '발령·해제와 전날 저녁 예보'}</Txt>
            {!supported ? <Txt tone="sub">웹에서는 휴대폰 알림이 오지 않아요</Txt> : null}
          </>
        ) : null}
      </ScrollView>
      <View style={styles.footer}>
        {step === 'location' ? <Button big kind="primary" label={busy ? '위치 확인 중…' : '위치 허용'} disabled={busy} onPress={allowLocation} /> : null}
        {step === 'location' ? <Button kind="ghost" label="나중에" onPress={() => { setWhy('denied'); setStep('gu'); }} /> : null}
        {step === 'gu' ? <Button big kind="primary" label="다음" disabled={!gu} onPress={() => setStep('notify')} /> : null}
        {step === 'notify' ? <Button big kind="primary" label="알림 허용" onPress={async () => { await askNotification(); finish(); }} /> : null}
        {step === 'notify' ? <Button kind="ghost" label="나중에" onPress={finish} /> : null}
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  top: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingLeft: screenPad },
  dots: { flexDirection: 'row', gap: 6, alignItems: 'center' },
  dot: { height: 8, borderRadius: radii.pill },
  skip: { minHeight: touch, paddingHorizontal: screenPad, justifyContent: 'center' },
  body: { padding: screenPad, paddingTop: space.xxl, gap: space.lg },
  footer: { padding: screenPad, gap: space.xs },
  choice: { flexDirection: 'row', alignItems: 'center', gap: space.md, minHeight: touch, padding: space.lg, borderRadius: radii.control, borderWidth: stroke.focus },
});
