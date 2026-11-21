import { ChevronDown } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Avatar, ColorModeToggle } from './ui';

export default function UserMenu({ user, logout, trigger }) {
  const id = trigger['aria-controls'];
  const open = trigger['aria-expanded'];
  const username = user.username;

  return (
    <div className="ca-header-anchor ca-header-account">
      <button
        {...trigger}
        className="ca-header-control ca-header-user"
        type="button"
        aria-label={username + ' account menu'}
        aria-haspopup="dialog"
      >
        <Avatar initials={user.initials} name={user.display_name || user.full_name || username} />
        <span className="ca-header-username">{username}</span>
        <ChevronDown size={14} aria-hidden="true" />
      </button>
      <div id={id} className="ca-header-panel ca-header-menu" role="dialog" aria-label="Account" hidden={!open}>
        <Link to="/profile" className="ca-header-menu-item" data-header-focus>Profile</Link>
        <div className="ca-header-menu-mode">
          <ColorModeToggle />
        </div>
        <button type="button" className="ca-header-menu-item" onClick={logout}>Sign out</button>
      </div>
    </div>
  );
}
