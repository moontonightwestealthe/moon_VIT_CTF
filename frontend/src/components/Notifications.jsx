import { useCallback, useEffect, useRef, useState } from 'react';
import { Bell } from 'lucide-react';
import { apiClient } from '../api/client';
import { live } from '../api/live';
import { Banner } from './ui/Banner';

const relativeTime = new Intl.RelativeTimeFormat('en', { numeric: 'auto' });
const timeUnits = [
  ['year', 365 * 86400], ['month', 30 * 86400], ['day', 86400],
  ['hour', 3600], ['minute', 60], ['second', 1],
];

function notificationDate(value) {
  if (!value) return null;
  // The API stores UTC and may omit the time zone suffix.
  const date = new Date(/[zZ]$|[+-]\d{2}:?\d{2}$/.test(value) ? value : value + 'Z');
  return Number.isNaN(date.getTime()) ? null : date;
}

function formatTime(date, now) {
  const seconds = Math.trunc((date.getTime() - now) / 1000);
  const [unit, size] = timeUnits.find(([, size]) => Math.abs(seconds) >= size) ?? ['second', 1];
  return relativeTime.format(Math.trunc(seconds / size), unit);
}

export default function Notifications({ trigger }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const loads = useRef(null);
  const marking = useRef(new Set());
  const open = trigger['aria-expanded'];
  const id = trigger['aria-controls'];

  const load = useCallback(() => {
    const requests = loads.current;
    if (!requests) return;
    requests.pending?.abort();
    const controller = new AbortController();
    requests.pending = controller;

    return apiClient.get('/api/notifications', { signal: controller.signal })
      .then(result => {
        if (controller.signal.aborted) return;
        const notifications = result.notifications
          .map(item => ({ ...item, date: notificationDate(item.created_at) }))
          .sort((a, b) => (b.date?.getTime() ?? 0) - (a.date?.getTime() ?? 0) || b.id - a.id);
        setData({ ...result, notifications, loadedAt: Date.now() });
        setError('');
      })
      .catch(err => {
        if (!controller.signal.aborted) setError(err.message);
      });
  }, []);

  useEffect(() => {
    const requests = {};
    loads.current = requests;
    const notify = (notification) => {
      load();
      if (notification.play_sound) new Audio('/static/sounds/notification.mp3').play().catch(() => {});
    };
    load();
    live.on('notification', notify);
    live.on('notification_deleted', load);
    live.on('connect', load);
    return () => {
      live.off('notification', notify);
      live.off('notification_deleted', load);
      live.off('connect', load);
      loads.current = null;
      requests.pending?.abort();
    };
  }, [load]);

  async function markRead(event, notificationId) {
    if (marking.current.has(notificationId)) return;
    const button = event.currentTarget;
    marking.current.add(notificationId);
    try {
      await apiClient.post('/api/notifications/' + notificationId + '/read');
      if (document.activeElement === button) button.closest('article')?.focus();
      await load();
    } catch (err) {
      if (loads.current) setError(err.message);
    } finally {
      marking.current.delete(notificationId);
    }
  }

  const unread = data?.unread ?? 0;

  return (
    <div className="ca-header-anchor ca-header-notifications">
      <button
        {...trigger}
        className="ca-header-control ca-header-icon"
        type="button"
        aria-label={'Notifications, ' + unread + ' unread'}
        aria-haspopup="dialog"
        onClick={event => {
          trigger.onClick(event);
          if (!open) load();
        }}
      >
        <Bell size={16} aria-hidden="true" />
        {unread > 0 && <span className="ca-header-unread" aria-hidden="true">{unread}</span>}
      </button>
      <span role="status" className="sr-only">
        {data && (unread + ' unread ' + (unread === 1 ? 'notification' : 'notifications'))}
      </span>
      <div
        id={id}
        className="ca-header-panel ca-header-notification-panel"
        role="dialog"
        aria-labelledby={id + '-heading'}
        hidden={!open}
      >
        <h2 id={id + '-heading'} tabIndex={-1} data-header-focus>Notifications</h2>
        {error && <Banner tone="danger">{error}</Banner>}
        {!data && !error && <p role="status">Loading announcements…</p>}
        {data?.notifications.length === 0 && <p>No announcements yet.</p>}
        {data?.notifications.length > 0 && (
          <ul className="ca-header-notification-list">
            {data.notifications.map(({ id, title, body, date, read }) => (
              <li key={id}>
                <article tabIndex={-1}>
                  <h3>{title}</h3>
                  <p>{body}</p>
                  {date && <time dateTime={date.toISOString()}>{formatTime(date, data.loadedAt)}</time>}
                  {!read && (
                    <button type="button" onClick={event => markRead(event, id)}>Mark read</button>
                  )}
                </article>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
