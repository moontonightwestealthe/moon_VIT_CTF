import { useState } from 'react';
import { Banner, Button, Card, ConfirmDialog } from './ui';

export default function HintsCard({ hints, isAdmin, onUnlock }) {
  const [selectedHint, setSelectedHint] = useState(null);
  const [pendingHint, setPendingHint] = useState(null);
  const [error, setError] = useState('');

  async function unlock() {
    const id = selectedHint.id;
    setSelectedHint(null);
    setPendingHint(id);
    setError('');
    try {
      await onUnlock(id);
    } catch (error) {
      setError(error.message);
    } finally {
      setPendingHint(null);
    }
  }

  return (
    <Card title="Hints">
      <ul className="challenge-rows">
        {hints.map(hint => {
          const unlocked = isAdmin || hint.unlocked;
          const pending = pendingHint === hint.id;
          return (
            <li className="challenge-hint" key={hint.id}>
              <div className="challenge-row">
                <div>
                  <strong>Hint {hint.order}</strong>
                  <div className="challenge-muted">Costs {hint.cost} pts</div>
                </div>
                {!unlocked && (
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={!hint.can_unlock || Boolean(hint.locked_reason) || pendingHint != null}
                    onClick={() => setSelectedHint(hint)}
                  >
                    {pending ? 'Unlocking…' : 'Unlock'}<span className="sr-only"> Hint {hint.order}</span>
                  </Button>
                )}
              </div>
              <div className="challenge-hint-content" aria-live="polite">
                {unlocked && <p>{hint.content}</p>}
              </div>
              {!unlocked && hint.locked_reason && (
                <p className="challenge-muted">{hint.locked_reason}</p>
              )}
            </li>
          );
        })}
      </ul>
      {error && <Banner tone="danger" className="challenge-hint-error">{error}</Banner>}
      {selectedHint && (
        <ConfirmDialog
          open
          title={`Unlock Hint ${selectedHint.order} for ${selectedHint.cost} points?`}
          confirmLabel="Unlock"
          onConfirm={unlock}
          onCancel={() => setSelectedHint(null)}
        />
      )}
    </Card>
  );
}
