import { useEffect } from 'react';
import { ArrowRight, BookOpen, Flag, Monitor, Trophy } from 'lucide-react';
import { Button, Card, ColorModeToggle } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import './Landing.css';

const features = [
  {
    title: 'Solve challenges',
    icon: Flag,
    description: 'Find and submit flags in individual challenges across several categories.',
  },
  {
    title: 'Start live instances',
    icon: Monitor,
    description: 'Launch a private copy of a challenge to work through at your own pace.',
  },
  {
    title: 'Climb the leaderboard',
    icon: Trophy,
    description: 'Earn points for your solves and see where you rank.',
  },
];

export default function Landing() {
  const { user, session } = useAuth();
  const event = session?.event;

  useEffect(() => {
    document.title = 'CyberArena | Welcome';
  }, []);

  return (
    <main className="ca-landing">
      <header className="ca-landing-hero">
        <div className="ca-landing-mode"><ColorModeToggle compact /></div>
        <div className="ca-landing-intro">
          {event?.subtitle && <p className="ca-landing-subtitle">{event.subtitle}</p>}
          <h1>Cyber<span>Arena</span></h1>
          <p>{event?.description || 'Solve individual capture-the-flag challenges and track your progress on the leaderboard.'}</p>
          <div className="ca-landing-actions">
            <Button to={user ? '/challenges/' : '/login'} className="ca-landing-enter">
              Enter the arena <ArrowRight size={16} aria-hidden="true" />
            </Button>
            <Button variant="outline" to="/guide" className="ca-landing-guide">
              <BookOpen size={16} aria-hidden="true" /> Read the guide
            </Button>
          </div>
        </div>
      </header>

      <div className="ca-landing-features">
        {features.map(({ title, icon: Icon, description }) => (
          <Card className="ca-landing-feature" key={title}>
            <span className="ca-landing-feature-icon"><Icon size={20} aria-hidden="true" /></span>
            <h2>{title}</h2>
            <p>{description}</p>
          </Card>
        ))}
      </div>
    </main>
  );
}
