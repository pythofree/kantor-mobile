import { Stack } from 'expo-router';

import { colors } from '@/components/theme';

export default function AuthLayout() {
  return (
    <Stack screenOptions={{ headerTintColor: colors.primary, contentStyle: { backgroundColor: colors.background } }}>
      <Stack.Screen name="login" options={{ title: 'Logowanie' }} />
      <Stack.Screen name="register" options={{ title: 'Rejestracja' }} />
    </Stack>
  );
}
