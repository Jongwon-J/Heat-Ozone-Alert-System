/** 첫 실행 안내 3단계: 구 선택 → 위치 권한 → 알림 권한. 모든 단계에서 건너뛰기 가능, 권한은 이유와 함께. */
import { router } from 'expo-router';
import React, { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Button } from '../components/Button';
import { GuGrid } from '../components/GuPicker';
import { Icon } from '../components/Icon';
import { Segmented } from '../components/Segmented';
import { Txt } from '../components/Txt';
import { requestPermission } from '../state/location';
import { askNotification, supported } from '../state/notifications';
import { useSettings } from '../state/settings';
import { screenPad, space, touch, useTheme } from '../theme';

export default function Onboarding() {
  const { s, update } = useSettings();
  const { c } = useTheme();
  const [step, setStep] = useState(0);
  const [gu, setGu] = useState<string | null>(s.gu);

  const finish = () => {
    // 건너뛰면 구를 임의로 정하지 않는다(홈에서 '구 고르기'를 보여 줌, 1차 리뷰 B1)
    update({ onboarded: true, gu: gu ?? s.gu ?? null });
    router.replace('/');
  };
  const next = () => (step < 2 ? setStep(step + 1) : finish());

  return (
    <SafeAreaView style={[styles.root, { backgroundColor: c.bg }]}>
      <View style={styles.top}>
        <Txt tone="sub" accessibilityLabel={`3단계 중 ${step + 1}단계`}>{`${step + 1} / 3`}</Txt>
        <Pressable accessibilityRole="button" accessibilityLabel="안내 건너뛰기" onPress={finish} style={styles.skip}>
          <Txt v="label">건너뛰기</Txt>
        </Pressable>
      </View>
      <ScrollView contentContainerStyle={styles.body}>
        {step === 0 ? (
          <>
            <Txt v="title" accessibilityRole="header">주로 일하는 구를 골라 주세요</Txt>
            <Txt tone="sub">이 구의 오존·폭염 상태를 첫 화면에 보여 드려요. 나중에 바꿀 수 있어요.</Txt>
            <GuGrid value={gu} onPick={setGu} />
          </>
        ) : null}
        {step === 1 ? (
          <>
            <Icon name="LocateFixed" color={c.text} size={40} />
            <Txt v="title" accessibilityRole="header">가까운 쉼터를 찾을 때만 위치를 써요</Txt>
            <Txt v="bodyLg">쉼터 화면을 열 때 한 번만 확인하고, 위치는 저장하지 않아요. 허용하지 않아도 구를 골라 쉼터를 볼 수 있어요.</Txt>
            <Txt v="label" tone="sub">주로 어떻게 이동하세요?</Txt>
            <Segmented label="주로 쓰는 이동 수단" value={s.travelMode} onChange={(m) => update({ travelMode: m })}
              items={[{ key: 'walk', label: '도보', icon: 'Footprints' }, { key: 'moto', label: '오토바이', icon: 'Motorbike' }, { key: 'car', label: '자동차', icon: 'Car' }]} />
          </>
        ) : null}
        {step === 2 ? (
          <>
            <Icon name="Bell" color={c.text} size={40} />
            <Txt v="title" accessibilityRole="header">오존이 높아지거나 내려가면 알려 드릴게요</Txt>
            <Txt v="bodyLg">근무시간(10~18시)에 내 구 오존이 나빠지면 하루 최대 2번, 내려가면 한 번 알려 드려요. 전날 저녁 7시에는 내일 예보를 보내요.</Txt>
            {!supported ? <Txt tone="sub">이 기기(웹)에서는 앱 안 배너로 보여 드려요.</Txt> : null}
          </>
        ) : null}
      </ScrollView>
      <View style={[styles.footer, { borderTopColor: c.line }]}>
        {step === 0 && !gu ? <Txt tone="sub">구를 하나 고르면 다음으로 갈 수 있어요</Txt> : null}
        {step === 0 ? <Button big label="다음" disabled={!gu} onPress={() => { update({ gu }); next(); }} /> : null}
        {step === 1 ? <Button big label="위치 허용하기" onPress={async () => { await requestPermission(); next(); }} /> : null}
        {step === 2 ? <Button big label="알림 허용하기" onPress={async () => { await askNotification(); finish(); }} /> : null}
        {step > 0 ? <Button kind="secondary" label="나중에 할게요" onPress={next} /> : null}
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  top: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingLeft: screenPad },
  skip: { minHeight: touch, paddingHorizontal: screenPad, justifyContent: 'center' },
  body: { padding: screenPad, gap: space.lg },
  footer: { padding: screenPad, gap: space.sm, borderTopWidth: StyleSheet.hairlineWidth },
});
