import { Text, View } from 'react-native';

import type { TradeResult } from '@/api/types';
import { formatDateTime } from '@/lib/format';
import { formatMoney, formatRate } from '@/lib/money';
import type { OperationState } from '@/trade/useOperation';

import { Button, Card, describeError, Loading, Notice, styles } from './ui';

const TYPE_LABEL = { BUY: 'Kupno', SELL: 'Sprzedaż', DEPOSIT: 'Zasilenie konta' } as const;

function ResultSummary({ result }: { result: TradeResult }) {
  const tx = result.transaction;
  return (
    <Card>
      <Text style={styles.h2}>{TYPE_LABEL[tx.type]} — zrealizowane</Text>
      {tx.type === 'DEPOSIT' ? (
        <Text style={styles.rowTitle}>+{formatMoney(tx.targetAmount)} PLN</Text>
      ) : (
        <>
          <Text style={styles.rowTitle}>
            −{formatMoney(tx.sourceAmount)} {tx.sourceCurrency} → +{formatMoney(tx.targetAmount)} {tx.targetCurrency}
          </Text>
          <Text style={styles.muted}>Kurs {formatRate(tx.rate)} (tabela {tx.rateTableNo})</Text>
        </>
      )}
      <Text style={styles.muted}>{formatDateTime(tx.createdAt)}</Text>
      <Text style={[styles.h2, { marginTop: 8 }]}>Salda po operacji</Text>
      {result.balances.map((b) => (
        <Text key={b.currency} style={styles.rowRight}>
          {formatMoney(b.amount)} {b.currency}
        </Text>
      ))}
    </Card>
  );
}

/** Wspólny widok stanu operacji dla kupna/sprzedaży i zasilenia konta. Sukces tylko po 2xx (NFR-02). */
export function OperationStatus({ state, onCheck, onDone, onReset }: {
  state: OperationState;
  onCheck: () => void;
  onDone: () => void;
  onReset: () => void;
}) {
  switch (state.status) {
    case 'DRAFT':
      return null;
    case 'SENDING':
    case 'CHECKING':
      return (
        <View>
          <Loading />
          <Notice kind="info">
            {state.status === 'SENDING' ? 'Czekamy na potwierdzenie serwera…' : 'Sprawdzamy wynik operacji na serwerze…'}
          </Notice>
        </View>
      );
    case 'CONFIRMED':
      return (
        <View style={{ gap: 12 }}>
          <ResultSummary result={state.result} />
          <Button title="Gotowe" onPress={onDone} />
        </View>
      );
    case 'REJECTED':
      return (
        <View style={{ gap: 12 }}>
          <Notice kind="error">Operacja odrzucona: {describeError(state.error)}</Notice>
          <Button title="Popraw i spróbuj ponownie" variant="secondary" onPress={onReset} />
        </View>
      );
    case 'UNKNOWN':
      return (
        <View style={{ gap: 12 }}>
          <Notice kind="warning">
            Status nieznany — nie otrzymaliśmy potwierdzenia ({state.reason}). Operacja mogła zostać wykonana.
            Nie powtarzaj jej — sprawdź wynik, gdy połączenie wróci.
          </Notice>
          <Button title="Sprawdź status" onPress={onCheck} />
        </View>
      );
  }
}
