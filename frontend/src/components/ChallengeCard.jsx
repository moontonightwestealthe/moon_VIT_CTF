import { ArrowRight, Check, Lock, Monitor, Paperclip, Star, User } from 'lucide-react';
import { Button, Card, Chip, StatusDot } from './ui';
import { getCategoryIcon } from '../lib/categories';
import './ChallengeCard.css';

const difficultyTones = new Map([
  ['EASY', 'success'],
  ['MEDIUM', 'warning'],
  ['HARD', 'danger'],
]);

function ChallengeStatus({ challenge, running }) {
  if (challenge.solved) {
    return <StatusDot tone="success"><Check size={15} aria-hidden="true" /> Solved</StatusDot>;
  }

  if (challenge.locked) {
    const missing = challenge.missing_prerequisites?.join(', ');
    const requirement = missing ? `Missing prerequisites: ${missing}` : undefined;

    return (
      <StatusDot title={requirement}>
        <Lock size={14} aria-hidden="true" />
        Locked
        {requirement && <span className="sr-only">. {requirement}</span>}
      </StatusDot>
    );
  }

  if (running) return <StatusDot tone="success">Instance running</StatusDot>;
  return <StatusDot>Not started</StatusDot>;
}

export default function ChallengeCard({ challenge, running, onStop, stoppingAll }) {
  const difficulty = (challenge.difficulty || 'easy').toUpperCase();

  return (
    <Card as="article" className="ca-challenge-card">
      <div className="ca-challenge-card-chips">
        <Chip tone="info" icon={getCategoryIcon(challenge.category)}>{challenge.category}</Chip>
        <Chip tone={difficultyTones.get(difficulty)}>{difficulty}</Chip>
      </div>

      <h3>{challenge.name}</h3>
      <p className="ca-challenge-card-description">{challenge.description}</p>

      <ul className="ca-challenge-card-meta">
        <li className="ca-challenge-card-points">
          <Star size={16} aria-hidden="true" />
          <span><strong>{challenge.points}</strong> pts</span>
        </li>
        {challenge.docker_enabled && <li><Monitor size={16} aria-hidden="true" /> Live instance</li>}
        {!challenge.docker_enabled && challenge.has_files && <li><Paperclip size={16} aria-hidden="true" /> Files</li>}
        <li><User size={16} aria-hidden="true" /> {challenge.solves ?? 0} solves</li>
      </ul>

      <footer className="ca-challenge-card-footer">
        <div className="ca-challenge-card-status">
          <ChallengeStatus challenge={challenge} running={running} />
          {running && (
            <Button
              size="sm"
              variant="ghost"
              className="ca-challenge-card-stop"
              aria-label={`Stop instance for ${challenge.name}`}
              onClick={() => onStop(challenge.id)}
              disabled={stoppingAll}
            >
              Stop instance
            </Button>
          )}
        </div>
        <Button to={`/challenges/${challenge.id}`}>
          Open challenge <ArrowRight size={16} aria-hidden="true" />
        </Button>
      </footer>
    </Card>
  );
}
