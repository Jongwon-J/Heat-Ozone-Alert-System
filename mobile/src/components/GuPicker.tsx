import React, { useState } from 'react';
import { Modal, Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { GU_LIST } from '../logic/gu';
import { iconSize, radii, screenPad, space, stroke, touch, useTheme } from '../theme';
import { Icon } from './Icon';
import { Txt } from './Txt';

export function GuGrid({ value, onPick }: { value: string | null; onPick: (gu: string) => void }) {
  const { c } = useTheme();
  const [w, setW] = useState(0);
  // 3열이 본문 폭을 정확히 채우게(칸 사이 8)
  const cellW = w ? (w - 2 * space.sm) / 3 : undefined;
  return (
    <View accessibilityRole="radiogroup" accessibilityLabel="구 고르기" style={styles.grid} onLayout={(e) => setW(e.nativeEvent.layout.width)}>
      {GU_LIST.map((g) => {
        const on = g === value;
        return (
          <Pressable
            key={g}
            accessibilityRole="radio"
            accessibilityState={{ checked: on }}
            accessibilityLabel={g}
            onPress={() => onPick(g)}
            style={[styles.cell, cellW ? { width: cellW } : null, on ? { borderColor: c.accent, backgroundColor: c.accentSoft } : { borderColor: 'transparent', backgroundColor: c.card }]}
          >
            <View style={styles.cellIn}>
              {on ? <Icon name="Check" color={c.accent} size={iconSize.sm} /> : null}
              <Txt v="label" color={on ? c.accent : c.text}>{g}</Txt>
            </View>
          </Pressable>
        );
      })}
    </View>
  );
}

/** top: 격자 위에 넣을 것(예: '현재 위치로 자동' 버튼, 서울 밖 안내) */
export function GuPicker({ visible, value, onClose, onPick, title = '구 고르기', top }: { visible: boolean; value: string | null; onClose: () => void; onPick: (gu: string) => void; title?: string; top?: React.ReactNode }) {
  const { c } = useTheme();
  return (
    <Modal visible={visible} animationType="slide" onRequestClose={onClose}>
      <SafeAreaView style={{ flex: 1, backgroundColor: c.bg }}>
        <View style={styles.head}>
          <Txt v="heading">{title}</Txt>
          <Pressable accessibilityRole="button" accessibilityLabel="닫기" onPress={onClose} style={styles.close}>
            <Icon name="X" color={c.text} />
          </Pressable>
        </View>
        <ScrollView contentContainerStyle={{ padding: screenPad, gap: space.lg }}>
          {top}
          <GuGrid value={value} onPick={(g) => { onPick(g); onClose(); }} />
        </ScrollView>
      </SafeAreaView>
    </Modal>
  );
}

const styles = StyleSheet.create({
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
  cell: { minHeight: touch, width: '31.5%', alignItems: 'center', justifyContent: 'center', borderWidth: stroke.focus, borderRadius: radii.control },
  cellIn: { flexDirection: 'row', alignItems: 'center', gap: space.xxs },
  head: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingLeft: screenPad },
  close: { width: touch, height: touch, alignItems: 'center', justifyContent: 'center' },
});
