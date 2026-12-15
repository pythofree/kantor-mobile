import { Stack, useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { Pressable, Text, View } from 'react-native';

import { ratesApi } from '@/api/endpoints';
import { LineChart } from '@/components/LineChart';
import { colors } from '@/components/theme';
import { Button, Card, ErrorNotice, Loading, Screen, styles } from '@/components/ui';
import { formatDate } from '@/lib/format';
import { formatRate } from '@/lib/money';
import { useAsync } from '@/lib/useAsync';

const PERIODS = [7, 30, 90]; // API: maks. 93 dni

/** FR-05: kursy archiwalne (tabela A, kurs średni) jako wykres i lista. */
export default function RateScreen() {
  const { code } = useLocalSearchParams<{ code: string }>();
  const router = useRouter();
  const [days, setDays] = useState(30);
  const { data, error, loading } = useAsync(() => ratesApi.getHistory(code, days), [code, days]);
  const points = data?.points ?? [];
  const last = points[points.length - 1];

  return (
    <Screen>
      <Stack.Screen options={{ title: `${code} — kurs średni NBP` }} />
      <View style={{ flexDirection: 'row', gap: 8 }}>
        {PERIODS.map((p) => (
          <Pressable key={p} onPress={() => setDays(p)}
                     style={[styles.card, { flex: 1, padding: 8, alignItems: 'center' },
                       p === days && { borderColor: colors.primary, borderWidth: 2 }]}>
            <Text style={{ color: p === days ? colors.primary : colors.text, fontWeight: '600' }}>{p} dni</Text>
          </Pressable>
        ))}
      </View>
      <ErrorNotice error={error} />
      {loading && !data ? <Loading /> : null}
      {data ? (
        <Card>
          {last ? (
            <Text style={styles.big}>{formatRate(last.mid)} PLN</Text>
          ) : null}
          {last ? <Text style={styles.muted}>kurs średni z {formatDate(last.effectiveDate)} (tabela A)</Text> : null}
          <LineChart points={points} />
        </Card>
      ) : null}
      <View style={{ flexDirection: 'row', gap: 12 }}>
        <View style={{ flex: 1 }}>
          <Button title={`Kup ${code}`} onPress={() => router.push({ pathname: '/trade', params: { side: 'BUY', code } })} />
        </View>
        <View style={{ flex: 1 }}>
          <Button title={`Sprzedaj ${code}`} variant="secondary"
                  onPress={() => router.push({ pathname: '/trade', params: { side: 'SELL', code } })} />
        </View>
      </View>
      {points.length > 0 ? (
        <Card>
          <Text style={styles.h2}>Notowania</Text>
          {[...points].reverse().map((p) => (
            <View key={p.effectiveDate} style={[styles.row, { paddingVertical: 4 }]}>
              <Text style={[styles.muted, { flex: 1, fontSize: 15 }]}>{formatDate(p.effectiveDate)}</Text>
              <Text style={styles.rowRight}>{formatRate(p.mid)}</Text>
            </View>
          ))}
        </Card>
      ) : null}
    </Screen>
  );
}
