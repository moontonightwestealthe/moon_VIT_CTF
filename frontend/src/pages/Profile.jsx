import { useEffect } from 'react';
import { Flag, Info } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Avatar, Banner, Button, Card, Chip, EmptyState } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { useProgress } from '../context/ProgressContext';
import { getCategoryIcon } from '../lib/categories';
import './Profile.css';

function ProfileTime({ value, showTime = false }) {
  if (!value) return '—';

  // The API returns timestamps in UTC, usually without a timezone suffix.
  const timestamp = /(?:Z|[+-]\d{2}:\d{2})$/i.test(value) ? value : value + 'Z';
  const date = new Date(timestamp);
  if (Number.isNaN(date.getTime())) return '—';

  return <time dateTime={date.toISOString()}>{showTime ? date.toLocaleString() : date.toLocaleDateString()}</time>;
}

export default function Profile() {
  const { user } = useAuth();
  const { points, solves, firstBloods, rank, loading, error } = useProgress();
  const displayName = user.display_name || user.full_name || user.username;
  const stats = [
    ['Score', loading ? '…' : points],
    ['Solves', loading ? '…' : solves.length],
    ['First bloods', loading ? '…' : firstBloods.length],
    ['Rank', rank == null ? '—' : '#' + rank],
  ];

  useEffect(() => {
    document.title = 'CyberArena | Profile';
  }, []);

  return (
    <main className="ca-profile">
      <Card as="header" className="ca-profile-header">
        <Avatar name={displayName} initials={user.initials} className="ca-profile-avatar" />
        <div className="ca-profile-identity">
          <h1>{displayName}</h1>
          <div className="ca-profile-chips">
            {user.reg_no && <Chip>{user.reg_no}</Chip>}
            <Chip tone={user.is_admin ? 'amber' : 'neutral'}>{user.is_admin ? 'Admin' : 'Participant'}</Chip>
          </div>
          <div>{user.email}</div>
          <div>Joined <ProfileTime value={user.created_at} /></div>
        </div>
      </Card>

      {user.is_admin ? (
        <Banner icon={Info}>Admins don’t earn points or appear in the rankings.</Banner>
      ) : (
        <dl className="ca-profile-stats" aria-label="Profile statistics" aria-busy={loading}>
          {stats.map(([label, value]) => (
            <Card as="div" key={label}>
              <dt>{label}</dt>
              <dd>{value}</dd>
            </Card>
          ))}
        </dl>
      )}

      <Card title="Solve history" className="ca-profile-history">
        {error && <Banner tone="danger">{error}</Banner>}
        {loading && <Banner>Loading solve history…</Banner>}
        {!loading && !error && solves.length === 0 && (
          <EmptyState
            icon={Flag}
            title="No challenges solved yet."
            actions={<Button to="/challenges/">Browse challenges</Button>}
          />
        )}
        {solves.length > 0 && (
          <table>
            <caption className="sr-only">Solve history</caption>
            <thead>
              <tr>
                <th scope="col">Challenge</th>
                <th scope="col">Category</th>
                <th scope="col">Points at solve</th>
                <th scope="col">Solved</th>
              </tr>
            </thead>
            <tbody>
              {solves.map((solve) => (
                <tr key={solve.challenge_id}>
                  <th scope="row">
                    <div className="ca-profile-challenge">
                      <Link className="ca-link" to={'/challenges/' + solve.challenge_id}>{solve.challenge_name}</Link>
                      {solve.is_first_blood && <Chip tone="amber">First blood</Chip>}
                    </div>
                  </th>
                  <td><Chip tone="info" icon={getCategoryIcon(solve.category)}>{solve.category || 'Other'}</Chip></td>
                  <td>{solve.points_earned}</td>
                  <td><ProfileTime value={solve.solved_at} showTime /></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </main>
  );
}
