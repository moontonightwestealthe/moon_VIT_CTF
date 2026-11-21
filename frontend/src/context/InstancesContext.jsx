import { createContext, useCallback, useContext, useState, useEffect } from 'react';
import { apiClient } from '../api/client';
import { useAuth } from './AuthContext';

const InstancesContext = createContext(null);

export function InstancesProvider({ children }) {
  const { user } = useAuth();
  const userId = user?.id;
  const [instances, setInstances] = useState({});

  const refreshInstances = useCallback(async (signal) => {
    if (!userId) return;
    const { containers } = await apiClient.get('/container/my-containers', { signal });
    setInstances(Object.fromEntries(containers.map(instance => [instance.challenge_id, instance])));
  }, [userId]);

  useEffect(() => {
    if (!userId) return;
    const controller = new AbortController();
    const poll = () => refreshInstances(controller.signal).catch(() => {});
    poll();
    const timer = setInterval(poll, 15000);
    return () => {
      clearInterval(timer);
      controller.abort();
    };
  }, [refreshInstances, userId]);

  async function start(action, id) {
    const data = await apiClient.post('/container/' + action, { challenge_id: Number(id) });
    if (data.container) setInstances(previous => ({ ...previous, [id]: data.container }));
  }

  async function stop(id) {
    await apiClient.post('/container/stop', { challenge_id: Number(id) });
    setInstances(previous => {
      const next = { ...previous };
      delete next[id];
      return next;
    });
  }

  const value = {
    instances, deploy: id => start('start', id), restart: id => start('revert', id), stop, refreshInstances,
  };
  return <InstancesContext.Provider value={value}>{children}</InstancesContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components -- Keep the existing provider and hook API.
export const useInstances = () => useContext(InstancesContext);
