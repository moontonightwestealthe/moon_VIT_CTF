import { NavLink, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { useProgress } from '../context/ProgressContext';
import Notifications from './Notifications';

export default function NavBar() {
  const { user, session, logout } = useAuth();
  const { points } = useProgress();
  const { pathname } = useLocation();

  if (!user || pathname === '/' || pathname === '/login') return null;

  return (
    <header className="arena-nav mono">
      <NavLink to="/" className="arena-brand" aria-label="CyberArena home">
        {session.event.logo && <img src={session.event.logo} alt="" />}
        CYBER<span>ARENA</span>
      </NavLink>
      <nav aria-label="Main navigation">
        <NavLink to="/challenges/">Challenges</NavLink>
        {(session.event.scoreboard_visible || user.is_admin) && <NavLink to="/scoreboard/">Leaderboard</NavLink>}
        <NavLink to="/profile">{user.username}</NavLink>
        <a href="/about">Guide</a>
        {user.is_admin && <a href="/admin/">Admin</a>}
        <Notifications />
        <span className="arena-points">{points} PTS</span>
        <button className="arena-exit" onClick={logout}>Sign out</button>
      </nav>
    </header>
  );
}
