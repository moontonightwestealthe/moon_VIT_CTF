import { useCallback, useEffect, useState } from 'react';
import TerminalPanel from '../components/TerminalPanel';
import GlitchLogo from '../components/GlitchLogo';
import { apiClient } from '../api/client';
import { live } from '../api/live';
import { useAuth } from '../context/AuthContext';

function StandingsTable({ rows, userId }) {
  return <div className="arena-table-wrap"><table className="arena-table">
    <thead><tr><th scope="col">Rank</th><th scope="col">Participant</th><th scope="col">Score</th><th scope="col">Solves</th><th scope="col">First bloods</th></tr></thead>
    <tbody>{rows.map(row => <tr key={row.id} className={row.id === userId ? 'arena-own-row' : ''}>
      <td>{row.rank}</td><td>{row.name}{row.id === userId && ' (you)'}{row.affiliation && <small>{row.affiliation}</small>}</td>
      <td>{row.score}</td><td>{row.solves}</td><td>{row.first_bloods}</td>
    </tr>)}</tbody>
  </table></div>;
}

export default function Leaderboard() {
  const { user } = useAuth();
  const [standings, setStandings] = useState(null);
  const [error, setError] = useState('');
  const [view, setView] = useState('top');
  const [updated, setUpdated] = useState(null);

  const load = useCallback(signal => apiClient.get('/scoreboard/api/view', { signal })
    .then(data => { setStandings(data); setError(''); setUpdated(new Date()); })
    .catch(err => { if (err.name !== 'AbortError') setError(err.message); }), []);

  useEffect(() => {
    const controller = new AbortController();
    const refresh = () => load(controller.signal);
    const events = ['scoreboard_update', 'scoreboard_freeze', 'scoreboard_visibility', 'connect'];
    events.forEach(event => live.on(event, refresh));
    refresh();
    const timer = setInterval(refresh, 30000);
    return () => {
      clearInterval(timer);
      events.forEach(event => live.off(event, refresh));
      controller.abort();
    };
  }, [load]);

  const rows = view === 'nearby' ? standings?.nearby : standings?.rows;

  return (
    <main className="arena-page">
      <GlitchLogo text="LIVE" highlight="LEADERBOARD" size="large" />
      <TerminalPanel title="INDIVIDUAL STANDINGS">
        <div className="arena-actions">
          <label>Standings view <select className="field" value={view} onChange={event => setView(event.target.value)}>
            <option value="top">Top 100</option>
            <option value="nearby">Near my rank</option>
          </select></label>
          <button className="btn btn-ghost" onClick={() => load()}>Refresh</button>
          {updated && <small>Updated {updated.toLocaleTimeString()}</small>}
        </div>
        {error && <p className="error" role="alert">{error}</p>}
        {!standings && !error && <p role="status">Loading standings…</p>}
        {standings && <>
          {!standings.visible && <p>Standings are currently hidden.</p>}
          {!standings.started && <p>The event has not started.</p>}
          {standings.frozen_at && <p>Standings frozen since {new Date(standings.frozen_at).toLocaleString()}{user.is_admin && ' · Admins see live scores'}</p>}
          {!!rows.length && <StandingsTable rows={rows} userId={user.id} />}
          {standings.visible && (standings.started || user.is_admin) && !rows.length && <p>No scores in this view.</p>}
        </>}
      </TerminalPanel>
    </main>
  );
}
