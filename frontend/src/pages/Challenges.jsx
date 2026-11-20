import React, { useState, useEffect, useMemo } from 'react';
import { Link } from 'react-router-dom';
import GlitchLogo from '../components/GlitchLogo';
import TerminalPanel from '../components/TerminalPanel';
import { useInstances } from '../context/InstancesContext';
import { useProgress } from '../context/ProgressContext';

const diffClass = (d) => `diff-badge diff-${(d || 'easy').toLowerCase()}`;

export default function Challenges() {
  const [bulkProcessing, setBulkProcessing] = useState(false);
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('ALL');
  const [act, setAct] = useState('ALL');
  const [unsolvedOnly, setUnsolvedOnly] = useState(false);
  const [actionError, setActionError] = useState('');
  const { instances, stop } = useInstances();
  const { challenges, actSystem, firstBloods, points, loading, error, status, start } = useProgress();

  useEffect(() => { document.title = 'CyberArena | Challenges'; }, []);

  const activeCount = Object.keys(instances).length;
  const categories = useMemo(() => ['ALL', ...new Set(challenges.map(c => c.category))], [challenges]);
  const acts = useMemo(() => ['ALL', ...new Set(challenges.map(c => c.act).filter(Boolean))], [challenges]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return challenges.filter(c => {
      const matchCat = category === 'ALL' || c.category === category;
      const matchSearch = !q || c.name.toLowerCase().includes(q) || c.description?.toLowerCase().includes(q);
      return matchCat && matchSearch && (act === 'ALL' || c.act === act) && (!unsolvedOnly || !c.solved);
    });
  }, [challenges, search, category, act, unsolvedOnly]);

  const totalPoints = useMemo(() => challenges.reduce((s, c) => s + c.points, 0), [challenges]);
  const solvedCount = challenges.filter(challenge => challenge.solved).length;
  const pct = challenges.length ? Math.round((solvedCount / challenges.length) * 100) : 0;

  const handleBulkAction = async () => {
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
  };

  return (
    <main className="arena-page">
      <GlitchLogo text="ACTIVE" highlight="CHALLENGES" size="large" />
      {error && <p className="error" role="alert">{error}</p>}
      {actionError && <p className="error" role="alert">{actionError}</p>}
      {status && status !== 'running' && <p role="status">
        {status === 'not_started' ? 'The event has not started.' : status === 'paused' ? 'The event is paused.' : 'The event has ended.'}
        {status === 'not_started' && start && ' Starts ' + new Date(start).toLocaleString()}
      </p>}

      {/* Stats / progress header */}
      <TerminalPanel title="MISSION_STATUS">
        <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '1rem', alignItems: 'center' }}>
          <div className="mono" style={{ display: 'flex', gap: '2rem' }}>
            <div><span style={{ color: 'var(--green)', fontSize: '1.5rem', fontWeight: 'bold' }}>{solvedCount}</span><span style={{ color: 'var(--muted)' }}>/{challenges.length} SOLVED</span></div>
            <div><span style={{ color: 'var(--amber)', fontSize: '1.5rem', fontWeight: 'bold' }}>{points}</span><span style={{ color: 'var(--muted)' }}>/{totalPoints} PTS</span></div>
            <div><span style={{ color: 'var(--red)', fontSize: '1.5rem', fontWeight: 'bold' }}>{firstBloods.length}</span><span style={{ color: 'var(--muted)' }}> FIRST BLOODS</span></div>
          </div>
          <div style={{ flex: '1 1 200px', minWidth: '180px' }}>
            <div style={{ height: '10px', background: 'rgba(57,255,136,0.12)', border: '1px solid var(--green)', overflow: 'hidden' }}>
              <div style={{ width: `${pct}%`, height: '100%', background: 'var(--green)', boxShadow: '0 0 10px var(--green)', transition: 'width 0.4s ease' }} />
            </div>
            <div className="mono" style={{ textAlign: 'right', color: 'var(--green)', fontSize: '0.75rem', marginTop: '0.25rem' }}>{pct}% COMPLETE</div>
          </div>
        </div>
      </TerminalPanel>

      {/* Search + category filter */}
      <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap', alignItems: 'center', margin: '1.5rem 0' }}>
        <input
          className="field mono"
          aria-label="Search challenges"
          placeholder="> search challenges..."
          value={search}
          onChange={e => setSearch(e.target.value)}
          style={{ flex: '1 1 240px' }}
        />
        <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
          {categories.map(cat => (
            <button
              key={cat}
              onClick={() => setCategory(cat)}
              className="mono"
              style={{
                background: category === cat ? 'var(--green)' : 'transparent',
                color: category === cat ? '#000' : 'var(--green)',
                border: '1px solid var(--green)',
                padding: '0.4rem 0.8rem',
                cursor: 'pointer',
                fontSize: '0.8rem',
                fontWeight: 'bold',
              }}
            >
              {cat}
            </button>
          ))}
        </div>
      </div>
      <div className="arena-actions mono">
        {actSystem && <label>Act <select className="field" value={act} onChange={event => setAct(event.target.value)}>
          {acts.map(item => <option key={item} value={item}>{item === 'ALL' ? 'All acts' : item}</option>)}
        </select></label>}
        <label><input type="checkbox" checked={unsolvedOnly} onChange={event => setUnsolvedOnly(event.target.checked)} /> Unsolved only</label>
        <button className="btn btn-ghost" onClick={() => { setSearch(''); setCategory('ALL'); setAct('ALL'); setUnsolvedOnly(false); }}>Clear filters</button>
        {!loading && <span role="status">{filtered.length} of {challenges.length} challenges</span>}
      </div>

      {loading ? (
        <div className="mono" style={{ textAlign: 'center', color: 'var(--green)', marginTop: '2rem' }}>Loading modules...</div>
      ) : filtered.length === 0 ? (
        <div className="mono" style={{ textAlign: 'center', color: 'var(--muted)', marginTop: '2rem' }}>No challenges match your filter.</div>
      ) : (
        <div className="arena-challenge-grid">
          {filtered.map(c => {
            const isSolved = c.solved;
            const isActive = !!instances[c.id];
            const isFirstBlood = firstBloods.includes(c.id);
            return (
              <div key={c.id} className="challenge-card fade-in" style={{ opacity: isSolved && !isActive ? 0.75 : 1 }}>
                <TerminalPanel title={c.act || 'CHALLENGE'}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '0.75rem', gap: '0.5rem' }}>
                    <h3 className="mono" style={{ margin: 0, color: 'var(--green)', fontSize: '1.05rem' }}>{c.name}</h3>
                    <span className={diffClass(c.difficulty)}>{c.difficulty}</span>
                  </div>

                  <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap', marginBottom: '0.75rem' }}>
                    {isActive && <span className="mono" style={{ background: 'var(--amber)', color: '#000', padding: '0.15rem 0.45rem', fontSize: '0.7rem', fontWeight: 'bold' }}>● ACTIVE</span>}
                    {isSolved && <span className="mono" style={{ background: 'var(--green)', color: '#000', padding: '0.15rem 0.45rem', fontSize: '0.7rem', fontWeight: 'bold' }}>✓ SOLVED</span>}
                    {isFirstBlood && <span className="mono first-blood" style={{ padding: '0.15rem 0.45rem', fontSize: '0.7rem', fontWeight: 'bold' }}>🩸 FIRST BLOOD</span>}
                  </div>

                  <div className="mono" style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--amber)', marginBottom: '0.75rem', fontSize: '0.85rem' }}>
                    <span>CAT: {c.category}</span>
                    <span>PTS: {c.points}</span>
                    <span>{c.docker_enabled ? 'Docker' : 'Static'}</span>
                  </div>
                  <p style={{ margin: 0, minHeight: '3rem', fontSize: '0.9rem', color: 'var(--text)' }}>{c.description}</p>

                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 'auto', paddingTop: '1rem' }}>
                    {isActive ? (
                      <button onClick={() => stop(c.id).catch(err => setActionError(err.message))} className="mono" style={{ background: 'transparent', border: '1px solid var(--red)', color: 'var(--red)', padding: '0.2rem 0.5rem', cursor: 'pointer', fontSize: '0.8rem' }}>
                        [ TERMINATE ]
                      </button>
                    ) : <div />}
                    <Link className="mono" to={'/challenges/' + c.id}>Open challenge</Link>
                  </div>
                </TerminalPanel>
              </div>
            );
          })}
        </div>
      )}

      {!loading && activeCount > 0 && (
        <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: '2.5rem' }}>
          <button onClick={handleBulkAction} disabled={bulkProcessing} className="mono" style={{
            background: 'transparent', color: 'var(--red)', border: '1px solid var(--red)',
            padding: '0.5rem 1.5rem', cursor: bulkProcessing ? 'wait' : 'pointer',
            fontWeight: 'bold', fontSize: '1rem', opacity: bulkProcessing ? 0.5 : 1,
          }}>
            {bulkProcessing ? 'Stopping instances…' : 'Stop all instances'}
          </button>
        </div>
      )}
    </main>
  );
}
