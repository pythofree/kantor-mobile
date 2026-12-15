import { useRouter } from 'expo-router';
import { Pressable, RefreshControl, Text } from 'react-native';

import { walletApi } from '@/api/endpoints';
import { useAuth } from '@/auth/AuthContext';
import { Button, Card, ErrorNotice, Loading, Row, Screen, styles } from '@/components/ui';
import { formatDateTime } from '@/lib/format';
import { formatMoney } from '@/lib/money';
import { useAsync } from '@/lib/useAsync';

/** FR-06: salda portfela (stan z serwera). */
export default function WalletScreen() {
  const router = useRouter();
  const { logout } = useAuth();
  const { data, error, loading, reload } = useAsync(() => walletApi.getWallet(), []);

  // PLN na górze, pozostałe waluty alfabetycznie
  const balances = [...(data?.balances ?? [])].sort((a, b) =>
    a.currency === 'PLN' ? -1 : b.currency === 'PLN' ? 1 : a.currency.localeCompare(b.currency));

  return (
    <Screen refreshControl={<RefreshControl refreshing={loading && data !== null} onRefresh={reload} />}>
      <ErrorNotice error={error} />
      {loading && !data ? <Loading /> : null}
      {data ? (
        <Card>
          {balances.map((b) => (
            <Pressable key={b.currency} disabled={b.currency === 'PLN'}
                       onPress={() => router.push({ pathname: '/trade', params: { side: 'SELL', code: b.currency } })}>
              <Row left={b.currency} right={formatMoney(b.amount)}
                   sub={b.currency === 'PLN' ? 'złoty polski' : 'dotknij, aby sprzedać'} />
            </Pressable>
          ))}
          <Text style={styles.muted}>Stan na {formatDateTime(data.serverTime)}</Text>
        </Card>
      ) : null}
      <Button title="Zasil konto" onPress={() => router.push('/deposit')} />
      <Button title="Wyloguj" variant="secondary" onPress={logout} />
    </Screen>
  );
}
