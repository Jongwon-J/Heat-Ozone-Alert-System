import React from 'react';
import { Modal, Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { GU_LIST } from '../logic/gu';
import { radius, screenPad, space, touch, useTheme } from '../theme';
import { Icon } from './Icon';
import { Txt } from './Txt';

export function GuGrid({ value, onPick }: { value: string | null; onPick: (gu: string) => void }) {
  const { c } = useTheme();
  return (
    <View style={styles.grid}>
      {GU_LIST.map((g) => {
        const on = g === value;
        return (
          <Pressable
            key={g}
            accessibilityRole="radio"
            accessibilityState={{ selected: on }}
            onPress={() => onPick(g)}
            style={[styles.cell, { borderColor: on ? c.accent : c.line, backgroundColor: on ? c.accent : 'transparent' }]}
          >
            <Txt v="label" color={on ? c.onAccent : c.text}>{g}</Txt>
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
  cell: { minHeight: touch, minWidth: 96, flexGrow: 1, flexBasis: '30%', alignItems: 'center', justifyContent: 'center', borderWidth: 1.5, borderRadius: radius },
  head: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingLeft: screenPad, borderBottomWidth: 1 },
  close: { width: touch, height: touch, alignItems: 'center', justifyContent: 'center' },
});
