import { useEffect, useRef, useState } from 'react';
import { BookOpen, Clock } from 'lucide-react';
import ChallengeCard from '../components/ChallengeCard';
import { Banner, Button, Card, EmptyState, ProgressBar, SearchInput, Select } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { useInstances } from '../context/InstancesContext';
import { useProgress } from '../context/ProgressContext';
import './Challenges.css';

const eventMessages = {
  not_started: 'The event has not started.',
  paused: 'The event is paused.',
  ended: 'The event has ended.',
};

function actLabel(act) {
  return act.replace(/^ACT\b/i, 'Act');
}

function ProgressSummary({ solved, total, points, pointsAvailable, rank }) {
  const pct = total ? Math.round(solved / total * 100) : 0;

  return (
    <Card
      accent
      className="challenges-progress"
      title="Your progress"
      actions={<small>{pct}% complete</small>}
    >
      <ProgressBar value={pct} label="Challenges completed" />
      <dl className="challenges-progress-stats">
        <div>
          <dt>Solved</dt>
          <dd><strong>{solved}</strong>/{total}</dd>
        </div>
        <div>
          <dt>Points</dt>
          <dd><strong>{points}</strong>/{pointsAvailable}</dd>
        </div>
        <div>
          <dt>Rank</dt>
          <dd><strong>{rank == null ? '—' : `#${rank}`}</strong></dd>
        </div>
      </dl>
    </Card>
  );
}

export default function Challenges() {
  const { session, user } = useAuth();
  const { instances, stop } = useInstances();
  const {
    challenges, actSystem, points, rank, totalPointsAvailable, isAdmin, loading, error, status, start,
  } = useProgress();
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState(null);
  const [act, setAct] = useState('');
  const [unsolvedOnly, setUnsolvedOnly] = useState(false);
  const [bulkProcessing, setBulkProcessing] = useState(false);
  const [actionError, setActionError] = useState('');
  const searchRef = useRef(null);

  useEffect(() => {
    document.title = 'CyberArena | Challenges';
  }, []);

  const subtitle = session?.event?.subtitle?.trim();
  const fullName = user?.display_name?.trim() || user?.full_name?.trim();
  const firstName = user?.first_name?.trim() || fullName?.split(/\s+/)[0] || user?.username;
  const query = search.trim().toLowerCase();
  const selectedAct = actSystem ? act : '';
  const filtersActive = search !== '' || category !== null || selectedAct !== '' || unsolvedOnly;
  const eventMessage = eventMessages[status];
  const showResults = !loading && !eventMessage;
  const announceResults = showResults && !error;

  const categories = new Map();
  const acts = new Set();
  const groups = new Map();
  let solvedCount = 0;
  let catalogPoints = 0;
  let resultCount = 0;
  for (const challenge of challenges) {
    categories.set(challenge.category, (categories.get(challenge.category) ?? 0) + 1);
    if (challenge.act) acts.add(challenge.act);
    catalogPoints += challenge.points;
    if (challenge.solved) solvedCount += 1;

    if (category !== null && challenge.category !== category) continue;
    if (selectedAct && challenge.act !== selectedAct) continue;
    if (unsolvedOnly && challenge.solved) continue;
    if (query && !challenge.name.toLowerCase().includes(query)
      && !challenge.description?.toLowerCase().includes(query)) continue;

    const groupName = challenge.act || 'Challenges';
    if (!groups.has(groupName)) groups.set(groupName, { items: [], availablePoints: 0 });
    const group = groups.get(groupName);
    group.items.push(challenge);
    if (!challenge.solved) group.availablePoints += challenge.points;
    resultCount += 1;
  }

  function clearFilters() {
    setSearch('');
    setCategory(null);
    setAct('');
    setUnsolvedOnly(false);
    searchRef.current?.focus();
  }

  async function handleStopInstance(id) {
    setActionError('');
    try {
      await stop(id);
    } catch (err) {
      setActionError(err.message);
    }
  }

  async function handleBulkAction() {
    if (bulkProcessing) return;
    setBulkProcessing(true);
    setActionError('');
    try {
      await Promise.all(Object.keys(instances).map(id => stop(id)));
    } catch (err) {
      setActionError(err.message);
    } finally {
      setBulkProcessing(false);
    }
  }

  const clearFiltersButton = (
    <Button variant="ghost" size="sm" onClick={clearFilters}>Clear filters</Button>
  );

  return (
    <main className="challenges-page" data-custom-background={session?.event?.background_css ? '' : undefined}>
      <div className="challenges-hero">
        <header className="challenges-intro">
          {subtitle && <p className="challenges-eyebrow">{subtitle.toUpperCase()}</p>}
          <h1>Welcome back{firstName ? `, ${firstName}` : ''}</h1>
          <p className="challenges-description">
            Pick a challenge, work through it at your own pace, and submit the flag when you find it.
            New to CTFs? The guide walks you through your first solve.
          </p>
          <Button to="/guide" variant="amber-soft">
            <BookOpen size={16} aria-hidden="true" />
            Read the beginner's guide
          </Button>
        </header>

        {isAdmin ? (
          <Banner className="challenges-admin-notice">
            You're signed in as an admin. Flag submissions are test-only and don't score.
          </Banner>
        ) : (
          <ProgressSummary
            solved={solvedCount}
            total={challenges.length}
            points={points}
            pointsAvailable={totalPointsAvailable ?? catalogPoints}
            rank={rank}
          />
        )}
      </div>

      {error && <Banner tone="danger">{error}</Banner>}
      {actionError && <Banner tone="danger">{actionError}</Banner>}

      <Card as="div" className="challenges-filters">
        <SearchInput
          ref={searchRef}
          className="challenges-search"
          label="Search challenges"
          placeholder="Search challenges"
          value={search}
          onChange={event => setSearch(event.target.value)}
        />
        <div className="challenges-categories" role="group" aria-label="Challenge category">
          {[[null, challenges.length], ...categories].map(([name, count]) => (
            <Button
              key={name ?? ''}
              className="challenges-category"
              variant={category === name ? 'primary' : 'outline'}
              aria-pressed={category === name}
              onClick={() => setCategory(name)}
            >
              <span>{name ?? 'All'} <span className="challenges-category-count">{count}</span></span>
            </Button>
          ))}
        </div>
        <label className="challenges-unsolved">
          <input
            type="checkbox"
            checked={unsolvedOnly}
            onChange={event => setUnsolvedOnly(event.target.checked)}
          />
          Unsolved only
        </label>
        {actSystem && (
          <Select
            className="challenges-act-select"
            label="Act"
            aria-label="Act"
            value={selectedAct}
            onChange={event => setAct(event.target.value)}
          >
            <option value="">All acts</option>
            {[...acts].map(name => <option key={name} value={name}>{actLabel(name)}</option>)}
          </Select>
        )}
        {filtersActive && clearFiltersButton}
      </Card>

      <div
        className={filtersActive && announceResults ? 'challenges-result-count' : 'sr-only'}
        role="status"
        aria-live="polite"
      >
        {announceResults && `${resultCount} of ${challenges.length} challenges`}
      </div>

      {loading && <Banner>Loading challenges…</Banner>}
      {eventMessage && (
        <Banner>
          {eventMessage}
          {status === 'not_started' && start && <> Starts <time dateTime={start}>{new Date(start).toLocaleString()}</time></>}
        </Banner>
      )}
      {announceResults && resultCount === 0 && (
        <Card as="div">
          <EmptyState
            title={filtersActive ? 'No challenges match your filters.' : 'No challenges yet.'}
            actions={filtersActive ? clearFiltersButton : undefined}
          />
        </Card>
      )}
      {showResults && [...groups].map(([name, { items, availablePoints }], index) => (
        <section className="challenges-group" key={name}>
          <header className="challenges-group-header">
            <h2>{actLabel(name)}</h2>
            <p>{items.length} {items.length === 1 ? 'challenge' : 'challenges'} · {availablePoints} pts available</p>
          </header>
          <div className="challenges-grid">
            {items.map(challenge => (
              <ChallengeCard
                key={challenge.id}
                challenge={challenge}
                running={Boolean(instances[challenge.id])}
                onStop={handleStopInstance}
                stoppingAll={bulkProcessing}
              />
            ))}
            {index === groups.size - 1 && (
              <EmptyState className="challenges-placeholder" icon={Clock} title="More challenges on the way" dashed>
                New challenges show up here as soon as they're published. You'll get a notification too.
              </EmptyState>
            )}
          </div>
        </section>
      ))}

      {!loading && Object.keys(instances).length > 0 && (
        <div className="challenges-instance-actions">
          <Button
            variant="ghost"
            size="sm"
            className="challenges-stop-all"
            onClick={handleBulkAction}
            disabled={bulkProcessing}
          >
            {bulkProcessing ? 'Stopping instances…' : 'Stop all instances'}
          </Button>
        </div>
      )}
    </main>
  );
}
