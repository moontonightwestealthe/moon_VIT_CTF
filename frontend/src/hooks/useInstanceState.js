import { useEffect, useState } from 'react';
import { useInstances } from '../context/InstancesContext';

export function useInstanceState(id) {
  const { instances, deploy, restart, stop, refreshInstances } = useInstances();
  const instance = instances[id];
  const [action, setAction] = useState(null);
  const [actionError, setActionError] = useState('');
  const [countdown, setCountdown] = useState(null);

  const running = instance?.status === 'running';
  const starting = instance?.status === 'starting' || action === 'start' || action === 'restart';
  const error = actionError || instance?.error_message
    || (instance?.status === 'error' ? 'The challenge instance encountered an error.' : '');
  const expiresAt = running ? instance.expires_at_ms : null;
  const status = starting ? 'starting' : error ? 'error' : running ? 'running' : 'stopped';

  useEffect(() => {
    if (!expiresAt) return;
    const controller = new AbortController();

    function tick() {
      const seconds = Math.max(0, Math.ceil((expiresAt - Date.now()) / 1000));
      setCountdown({ expiresAt, seconds });
      if (seconds === 0) {
        clearInterval(timer);
        refreshInstances(controller.signal).catch(() => {});
      }
    }

    const timer = setInterval(tick, 1000);
    const firstTick = setTimeout(tick, 0);
    return () => {
      clearTimeout(firstTick);
      clearInterval(timer);
      controller.abort();
    };
  }, [expiresAt, refreshInstances]);

  async function run(nextAction, operation) {
    if (action || starting) return;
    setAction(nextAction);
    setActionError('');
    try {
      await operation(id);
    } catch (error) {
      setActionError(error.message);
    } finally {
      setAction(null);
    }
  }

  return {
    status,
    action,
    error,
    running,
    connection: instance?.connection_info,
    secondsLeft: countdown && countdown.expiresAt === expiresAt ? countdown.seconds : null,
    start: () => run('start', deploy),
    restart: () => run('restart', restart),
    stop: () => run('stop', stop),
  };
}
