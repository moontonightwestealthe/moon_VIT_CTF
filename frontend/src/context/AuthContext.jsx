import { createContext, useContext, useEffect, useState } from 'react';
import { apiClient, setCsrfToken } from '../api/client';
import { live } from '../api/live';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [session, setSession] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    apiClient.get('/api/session?messages=1', { signal: controller.signal }).then(data => {
      setCsrfToken(data.csrf_token);
      setSession(data);
    }).catch(err => {
      if (err.name !== 'AbortError') setError(err.message);
    });
    return () => controller.abort();
  }, []);

  const user = session?.user;
  const userId = user?.id;
  useEffect(() => {
    if (!userId) return;
    const updateVisibility = ({ visible }) => setSession(previous => ({
      ...previous, event: { ...previous.event, scoreboard_visible: visible },
    }));
    live.on('scoreboard_visibility', updateVisibility);
    live.connect();
    return () => {
      live.off('scoreboard_visibility', updateVisibility);
      live.disconnect();
    };
  }, [userId]);

  function logout() {
    const form = document.createElement('form');
    form.method = 'POST';
    form.action = '/logout';
    const input = document.createElement('input');
    input.type = 'hidden';
    input.name = 'csrf_token';
    input.value = session.csrf_token;
    form.append(input);
    document.body.append(form);
    form.submit();
  }

  return <AuthContext.Provider value={{ session, user, error, logout }}>{children}</AuthContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components -- Keep the existing provider and hook API.
export const useAuth = () => useContext(AuthContext);
