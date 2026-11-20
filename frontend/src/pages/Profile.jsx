import { useAuth } from '../context/AuthContext';
import { useProgress } from '../context/ProgressContext';
import TerminalPanel from '../components/TerminalPanel';
import { Link } from 'react-router-dom';

export default function Profile() {
  const { user } = useAuth();
  const { points, solves, firstBloods, loading, error } = useProgress();
  return (
    <main className="arena-page">
      <h1>{user.full_name || user.username}</h1>
      <TerminalPanel title="OPERATOR PROFILE">
        <dl className="arena-metrics">
          <div><dt>Username</dt><dd>{user.username}</dd></div>
          <div><dt>Email</dt><dd>{user.email}</dd></div>
          <div><dt>Joined</dt><dd>{user.created_at ? new Date(user.created_at + 'Z').toLocaleDateString() : '—'}</dd></div>
          <div><dt>Score</dt><dd>{loading ? '…' : points}</dd></div>
          <div><dt>Solves</dt><dd>{solves.length}</dd></div>
          <div><dt>First bloods</dt><dd>{firstBloods.length}</dd></div>
        </dl>
      </TerminalPanel>
      <TerminalPanel title="SOLVE HISTORY">
        {error && <p className="error" role="alert">{error}</p>}
        {!loading && !error && !solves.length && <p>No challenges solved yet.</p>}
        {!!solves.length && <div className="arena-table-wrap"><table className="arena-table">
          <thead><tr><th scope="col">Challenge</th><th scope="col">Category</th><th scope="col">Points at solve</th><th scope="col">Solved</th></tr></thead>
          <tbody>{solves.map(solve => <tr key={solve.challenge_id}>
            <td><Link to={'/challenges/' + solve.challenge_id}>{solve.challenge_name}</Link>{solve.is_first_blood && ' · First blood'}</td>
            <td>{solve.category}</td><td>{solve.points_earned}</td>
            <td>{new Date(solve.solved_at + 'Z').toLocaleString()}</td>
          </tr>)}</tbody>
        </table></div>}
      </TerminalPanel>
    </main>
  );
}
