import type { ReactNode } from 'react';
import {
  ActivityIndicator,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
  type RefreshControlProps,
  type TextInputProps,
} from 'react-native';

import { ApiError, NetworkError } from '@/api/client';

import { colors, spacing } from './theme';

export function Screen({ children, refreshControl }: { children: ReactNode; refreshControl?: React.ReactElement<RefreshControlProps> }) {
  return (
    <ScrollView style={styles.screen} contentContainerStyle={styles.screenContent} refreshControl={refreshControl}
                keyboardShouldPersistTaps="handled">
      {children}
    </ScrollView>
  );
}

export function Card({ children }: { children: ReactNode }) {
  return <View style={styles.card}>{children}</View>;
}

type ButtonProps = {
  title: string;
  onPress: () => void;
  disabled?: boolean;
  loading?: boolean;
  variant?: 'primary' | 'secondary';
};

export function Button({ title, onPress, disabled, loading, variant = 'primary' }: ButtonProps) {
  const inactive = disabled || loading;
  const primary = variant === 'primary';
  return (
    <Pressable
      accessibilityRole="button"
      onPress={onPress}
      disabled={inactive}
      style={({ pressed }) => [
        styles.button,
        primary ? styles.buttonPrimary : styles.buttonSecondary,
        inactive && styles.buttonDisabled,
        pressed && styles.buttonPressed,
      ]}
    >
      {loading ? (
        <ActivityIndicator color={primary ? colors.primaryText : colors.primary} />
      ) : (
        <Text style={[styles.buttonText, !primary && styles.buttonTextSecondary]}>{title}</Text>
      )}
    </Pressable>
  );
}

export function Field({ label, ...props }: TextInputProps & { label: string }) {
  return (
    <View style={styles.field}>
      <Text style={styles.label}>{label}</Text>
      <TextInput style={[styles.input, props.editable === false && styles.inputDisabled]}
                 placeholderTextColor={colors.muted} {...props} />
    </View>
  );
}

export function Notice({ kind, children }: { kind: 'error' | 'warning' | 'success' | 'info'; children: ReactNode }) {
  const palette = {
    error: [colors.dangerBg, colors.danger],
    warning: [colors.warningBg, colors.warning],
    success: [colors.successBg, colors.success],
    info: ['#E8F0F8', colors.primary],
  }[kind];
  return (
    <View style={[styles.notice, { backgroundColor: palette[0] }]}>
      <Text style={{ color: palette[1] }}>{children}</Text>
    </View>
  );
}

/** Komunikat dla użytkownika: rozróżnia brak sieci od błędu zwróconego przez serwer (NFR-09). */
export function describeError(error: unknown): string {
  if (error instanceof NetworkError) return error.message;
  if (error instanceof ApiError) {
    const fields = error.details?.fields as Record<string, string[]> | undefined;
    if (error.code === 'VALIDATION_ERROR' && fields) {
      return Object.values(fields).flat().join('\n') || error.message;
    }
    return error.message;
  }
  return 'Nieoczekiwany błąd aplikacji';
}

export function ErrorNotice({ error }: { error: unknown }) {
  return error ? <Notice kind="error">{describeError(error)}</Notice> : null;
}

export function Loading() {
  return <ActivityIndicator style={{ marginVertical: spacing.xl }} color={colors.primary} />;
}

export function Row({ left, right, sub }: { left: ReactNode; right?: ReactNode; sub?: ReactNode }) {
  return (
    <View style={styles.row}>
      <View style={{ flex: 1 }}>
        <Text style={styles.rowTitle}>{left}</Text>
        {sub ? <Text style={styles.muted}>{sub}</Text> : null}
      </View>
      {right !== undefined ? <Text style={styles.rowRight}>{right}</Text> : null}
    </View>
  );
}

export const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.background },
  screenContent: { padding: spacing.lg, gap: spacing.md },
  card: { backgroundColor: colors.card, borderRadius: 12, padding: spacing.lg, gap: spacing.sm,
          borderWidth: StyleSheet.hairlineWidth, borderColor: colors.border },
  button: { minHeight: 48, borderRadius: 10, alignItems: 'center', justifyContent: 'center', paddingHorizontal: spacing.lg },
  buttonPrimary: { backgroundColor: colors.primary },
  buttonSecondary: { backgroundColor: colors.card, borderWidth: 1, borderColor: colors.primary },
  buttonDisabled: { opacity: 0.45 },
  buttonPressed: { opacity: 0.8 },
  buttonText: { color: colors.primaryText, fontSize: 16, fontWeight: '600' },
  buttonTextSecondary: { color: colors.primary },
  field: { gap: spacing.xs },
  label: { color: colors.muted, fontSize: 14 },
  input: { backgroundColor: colors.card, borderWidth: 1, borderColor: colors.border, borderRadius: 10,
           paddingHorizontal: spacing.md, paddingVertical: spacing.md, fontSize: 17, color: colors.text },
  inputDisabled: { backgroundColor: colors.background, color: colors.muted },
  notice: { borderRadius: 10, padding: spacing.md },
  row: { flexDirection: 'row', alignItems: 'center', paddingVertical: spacing.sm, gap: spacing.md },
  rowTitle: { fontSize: 16, color: colors.text, fontWeight: '500' },
  rowRight: { fontSize: 16, color: colors.text, fontVariant: ['tabular-nums'] },
  muted: { color: colors.muted, fontSize: 13 },
  h1: { fontSize: 22, fontWeight: '700', color: colors.text },
  h2: { fontSize: 17, fontWeight: '600', color: colors.text },
  big: { fontSize: 28, fontWeight: '700', color: colors.text, fontVariant: ['tabular-nums'] },
  separator: { height: StyleSheet.hairlineWidth, backgroundColor: colors.border },
});
