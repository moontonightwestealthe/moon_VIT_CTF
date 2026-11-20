import { createContext, useState, useEffect, useContext, useCallback } from 'react';
import { apiClient } from '../api/client';
import { live } from '../api/live';
import { useAuth } from './AuthContext';

const ProgressContext = createContext(null);

export function ProgressProvider({ children }) {
  const { user } = useAuth();
  const userId = user?.id;
  const [catalog, setCatalog] = useState(null);
  const [progress, setProgress] = useState(null);
  const [error, setError] = useState('');

  const refreshProgress = useCallback(async (signal) => {
    if (!userId) return;
    try {
      const [nextCatalog, nextProgress] = await Promise.all([
        apiClient.get('/challenges/api/catalog', { signal }),
        apiClient.get('/api/profile', { signal }),
      ]);
      setCatalog(nextCatalog);
      setProgress(nextProgress);
      setError('');
    } catch (err) {
      if (err.name !== 'AbortError') setError(err.message);
    }
  }, [userId]);

  useEffect(() => {
    if (!userId) return;
    const controller = new AbortController();
    const refresh = () => refreshProgress(controller.signal);
    refresh();
    live.on('challenge_update', refresh);
    const timer = setInterval(refresh, 30000);
    return () => {
      clearInterval(timer);
      live.off('challenge_update', refresh);
      controller.abort();
    };
  }, [refreshProgress, userId]);

  const solves = progress?.solves ?? [];
  const value = {
    challenges: catalog?.challenges ?? [], status: catalog?.status, actSystem: catalog?.act_system,
    start: catalog?.start, loading: !catalog && !error, error, solves,
    solvedList: solves.map(solve => solve.challenge_id),
    firstBloods: solves.filter(solve => solve.is_first_blood).map(solve => solve.challenge_id),
    points: progress?.total_score ?? 0, refreshProgress,
  };
  return <ProgressContext.Provider value={value}>{children}</ProgressContext.Provider>;
}

export const useProgress = () => useContext(ProgressContext);
