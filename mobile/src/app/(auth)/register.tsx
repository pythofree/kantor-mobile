import { useState } from 'react';
import { Text } from 'react-native';

import { useAuth } from '@/auth/AuthContext';
import { Button, ErrorNotice, Field, Notice, Screen, styles } from '@/components/ui';

export default function RegisterScreen() {
  const { register } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [repeat, setRepeat] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  // Walidacja w aplikacji to tylko wygoda — serwer i tak sprawdza dane (422 / 409)
  const localError =
    password.length > 0 && password.length < 8 ? 'Hasło musi mieć co najmniej 8 znaków'
      : repeat.length > 0 && repeat !== password ? 'Hasła nie są takie same'
        : null;

  const onSubmit = async () => {
    setBusy(true);
    setError(null);
    try {
      await register(email.trim(), password);
    } catch (e) {
      setError(e);
      setBusy(false);
    }
  };

  return (
    <Screen>
      <Text style={styles.muted}>Nowe konto ma saldo 0 PLN — zasilisz je symulowanym przelewem.</Text>
      <Field label="E-mail" value={email} onChangeText={setEmail} autoCapitalize="none" autoComplete="email"
             keyboardType="email-address" editable={!busy} />
      <Field label="Hasło (min. 8 znaków)" value={password} onChangeText={setPassword} secureTextEntry
             autoComplete="new-password" editable={!busy} />
      <Field label="Powtórz hasło" value={repeat} onChangeText={setRepeat} secureTextEntry editable={!busy} />
      {localError ? <Notice kind="warning">{localError}</Notice> : null}
      <ErrorNotice error={error} />
      <Button title="Załóż konto" onPress={onSubmit} loading={busy}
              disabled={!email || !password || password !== repeat || localError !== null} />
    </Screen>
  );
}
