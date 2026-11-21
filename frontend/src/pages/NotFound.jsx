import { useEffect } from 'react';
import { Search } from 'lucide-react';
import { Button, Card, EmptyState } from '../components/ui';
import './NotFound.css';

export default function NotFound() {
  useEffect(() => {
    document.title = 'CyberArena | Page not found';
  }, []);

  return (
    <main className="ca-not-found">
      <Card as="div">
        <EmptyState icon={Search} actions={<Button to="/challenges/">Back to challenges</Button>}>
          <h1>Page not found</h1>
        </EmptyState>
      </Card>
    </main>
  );
}
