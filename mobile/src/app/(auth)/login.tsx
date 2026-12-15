import { Link } from 'expo-router';
import { useState } from 'react';
import { Text } from 'react-native';

import { ApiError } from '@/api/client';
import { useAuth } from '@/auth/AuthContext';
import { Button, ErrorNotice, Field, Notice, Screen, styles } from '@/components/ui';
import { API_URL } from '@/lib/config';

export default function LoginScreen() {
  const { login } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  const onSubmit = async () => {
    setBusy(true);
    setError(null);
    try {
      await login(email.trim(), password); // po sukcesie AuthContext sam przełączy nawigację
    } catch (e) {
      setError(e);
      setBusy(false);
    }
  };

  const wrongCredentials = error instanceof ApiError && error.status === 401;

  return (
    <Screen>
      <Text style={styles.h1}>KantorMobile</Text>
      <Text style={styles.muted}>Kursy NBP, portfel walutowy i wymiana walut.</Text>
      <Field label="E-mail" value={email} onChangeText={setEmail} autoCapitalize="none" autoComplete="email"
             keyboardType="email-address" editable={!busy} />
      <Field label="Hasło" value={password} onChangeText={setPassword} secureTextEntry autoComplete="password"
             editable={!busy} onSubmitEditing={onSubmit} />
      {wrongCredentials ? <Notice kind="error">Niepoprawny e-mail lub hasło</Notice> : <ErrorNotice error={error} />}
      <Button title="Zaloguj" onPress={onSubmit} loading={busy} disabled={!email || !password} />
      <Link href="/register" style={[styles.muted, { textAlign: 'center', padding: 8 }]}>
        Nie masz konta? Zarejestruj się
      </Link>
      <Text style={[styles.muted, { textAlign: 'center', fontSize: 11 }]}>Serwer: {API_URL}</Text>
    </Screen>
  );
}
