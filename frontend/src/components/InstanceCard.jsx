import { useState } from 'react';
import { Check, Copy, Play } from 'lucide-react';
import { Button, Card, Chip } from './ui';
import { useInstanceState } from '../hooks/useInstanceState';

const statusLabels = {
  stopped: { label: 'Stopped', tone: 'neutral' },
  starting: { label: 'Starting', tone: 'amber' },
  running: { label: 'Running', tone: 'success' },
  error: { label: 'Error', tone: 'danger' },
};

function InstanceConnection({ connection }) {
  const [copyStatus, setCopyStatus] = useState('');
  const copied = copyStatus === 'copied';
  const isLink = /^https?:\/\/\S+$/i.test(connection);

  async function copy() {
    try {
      await navigator.clipboard.writeText(connection);
      setCopyStatus('copied');
    } catch {
      setCopyStatus('error');
    }
  }

  return (
    <div>
      <div className="challenge-instance-connection">
        <code className="challenge-connection">
          {isLink ? <a href={connection} rel="noreferrer" target="_blank">{connection}</a> : connection}
        </code>
        <Button variant="icon" size="sm" aria-label="Copy connection details" onClick={copy}>
          {copied ? <Check size={16} aria-hidden="true" /> : <Copy size={16} aria-hidden="true" />}
        </Button>
        <span role="status" className="challenge-muted">{copied && 'Copied'}</span>
      </div>
      {copyStatus === 'error' && (
        <p className="challenge-danger" role="alert">Could not copy the connection details.</p>
      )}
    </div>
  );
}

function formatCountdown(seconds) {
  const minutes = String(Math.floor(seconds / 60)).padStart(2, '0');
  return `${minutes}:${String(seconds % 60).padStart(2, '0')}`;
}

export default function InstanceCard({ challengeId }) {
  const { status, action, error, running, connection, secondsLeft, start, restart, stop } = useInstanceState(challengeId);
  const { label, tone } = statusLabels[status];
  const starting = status === 'starting';
  const busy = starting || Boolean(action);

  return (
    <Card>
      <header className="ca-card-header challenge-instance-header">
        <h2 className="ca-card-title">Challenge instance</h2>
        <Chip className="challenge-instance-status" tone={tone} role="status">{label}</Chip>
        <p className="challenge-muted">Start your own copy of the challenge. It's private to you.</p>
      </header>
      <div className="challenge-instance-well">
        {running ? (
          <>
            <div>
              {connection && <InstanceConnection key={connection} connection={connection} />}
              {secondsLeft != null && (
                <p className="challenge-expiry challenge-muted" role="timer">
                  Expires in {formatCountdown(secondsLeft)}
                </p>
              )}
            </div>
            <div className="challenge-instance-actions">
              <Button variant="outline" onClick={restart} disabled={busy}>
                {action === 'restart' ? 'Restarting…' : 'Restart'}
              </Button>
              <Button variant="outline" onClick={stop} disabled={busy}>
                {action === 'stop' ? 'Stopping…' : 'Stop'}
              </Button>
            </div>
          </>
        ) : (
          <>
            <code className="challenge-muted">Connection details appear once the instance is running</code>
            <Button onClick={start} disabled={busy}>
              <Play size={16} aria-hidden="true" fill="currentColor" />
              {starting ? 'Starting…' : 'Start instance'}
            </Button>
          </>
        )}
      </div>
      {error && <p className="challenge-instance-error challenge-danger" role="alert">{error}</p>}
    </Card>
  );
}
