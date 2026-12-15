import { useEffect, useState } from 'react';
import { RefreshControl, Text, View } from 'react-native';

import { walletApi } from '@/api/endpoints';
import type { Transaction } from '@/api/types';
import { Button, Card, ErrorNotice, Loading, Screen, styles } from '@/components/ui';
import { colors } from '@/components/theme';
import { formatDateTime } from '@/lib/format';
import { formatMoney, formatRate } from '@/lib/money';
import { useAsync } from '@/lib/useAsync';

const LABEL = { BUY: 'Kupno', SELL: 'Sprzedaż', DEPOSIT: 'Zasilenie konta' } as const;

function TransactionRow({ tx }: { tx: Transaction }) {
  return (
    <View style={{ paddingVertical: 8, gap: 2 }}>
      <View style={{ flexDirection: 'row', justifyContent: 'space-between' }}>
        <Text style={styles.rowTitle}>{LABEL[tx.type]} {tx.type === 'DEPOSIT' ? '' : tx.type === 'BUY' ? tx.targetCurrency : tx.sourceCurrency}</Text>
        <Text style={styles.muted}>{formatDateTime(tx.createdAt)}</Text>
      </View>
      {tx.type === 'DEPOSIT' ? (
        <Text style={[styles.rowRight, { color: colors.success }]}>+{formatMoney(tx.targetAmount)} PLN</Text>
      ) : (
        <>
          <Text style={styles.rowRight}>
            −{formatMoney(tx.sourceAmount)} {tx.sourceCurrency} → +{formatMoney(tx.targetAmount)} {tx.targetCurrency}
          </Text>
          {/* Kurs zapisany przy transakcji — nie zmienia się razem z tabelami NBP (FR-10) */}
          <Text style={styles.muted}>kurs {formatRate(tx.rate)} · tabela {tx.rateTableNo}</Text>
        </>
      )}
    </View>
  );
}

/** FR-10: historia transakcji, od najnowszej, stronicowana. */
export default function HistoryScreen() {
  const first = useAsync(() => walletApi.getTransactions(1), []);
  const [more, setMore] = useState<{ page: number; items: Transaction[]; next: string | null } | null>(null);
  const [loadingMore, setLoadingMore] = useState(false);
  const [moreError, setMoreError] = useState<unknown>(null);

  // Nowa pierwsza strona (np. po powrocie na ekran) → starsze strony ładujemy od nowa, bez duplikatów
  useEffect(() => setMore(null), [first.data]);

  const items = [...(first.data?.results ?? []), ...(more?.items ?? [])];
  const hasNext = more ? more.next !== null : first.data?.next != null;

  const loadMore = async () => {
    const page = (more?.page ?? 1) + 1;
    setLoadingMore(true);
    setMoreError(null);
    try {
      const data = await walletApi.getTransactions(page);
      setMore({ page, items: [...(more?.items ?? []), ...data.results], next: data.next });
    } catch (e) {
      setMoreError(e);
    } finally {
      setLoadingMore(false);
    }
  };

  return (
    <Screen refreshControl={<RefreshControl refreshing={first.loading && first.data !== null} onRefresh={first.reload} />}>
      <ErrorNotice error={first.error} />
      {first.loading && !first.data ? <Loading /> : null}
      {first.data && items.length === 0 ? <Text style={styles.muted}>Brak transakcji. Zacznij od zasilenia konta.</Text> : null}
      {items.length > 0 ? (
        <Card>
          {items.map((tx, i) => (
            <View key={tx.id}>
              {i > 0 ? <View style={styles.separator} /> : null}
              <TransactionRow tx={tx} />
            </View>
          ))}
        </Card>
      ) : null}
      <ErrorNotice error={moreError} />
      {hasNext ? <Button title="Pokaż starsze" variant="secondary" onPress={loadMore} loading={loadingMore} /> : null}
    </Screen>
  );
}
