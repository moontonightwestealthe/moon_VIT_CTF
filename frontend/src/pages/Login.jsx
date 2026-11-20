import { Link, Navigate, useSearchParams } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import TerminalPanel from '../components/TerminalPanel';
import GlitchLogo from '../components/GlitchLogo';

export default function Login() {
  const { session, user, error } = useAuth();
  const [params] = useSearchParams();
  const next = params.get('next');
  if (user) return <Navigate replace to="/challenges/" />;

  return (
    <main className="arena-page arena-login">
      <GlitchLogo text="CYBER" highlight="ARENA" size="large" />
      <TerminalPanel title="SIGN IN">
        <h1>Sign in to CyberArena</h1>
        <p>Use your VIT Google Workspace account ending in <strong>@vitstudent.ac.in</strong>.</p>
        {session?.messages.map(([category, message]) => <p key={message} role="alert" className={category === 'error' ? 'error' : ''}>{message}</p>)}
        {error && <p className="error" role="alert">{error}</p>}
        {!session && !error && <p role="status">Checking sign-in availability…</p>}
        {session?.google_enabled
          ? <a className="btn" href={'/auth/google' + (next ? '?next=' + encodeURIComponent(next) : '')}>Continue with Google</a>
          : session && <p role="status">Google sign-in is unavailable. Contact an event administrator.</p>}
        <p><Link to="/">CyberArena home</Link></p>
      </TerminalPanel>
    </main>
  );
}
