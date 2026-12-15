import { useRouter } from 'expo-router';
import { useState } from 'react';
import { Text, View } from 'react-native';

import { walletApi } from '@/api/endpoints';
import { OperationStatus } from '@/components/OperationStatus';
import { Button, Field, Notice, Screen, styles } from '@/components/ui';
import { compareMoney, formatMoney, isValidAmount, normalizeAmountInput } from '@/lib/money';
import { useOperation } from '@/trade/useOperation';

const QUICK = ['100', '500', '1000', '5000'];

/** FR-03: zasilenie konta symulowanym przelewem wirtualnym (1–100 000 PLN). */
export default function DepositScreen() {
  const router = useRouter();
  const [amountText, setAmountText] = useState('');
  const op = useOperation();

  const amount = normalizeAmountInput(amountText);
  const valid = isValidAmount(amount) && compareMoney(amount, '1') >= 0 && compareMoney(amount, '100000') <= 0;
  const editable = op.state.status === 'DRAFT';

  const onConfirm = () => {
    if (!valid) return;
    const frozen = amount; // treść żądania ustalona w chwili potwierdzenia
    op.submit((key) => walletApi.deposit(frozen, key));
  };

  return (
    <Screen>
      <Text style={styles.muted}>
        Symulowany przelew na konto w PLN. Środki pojawią się dopiero po potwierdzeniu przez serwer.
      </Text>
      <Field label="Kwota w PLN (1 – 100 000)" value={amountText} onChangeText={setAmountText} keyboardType="decimal-pad"
             placeholder="np. 1000" editable={editable} />
      {editable ? (
        <View style={{ flexDirection: 'row', gap: 8 }}>
          {QUICK.map((q) => (
            <View key={q} style={{ flex: 1 }}>
              <Button title={formatMoney(q)} variant="secondary" onPress={() => setAmountText(q)} />
            </View>
          ))}
        </View>
      ) : null}
      {amountText && !valid ? <Notice kind="warning">Kwota musi wynosić od 1 do 100 000 PLN.</Notice> : null}
      {editable ? (
        <Button title={valid ? `Zasil konto kwotą ${formatMoney(amount)} PLN` : 'Zasil konto'} onPress={onConfirm}
                disabled={!valid} />
      ) : null}
      <OperationStatus state={op.state} onCheck={op.check} onReset={op.reset} onDone={() => router.back()} />
    </Screen>
  );
}
