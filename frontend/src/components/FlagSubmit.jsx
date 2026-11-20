import { useState } from 'react';
import TerminalPanel from './TerminalPanel';

export default function FlagSubmit({ onSubmit, explore = false }) {
  const [flag, setFlag] = useState('');
  const [pending, setPending] = useState(false);
  const [result, setResult] = useState(null);

  async function submit(event) {
    event.preventDefault();
    if (!flag.trim() || pending) return;
    setPending(true);
    try {
      const data = await onSubmit(flag);
      setResult(data);
      setFlag('');
    } catch (err) {
      setResult({ success: false, message: err.message });
    } finally {
      setPending(false);
    }
  }

  return (
    <TerminalPanel title={explore ? 'EXPLORE BRANCH' : 'SUBMIT FLAG'}>
      <form onSubmit={submit} className="arena-flag-form">
        <label>Flag<input className="field" value={flag} onChange={event => setFlag(event.target.value)}
          disabled={pending} autoComplete="off" spellCheck={false} placeholder="FLAG{…}" /></label>
        <button className="btn" type="submit" disabled={pending || !flag.trim()}>{pending ? 'Verifying…' : 'Submit flag'}</button>
      </form>
      {result && <p role="status" className={result.success ? 'arena-success' : 'error'}>{result.message}{result.first_blood && ' First blood!'}</p>}
    </TerminalPanel>
  );
}
