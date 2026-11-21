import { useState } from 'react';
import { ArrowRight, BookOpen, CheckCircle2, Clock, Eye, Info, RefreshCw, TriangleAlert } from 'lucide-react';
import {
  Avatar, Banner, Breadcrumbs, Button, Card, Chip, ColorModeToggle, ConfirmDialog,
  EmptyState, ProgressBar, SearchInput, Select, StatusDot,
} from '../components/ui';
import { getCategoryIcon } from '../lib/categories';

const categories = ['Crypto', 'Web', 'Pwn', 'Forensics', 'Reverse', 'Misc', 'OSINT', 'Other'];

export default function UiKit() {
  const [dialogOpen, setDialogOpen] = useState(false);
  const [dialogResult, setDialogResult] = useState('');

  function closeDialog(result) {
    setDialogOpen(false);
    setDialogResult(result);
  }

  return (
    <main className="ca-ui-kit">
      <div className="ca-ui-kit-content">
        <header className="ca-ui-kit-heading">
          <h1>CyberArena UI kit</h1>
          <div className="ca-ui-kit-row">
            <ColorModeToggle />
            <ColorModeToggle compact />
          </div>
        </header>

        <Breadcrumbs items={[{ label: 'CyberArena', to: '/' }, { label: 'UI kit' }]} />

        <div className="ca-ui-kit-grid">
          <Card title="Buttons" accent>
            <div className="ca-ui-kit-row">
              <Button to="/challenges/">Open challenge <ArrowRight size={16} aria-hidden="true" /></Button>
              <Button variant="amber">Submit flag</Button>
              <Button variant="amber-soft" href="/about"><BookOpen size={16} aria-hidden="true" /> Read the guide</Button>
              <Button variant="outline"><RefreshCw size={16} aria-hidden="true" /> Refresh</Button>
              <Button variant="ghost" size="sm">View details</Button>
              <Button variant="danger-outline" size="sm">Disable</Button>
              <Button variant="icon" aria-label="View activity"><Eye size={18} aria-hidden="true" /></Button>
              <Button disabled>Unavailable</Button>
            </div>
          </Card>

          <Card title="Your progress" accent actions={<small className="ca-ui-kit-muted">40% complete</small>}>
            <div className="ca-ui-kit-stack">
              <ProgressBar value={2} max={5} label="Challenges solved" />
              <div className="ca-ui-kit-row">
                <Avatar name="Avery Reddy" />
                <strong>Avery Reddy</strong>
                <Chip tone="primary">You</Chip>
                <StatusDot tone="success">Active</StatusDot>
                <StatusDot tone="danger">Disabled</StatusDot>
                <StatusDot>Not started</StatusDot>
              </div>
            </div>
          </Card>

          <Card title="Chips and categories">
            <div className="ca-ui-kit-stack">
              <div className="ca-ui-kit-row">
                {categories.map((category) => (
                  <Chip key={category} tone="info" icon={getCategoryIcon(category)}>{category}</Chip>
                ))}
              </div>
              <div className="ca-ui-kit-row">
                <Chip tone="success">Easy</Chip>
                <Chip tone="warning">Medium</Chip>
                <Chip tone="danger">Hard</Chip>
                <Chip tone="amber">50 pts</Chip>
                <Chip>Stopped</Chip>
              </div>
            </div>
          </Card>

          <Card title="Filters and confirmation">
            <div className="ca-ui-kit-stack">
              <SearchInput label="Search challenges" placeholder="Search challenges" />
              <Select label="Show" defaultValue="top">
                <option value="top">Top 100</option>
                <option value="near">Near my rank</option>
              </Select>
              <div className="ca-ui-kit-row">
                <Button variant="outline" onClick={() => setDialogOpen(true)}>Unlock hint</Button>
                <span className="ca-ui-kit-muted" role="status">{dialogResult}</span>
              </div>
            </div>
            <ConfirmDialog
              open={dialogOpen}
              title="Unlock this hint?"
              confirmLabel="Unlock"
              onConfirm={() => closeDialog('Hint unlocked.')}
              onCancel={() => closeDialog('Hint remains locked.')}
            >
              Unlocking this hint costs 10 points.
            </ConfirmDialog>
          </Card>

          <Card title="Banners" className="ca-ui-kit-stack">
            <Banner tone="info" icon={Info} title="Leaderboard frozen">Rankings will update after the event.</Banner>
            <Banner tone="success" icon={CheckCircle2}>Flag accepted.</Banner>
            <Banner
              tone="danger"
              icon={TriangleAlert}
              title="Instance failed to start"
              actions={<Button size="sm" variant="danger-outline">Retry</Button>}
            >
              Try starting the instance again.
            </Banner>
          </Card>

          <EmptyState icon={Clock} title="More challenges on the way" dashed>
            New challenges show up here as soon as they’re published.
          </EmptyState>
        </div>
      </div>
    </main>
  );
}
