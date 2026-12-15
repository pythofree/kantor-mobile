import { Stack, useLocalSearchParams, useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { Text, View } from 'react-native';

import { ratesApi, walletApi } from '@/api/endpoints';
import type { Side } from '@/api/types';
import { OperationStatus } from '@/components/OperationStatus';
import { Button, Card, ErrorNotice, Field, Loading, Notice, Screen, styles } from '@/components/ui';
import { formatDate } from '@/lib/format';
import { compareMoney, formatMoney, formatRate, isValidAmount, multiplyMoney, normalizeAmountInput } from '@/lib/money';
import { useAsync } from '@/lib/useAsync';
import { useOperation } from '@/trade/useOperation';

/** FR-07 / FR-08: kupno i sprzedaż. Wycena w aplikacji to podgląd — kwotę ustala serwer. */
export default function TradeScreen() {
  const params = useLocalSearchParams<{ side: Side; code: string }>();
  const router = useRouter();
  const [side, setSide] = useState<Side>(params.side === 'SELL' ? 'SELL' : 'BUY');
  const code = params.code;
  const [amountText, setAmountText] = useState('');
  const [rateChange, setRateChange] = useState<{ old: string; new: string } | null>(null);
  const op = useOperation();

  const rates = useAsync(() => ratesApi.getRates(), []);
  const wallet = useAsync(() => walletApi.getWallet(), []);

  const rate = rates.data?.rates.find((r) => r.code === code);
  const unitRate = rate ? (side === 'BUY' ? rate.ask : rate.bid) : null;
  const amount = normalizeAmountInput(amountText);
  const valid = isValidAmount(amount) && compareMoney(amount, '0') > 0;
  const pln = valid && unitRate ? multiplyMoney(amount, unitRate) : null;

  const balanceOf = (c: string) => wallet.data?.balances.find((b) => b.currency === c)?.amount ?? '0.00';
  const [spendCurrency, spendAmount] = side === 'BUY' ? ['PLN', pln] : [code, valid ? amount : null];
  const insufficient = spendAmount !== null && compareMoney(spendAmount, balanceOf(spendCurrency)) > 0;

  // S16: serwer odrzucił wycenę, bo jest nowa tabela NBP → pobieramy nowe kursy i prosimy o ponowne potwierdzenie
  useEffect(() => {
    if (op.state.status === 'REJECTED' && op.state.error.code === 'RATE_CHANGED' && unitRate) {
      const details = op.state.error.details as { rate?: string };
      setRateChange({ old: unitRate, new: details.rate ?? '?' });
      op.reset();
      rates.reload();
    }
  }, [op.state]);

  const onConfirm = () => {
    if (!rates.data || !valid) return;
    setRateChange(null);
    // Treść żądania zamrożona w chwili potwierdzenia — ponowienia wyślą dokładnie to samo
    const request = { side, currency: code, amount, rateTableNo: rates.data.tableNo };
    op.submit((key) => walletApi.trade(request, key));
  };

  const editable = op.state.status === 'DRAFT';
  const verb = side === 'BUY' ? 'Kup' : 'Sprzedaj';

  return (
    <Screen>
      <Stack.Screen options={{ title: `${side === 'BUY' ? 'Kupno' : 'Sprzedaż'} ${code}` }} />
      {editable ? (
        <View style={{ flexDirection: 'row', gap: 12 }}>
          {(['BUY', 'SELL'] as const).map((s) => (
            <View key={s} style={{ flex: 1 }}>
              <Button title={s === 'BUY' ? 'Kupno' : 'Sprzedaż'} variant={s === side ? 'primary' : 'secondary'}
                      onPress={() => setSide(s)} />
            </View>
          ))}
        </View>
      ) : null}

      <ErrorNotice error={rates.error} />
      {rates.loading && !rates.data ? <Loading /> : null}
      {rates.data && !rate ? <Notice kind="error">Waluta {code} nie jest notowana w tabeli C.</Notice> : null}

      {rate && unitRate ? (
        <Card>
          <Text style={styles.muted}>
            {side === 'BUY' ? 'Kurs sprzedaży NBP (ask)' : 'Kurs kupna NBP (bid)'} · tabela {rates.data?.tableNo} z{' '}
            {formatDate(rates.data!.effectiveDate)}
          </Text>
          <Text style={styles.big}>1 {code} = {formatRate(unitRate)} PLN</Text>
          {rates.data?.sourceStale ? (
            <Notice kind="warning">Źródło kursów chwilowo niedostępne — serwer może odrzucić transakcję.</Notice>
          ) : null}
        </Card>
      ) : null}

      {rateChange ? (
        <Notice kind="warning">
          Kurs się zmienił: było {formatRate(rateChange.old)}, jest {formatRate(rateChange.new)}. Sprawdź wycenę i potwierdź
          ponownie.
        </Notice>
      ) : null}

      <Field label={`Kwota w ${code}`} value={amountText} onChangeText={setAmountText} keyboardType="decimal-pad"
             placeholder="np. 100,00" editable={editable} />
      {amountText && !valid ? <Notice kind="warning">Podaj kwotę większą od zera, maks. 2 miejsca po przecinku.</Notice> : null}

      {pln ? (
        <Card>
          <Text style={styles.muted}>{side === 'BUY' ? 'Zapłacisz' : 'Otrzymasz'} (wycena orientacyjna)</Text>
          <Text style={styles.big}>{formatMoney(pln)} PLN</Text>
          <Text style={styles.muted}>
            Dostępne: {formatMoney(balanceOf(spendCurrency))} {spendCurrency}
          </Text>
        </Card>
      ) : null}
      {insufficient && editable ? (
        <Notice kind="warning">Niewystarczające saldo {spendCurrency} — serwer odrzuci tę operację.</Notice>
      ) : null}

      {editable ? (
        <Button title={pln ? `${verb} za ${formatMoney(pln)} PLN` : verb} onPress={onConfirm}
                disabled={!valid || !rate || insufficient} />
      ) : null}

      <OperationStatus
        state={op.state}
        onCheck={op.check}
        onReset={op.reset}
        onDone={() => router.back()}
      />
    </Screen>
  );
}
