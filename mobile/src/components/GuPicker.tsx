import React, { useState } from 'react';
import { Modal, Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { GU_LIST } from '../logic/gu';
import { radius, screenPad, space, touch, useTheme, stroke, iconSize } from '../theme';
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
            style={[styles.cell, cellW ? { width: cellW } : null, { borderColor: on ? c.accent : c.lineStrong, backgroundColor: on ? c.accent : 'transparent' }]}
          >
            <View style={styles.cellIn}>
              {on ? <Icon name="Check" color={c.onAccent} size={iconSize.sm} /> : null}
              <Txt v="label" color={on ? c.onAccent : c.text}>{g}</Txt>
            </View>
          </Pressable>
        );
      })}
    </View>
  );
}

export function GuPicker({ visible, value, onClose, onPick }: { visible: boolean; value: string | null; onClose: () => void; onPick: (gu: string) => void }) {
  const { c } = useTheme();
  return (
    <Modal visible={visible} animationType="slide" onRequestClose={onClose}>
      <SafeAreaView style={{ flex: 1, backgroundColor: c.bg }}>
        <View style={[styles.head, { borderBottomColor: c.line }]}>
          <Txt v="heading">구 고르기</Txt>
          <Pressable accessibilityRole="button" accessibilityLabel="닫기" onPress={onClose} style={styles.close}>
            <Icon name="X" color={c.text} />
          </Pressable>
        </View>
        <ScrollView contentContainerStyle={{ padding: screenPad }}>
          <GuGrid value={value} onPick={(g) => { onPick(g); onClose(); }} />
        </ScrollView>
      </SafeAreaView>
    </Modal>
  );
}

const styles = StyleSheet.create({
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
  cell: { minHeight: touch, width: '31.5%', alignItems: 'center', justifyContent: 'center', borderWidth: stroke.control, borderRadius: radius },
  cellIn: { flexDirection: 'row', alignItems: 'center', gap: 2 },
  head: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingLeft: screenPad, borderBottomWidth: stroke.divider },
  close: { width: touch, height: touch, alignItems: 'center', justifyContent: 'center' },
});
