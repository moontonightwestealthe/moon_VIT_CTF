import { useState, useEffect, useCallback } from 'react';
import { Link, useParams } from 'react-router-dom';
import { apiClient } from '../api/client';
import TerminalPanel from '../components/TerminalPanel';
import FlagSubmit from '../components/FlagSubmit';
import { useInstances } from '../context/InstancesContext';
import { useProgress } from '../context/ProgressContext';

function Connection({ value }) {
  if (!value) return null;
  return <p className="arena-description">Connection: {/^[a-z]+:\/\//i.test(value) && /^https?:\/\/\S+$/i.test(value)
    ? <a href={value} target="_blank" rel="noreferrer">{value}</a>
    : <code>{value}</code>}</p>;
}

export default function ChallengeDetail() {
  const { id } = useParams();
  const { instances, deploy, restart, stop, refreshInstances } = useInstances();
  const { refreshProgress, firstBloods } = useProgress();
  const instance = instances[id];
  const [detail, setDetail] = useState(null);
  const [loadError, setLoadError] = useState('');
  const [actionError, setActionError] = useState('');
  const [action, setAction] = useState('');
  const [lastResult, setLastResult] = useState('');

  const fetchDetail = useCallback(async (signal) => {
    const result = await apiClient.get('/challenges/' + id + '/api', { signal });
    setDetail(result);
  }, [id]);

  useEffect(() => {
    const controller = new AbortController();
    fetchDetail(controller.signal).catch(err => { if (err.name !== 'AbortError') setLoadError(err.message); });
    return () => controller.abort();
  }, [fetchDetail]);

  async function run(label, operation) {
    setAction(label);
    setActionError('');
    try {
      await operation();
    } catch (err) {
      setActionError(err.message);
    } finally {
      setAction('');
    }
  }

  async function submit(flag, explore) {
    const data = await apiClient.submitFlag('/challenges/' + id + (explore ? '/explore' : '/submit'), flag);
    setLastResult(data.message + (data.first_blood ? ' First blood!' : ''));
    await Promise.allSettled([fetchDetail(), refreshProgress(), refreshInstances()]);
    return data;
  }

  if (loadError) return <main className="arena-page"><Link to="/challenges/">Challenges</Link><p role="alert">{loadError}</p></main>;
  if (!detail || String(detail.challenge.id) !== id) return <p className="arena-page" role="status">Loading challenge…</p>;

  const { challenge, files, images, hints } = detail;
  return (
    <main className="arena-page">
      <Link to="/challenges/">Challenges</Link>
      <TerminalPanel title={challenge.act || 'CHALLENGE'}>
        <h1>{challenge.name}</h1>
        <p className="arena-tags">
          <span>{challenge.category}</span><span>{challenge.points} PTS</span>
          {challenge.difficulty && <span>{challenge.difficulty}</span>}
          {challenge.solved && <span className="arena-success">Solved{firstBloods.includes(challenge.id) && ' · First blood'}</span>}
        </p>
        {challenge.author && <p>Author: {challenge.author}</p>}
        <p className="arena-description">{challenge.description}</p>
        <Connection value={challenge.connection_info} />
        {challenge.max_attempts > 0 && <p>Maximum attempts: {challenge.max_attempts}</p>}
        {images.map(item => <img className="arena-challenge-image" key={item.id} src={item.url} alt={item.original_filename} />)}
        {!!files.length && <ul>{files.map(file => <li key={file.id}><a href={file.download_url} download>{file.original_filename}</a> · {file.size_formatted}</li>)}</ul>}
      </TerminalPanel>
      {challenge.docker_enabled && <TerminalPanel title="CONTAINER INSTANCE">
        {instance ? <>
          <Connection value={instance.connection_info} />
          <p>{instance.status}{instance.expires_at_ms && ' · Expires ' + new Date(instance.expires_at_ms).toLocaleTimeString()}</p>
          <div className="arena-actions">
            <button className="btn btn-ghost" disabled={!!action} onClick={() => run('Restarting instance…', () => restart(id))}>Restart</button>
            <button className="btn btn-ghost" disabled={!!action} onClick={() => run('Stopping instance…', () => stop(id))}>Stop</button>
          </div>
        </> : <button className="btn" disabled={!!action} onClick={() => run('Starting instance…', () => deploy(id))}>Start instance</button>}
      </TerminalPanel>}
      {action && <p role="status">{action}</p>}
      {actionError && <p className="error" role="alert">{actionError}</p>}
      {lastResult && <p className="arena-success" role="status">{lastResult}</p>}
      {(!challenge.solved || challenge.has_branching) && <FlagSubmit key={id + ':' + challenge.solved}
        explore={challenge.solved} onSubmit={flag => submit(flag, challenge.solved)} />}
      {!!hints.length && <TerminalPanel title="HINTS">
        {hints.map(hint => <div className="arena-hint" key={hint.id}>
          <strong>Hint {hint.order} · {hint.cost} points</strong>
          {hint.content ? <p className="arena-description">{hint.content}</p> : <button className="btn btn-ghost" disabled={!!action || !hint.can_unlock}
            onClick={() => run('Unlocking hint…', async () => {
              await apiClient.post('/hints/' + hint.id + '/unlock');
              await Promise.all([fetchDetail(), refreshProgress()]);
            })}>Unlock hint</button>}
          {hint.locked_reason && <p>{hint.locked_reason}</p>}
        </div>)}
      </TerminalPanel>}
      {!!challenge.unlocked_paths.length && <TerminalPanel title="UNLOCKED PATHS">
        <ul>{challenge.unlocked_paths.map(path => <li key={path.id}><Link to={'/challenges/' + path.id}>{path.challenge_name}</Link></li>)}</ul>
      </TerminalPanel>}
      {!!challenge.solvers.length && <TerminalPanel title={'SOLVERS (' + challenge.solver_count + ')'}>
        <ul>{challenge.solvers.map(solver => <li key={solver.name}>{solver.name}</li>)}</ul>
      </TerminalPanel>}
    </main>
  );
}
