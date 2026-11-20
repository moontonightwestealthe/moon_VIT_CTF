import React, { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import GlitchLogo from '../components/GlitchLogo';
import Ticker from '../components/Ticker';
import { useAuth } from '../context/AuthContext';

export default function Landing() {
  useEffect(() => {
    document.title = "CyberArena | Welcome";
  }, []);
  const navigate = useNavigate();
  const { user, session } = useAuth();

  return (
    <div style={{ display: 'flex', flexDirection: 'column', minHeight: '100vh' }}>
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', padding: '2rem' }}>
        <GlitchLogo text="CYBER" highlight="ARENA" tagline="CAPTURE THE FLAG PLATFORM" size="large" />

        <p className="mono" style={{ maxWidth: '600px', textAlign: 'center', margin: '2rem 0', lineHeight: 1.6 }}>
          {session?.event.description || 'Solve individual capture-the-flag challenges and track your progress on the leaderboard.'}
        </p>

        <button
          onClick={() => navigate(user ? '/challenges/' : '/login')}
          className="mono"
          style={{ background: 'var(--green)', color: 'black', border: 'none', padding: '1rem 2rem', fontSize: '1.2rem', cursor: 'pointer', fontWeight: 'bold' }}
        >
          [ ENTER THE ARENA ]
        </button>
        <a href="/about" className="arena-guide">Competition guide</a>
      </div>

      {session?.event.name !== 'CyberArena' && session?.event.name && <Ticker items={[session.event.name]} />}
    </div>
  );
}
