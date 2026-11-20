import { useEffect, useState } from 'react';
import { apiClient } from '../api/client';
import { live } from '../api/live';

export default function Notifications() {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  const load = (signal) => apiClient.get('/api/notifications', { signal })
    .then(result => { setData(result); setError(''); })
    .catch(err => { if (err.name !== 'AbortError') setError(err.message); });

  useEffect(() => {
    const controller = new AbortController();
    const update = () => load(controller.signal);
    const notify = (notification) => {
      update();
      if (notification.play_sound) new Audio('/static/sounds/notification.mp3').play().catch(() => {});
    };
    update();
    live.on('notification', notify);
    live.on('notification_deleted', update);
    live.on('connect', update);
    return () => {
      live.off('notification', notify);
      live.off('notification_deleted', update);
      live.off('connect', update);
      controller.abort();
    };
  }, []);

  async function markRead(id) {
    try {
      await apiClient.post('/api/notifications/' + id + '/read');
      await load();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <details className="arena-notifications" onToggle={event => { if (event.currentTarget.open) load(); }}>
      <summary>Notifications{data?.unread ? ' (' + data.unread + ')' : ''}</summary>
      <div className="arena-notification-panel">
        {error && <p role="alert" className="error">{error}</p>}
        {data?.notifications.length === 0 && <p>No announcements yet.</p>}
        {data?.notifications.map(notification => <article key={notification.id}>
          <strong>{notification.title}</strong>
          <p>{notification.body}</p>
          {!notification.read && <button className="btn btn-ghost" onClick={() => markRead(notification.id)}>Mark read</button>}
        </article>)}
      </div>
    </details>
  );
}
