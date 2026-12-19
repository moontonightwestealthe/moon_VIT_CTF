import { useEffect } from 'react';
import { Navigate } from 'react-router-dom';
import { Button, ColorModeToggle, Logo } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import './Landing.css';

const features = [
  {
    title: 'Solve challenges',
    description: 'Find and submit flags in individual challenges across several categories.',
  },
  {
    title: 'Start live instances',
    description: 'Launch a private copy of a challenge to work through at your own pace.',
  },
  {
    title: 'Climb the leaderboard',
    description: 'Earn points for your solves and see where you rank.',
  },
  {
    title: 'Unlock hints',
    description: 'Stuck on a challenge? Spend some of your points to reveal a hint.',
  },
  {
    title: 'Claim first blood',
    description: 'Be the first to solve a challenge and get recognised for it.',
  },
  {
    title: 'Get your own flag',
    description: 'Every live instance carries a flag made just for you, so each solve is your own.',
  },
];

const credits = ['PC Guhan', 'Anirudh Reddy', 'Akshith Mahesh', 'Kishore Kumar', 'Made with assistance from Claude Opus 5.5'];

function CreditsTrack({ hidden }) {
  return (
    <ul className="ca-credits-track" aria-hidden={hidden || undefined}>
      {credits.map(name => <li key={name}>{name}</li>)}
    </ul>
  );
}

export default function Landing() {
  const { user, session } = useAuth();
  const event = session?.event;

  useEffect(() => {
    document.title = 'CyberArena | Welcome';
  }, []);

  if (user && !user.is_admin) return <Navigate replace to="/guide" />;

  return (
    <main className="ca-landing">
      <header className="ca-landing-hero">
        <div className="ca-landing-mode"><ColorModeToggle compact /></div>
        <div className="ca-landing-intro">
          {/* The wordmark already reads "CyberArena", so it is the page heading. */}
          <h1><Logo height={48} /></h1>
          {event?.subtitle && <p className="ca-landing-subtitle">{event.subtitle}</p>}
          <p>{event?.description || 'Solve individual capture-the-flag challenges and track your progress on the leaderboard.'}</p>
          <div className="ca-landing-actions">
            <Button to={user ? '/challenges/' : '/login'}>
              Enter the arena
            </Button>
            <Button variant="outline" to="/guide">
              Read the guide
            </Button>
          </div>
        </div>
      </header>

      <div className="ca-landing-features">
        {features.map(({ title, description }) => (
          <section className="ca-landing-feature" key={title}>
            <h3>{title}</h3>
            <p>{description}</p>
          </section>
        ))}
      </div>

      <footer className="ca-credits" aria-label="Credits">
        {/* Two identical tracks scroll as one loop; the copy is hidden from screen readers. */}
        <div className="ca-credits-marquee">
          <CreditsTrack />
          <CreditsTrack hidden />
        </div>
      </footer>
    </main>
  );
}
