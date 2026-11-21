import { useId, useState } from 'react';
import { Banner, Button, Card } from './ui';

export default function FlagSubmit({ challenge, isAdmin, explore, onSubmit }) {
  const inputId = useId();
  const helpId = useId();
  const [flag, setFlag] = useState('');
  const [pending, setPending] = useState(false);
  const [result, setResult] = useState(null);
  const [attemptsRemaining, setAttemptsRemaining] = useState(challenge.max_attempts);
  const title = isAdmin ? 'Test a flag (not scored)' : explore ? 'Explore another path' : 'Submit your flag';
  const hasAttemptLimit = !isAdmin && !explore && challenge.max_attempts > 0;

  async function submit(event) {
    event.preventDefault();
    if (!flag.trim() || pending) return;
    setPending(true);
    try {
      const data = await onSubmit(flag);
      setResult(data);
      if (data.attempts_remaining != null) setAttemptsRemaining(data.attempts_remaining);
      if (data.success) setFlag('');
    } catch (error) {
      setResult({ success: false, message: error.message });
    } finally {
      setPending(false);
    }
  }

  return (
    <Card title={title}>
      <form className="challenge-flag-form" onSubmit={submit}>
        <label htmlFor={inputId}>Flag</label>
        <div className="challenge-flag-controls">
          <input
            id={inputId}
            className="ca-control challenge-flag-input"
            name="flag"
            aria-describedby={helpId}
            value={flag}
            onChange={event => setFlag(event.target.value)}
            readOnly={pending}
            required
            autoComplete="off"
            autoCapitalize="off"
            spellCheck={false}
            placeholder={`${challenge.flag_prefix || 'flag'}{...}`}
          />
          <Button variant="primary" type="submit" disabled={pending}>
            {pending ? 'Checking…' : 'Submit flag'}
          </Button>
        </div>
        <p className="challenge-muted" id={helpId}>
          {challenge.flag_case_sensitive === false
            ? 'Flags are not case-sensitive.'
            : "Flags are case-sensitive. Wrong answers don't cost points."}
          {hasAttemptLimit && ` · ${attemptsRemaining} attempts left`}
        </p>
      </form>
      <div className="challenge-flag-result" aria-live="polite" aria-atomic="true">
        {result && (
          <Banner tone={result.success ? 'neutral' : 'danger'} role="none">
            {result.message}{result.first_blood && ' First blood!'}
          </Banner>
        )}
      </div>
    </Card>
  );
}
