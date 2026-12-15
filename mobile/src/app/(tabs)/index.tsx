import { useRouter } from 'expo-router';
import { Pressable, RefreshControl, Text, View } from 'react-native';

import { ratesApi } from '@/api/endpoints';
import { Card, ErrorNotice, Loading, Notice, Screen, styles } from '@/components/ui';
import { formatDate, formatDateTime } from '@/lib/format';
import { formatRate } from '@/lib/money';
import { useAsync } from '@/lib/useAsync';

/** FR-04: aktualne kursy kupna/sprzedaży z tabeli C NBP. */
export default function RatesScreen() {
  const router = useRouter();
  const { data, error, loading, reload } = useAsync(() => ratesApi.getRates(), []);

  return (
    <Screen refreshControl={<RefreshControl refreshing={loading && data !== null} onRefresh={reload} />}>
      {data ? (
        <Text style={styles.muted}>
          Tabela {data.tableNo} z {formatDate(data.effectiveDate)} · pobrano {formatDateTime(data.fetchedAt)}
        </Text>
      ) : null}
      {data?.sourceStale ? (
        <Notice kind="warning">Źródło kursów chwilowo niedostępne — pokazujemy ostatnią publikację NBP.</Notice>
      ) : null}
      <ErrorNotice error={error} />
      {loading && !data ? <Loading /> : null}

      {data ? (
        <Card>
          <View style={[styles.row, { paddingVertical: 0 }]}>
            <Text style={[styles.muted, { flex: 1 }]}>Waluta</Text>
            <Text style={[styles.muted, { width: 80, textAlign: 'right' }]}>Kupisz po</Text>
            <Text style={[styles.muted, { width: 90, textAlign: 'right' }]}>Sprzedasz po</Text>
          </View>
          {data.rates.map((rate) => (
            <Pressable key={rate.code} onPress={() => router.push({ pathname: '/rate/[code]', params: { code: rate.code } })}
                       style={({ pressed }) => [styles.row, pressed && { opacity: 0.6 }]}>
              <View style={{ flex: 1 }}>
                <Text style={styles.rowTitle}>{rate.code}</Text>
                <Text style={styles.muted}>{rate.currency}</Text>
              </View>
              <Text style={[styles.rowRight, { width: 80, textAlign: 'right' }]}>{formatRate(rate.ask)}</Text>
              <Text style={[styles.rowRight, { width: 90, textAlign: 'right' }]}>{formatRate(rate.bid)}</Text>
            </Pressable>
          ))}
        </Card>
      ) : null}
      <Text style={styles.muted}>Kursy w PLN za 1 jednostkę waluty. Dotknij waluty, aby zobaczyć wykres i wymienić.</Text>
    </Screen>
  );
}
