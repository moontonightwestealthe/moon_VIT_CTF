import { useEffect, useId, useState } from 'react';
import { Menu, ShieldCheck } from 'lucide-react';
import { Link, matchPath, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { useProgress } from '../context/ProgressContext';
import Notifications from './Notifications';
import UserMenu from './UserMenu';
import './AppHeader.css';

export default function NavBar() {
  const { user, session, logout } = useAuth();
  const { points } = useProgress();
  const location = useLocation();
  const id = useId();
  const [panel, setPanel] = useState(null);
  const openPanel = panel?.location === location ? panel : null;

  useEffect(() => {
    if (!openPanel) return;
    const { id, trigger } = openPanel;
    const popup = document.getElementById(id);
    popup?.querySelector('[data-header-focus]')?.focus();

    function dismiss() {
      setPanel(null);
      trigger.focus();
    }

    function onClick(event) {
      if (trigger.contains(event.target) || popup?.contains(event.target)) return;
      if (event.target.closest?.('[data-header-trigger]')) return;
      dismiss();
    }

    function onKeyDown(event) {
      if (event.key === 'Escape' && !event.defaultPrevented) {
        event.preventDefault();
        dismiss();
      }
    }

    document.addEventListener('click', onClick);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('click', onClick);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, [openPanel]);

  function triggerProps(id) {
    return {
      'aria-controls': id,
      'aria-expanded': openPanel?.id === id,
      'data-header-trigger': '',
      onClick(event) {
        setPanel(openPanel?.id === id ? null : { id, trigger: event.currentTarget, location });
      },
    };
  }

  const pathname = location.pathname.replace(/\/+$/, '') || '/';
  if (!user || pathname === '/' || pathname === '/login') return null;

  const eventLogo = session?.event?.logo;
  const isAdminPage = pathname === '/admin' || pathname.startsWith('/admin/');
  const navigationId = id + '-nav';
  const closeNavigation = () => setPanel(null);
  const currentPage = path => matchPath({ path, end: false }, pathname) ? 'page' : undefined;

  return (
    <header className="ca-header">
      <div className="ca-header-inner">
        <Link to="/" className="ca-header-brand" aria-label="CyberArena home">
          {eventLogo
            ? <img src={eventLogo} alt="" />
            : <ShieldCheck size={24} aria-hidden="true" />}
          <span>Cyber<span>Arena</span></span>
        </Link>
        <button
          {...triggerProps(navigationId)}
          className="ca-header-control ca-header-icon ca-header-hamburger"
          type="button"
          aria-label="Main navigation"
        >
          <Menu size={20} aria-hidden="true" />
        </button>
        <nav
          id={navigationId}
          className="ca-header-links"
          aria-label="Main navigation"
          data-open={openPanel?.id === navigationId || undefined}
        >
          <Link to="/challenges/" aria-current={currentPage('/challenges')} onClick={closeNavigation} data-header-focus>
            Challenges
          </Link>
          {(session?.event?.scoreboard_visible || user.is_admin) && (
            <Link to="/scoreboard/" aria-current={currentPage('/scoreboard')} onClick={closeNavigation}>
              Leaderboard
            </Link>
          )}
          <Link to="/guide" aria-current={currentPage('/guide')} onClick={closeNavigation}>Guide</Link>
          {user.is_admin && (
            <a href="/admin/" aria-current={isAdminPage ? 'page' : undefined}>Admin</a>
          )}
        </nav>
        <div className="ca-header-actions">
          <Notifications trigger={triggerProps(id + '-notifications')} />
          {!user.is_admin && !isAdminPage && <span className="ca-header-points">{points} pts</span>}
          <UserMenu user={user} logout={logout} trigger={triggerProps(id + '-account')} />
        </div>
      </div>
    </header>
  );
}
