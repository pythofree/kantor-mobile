import { Tabs } from 'expo-router/js-tabs';
import { Text, type ColorValue } from 'react-native';

import { colors } from '@/components/theme';

const icon = (glyph: string) => ({ color }: { color: ColorValue }) => (
  <Text style={{ color, fontSize: 20, lineHeight: 22 }}>{glyph}</Text>
);

export default function TabsLayout() {
  return (
    <Tabs screenOptions={{ tabBarActiveTintColor: colors.primary, headerTintColor: colors.text }}>
      <Tabs.Screen name="index" options={{ title: 'Kursy', tabBarIcon: icon('⇅') }} />
      <Tabs.Screen name="wallet" options={{ title: 'Portfel', tabBarIcon: icon('◎') }} />
      <Tabs.Screen name="history" options={{ title: 'Historia', tabBarIcon: icon('☰') }} />
    </Tabs>
  );
}
