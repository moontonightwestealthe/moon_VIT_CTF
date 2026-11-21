import { lazy, Suspense, useEffect } from 'react';
import { BrowserRouter, Routes, Route, Navigate, Outlet, useLocation } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { InstancesProvider } from './context/InstancesContext';
import { ProgressProvider } from './context/ProgressContext';
import Landing from './pages/Landing';
import Login from './pages/Login';
import Challenges from './pages/Challenges';
import ChallengeDetail from './pages/ChallengeDetail';
import Guide from './pages/Guide';
import NavBar from './components/NavBar';
import Leaderboard from './pages/Leaderboard';
import Profile from './pages/Profile';
import { useColorMode } from './lib/colorMode';

const UiKit = import.meta.env.DEV ? lazy(() => import('./pages/UiKit')) : null;

function ProtectedRoute({ children }) {
  const { session, user, error } = useAuth();
  const { pathname, search } = useLocation();
  if (error) return <p className="arena-page" role="alert">{error}</p>;
  if (!session) return <p className="arena-page" role="status">Loading session…</p>;
  if (!user) return <Navigate replace to={'/login?next=' + encodeURIComponent(pathname + search)} />;
  return children;
}

function EventAppearance() {
  const { session } = useAuth();
  const event = session?.event;
  const palette = event?.theme || 'default';
  useEffect(() => {
    document.documentElement.dataset.theme = palette;
  }, [palette]);
  if (!event) return null;
  return <>{event.background_css && <style>{event.background_css}</style>}</>;
}

function ArenaLayout() {
  return (
    <AuthProvider>
      <ProgressProvider>
        <InstancesProvider>
          <EventAppearance />
          <NavBar />
          <Outlet />
        </InstancesProvider>
      </ProgressProvider>
    </AuthProvider>
  );
}

export default function App() {
  useColorMode();

  return (
    <BrowserRouter>
      <Routes>
        {UiKit && <Route path="/ui-kit" element={<Suspense><UiKit /></Suspense>} />}
        <Route element={<ArenaLayout />}>
          <Route path="/" element={<Landing />} />
          <Route path="/login" element={<Login />} />
          <Route path="/guide" element={<Guide />} />
          <Route path="/challenges" element={<ProtectedRoute><Challenges /></ProtectedRoute>} />
          <Route path="/challenges/:id" element={<ProtectedRoute><ChallengeDetail /></ProtectedRoute>} />
          <Route path="/scoreboard" element={<ProtectedRoute><Leaderboard /></ProtectedRoute>} />
          <Route path="/leaderboard" element={<Navigate replace to="/scoreboard/" />} />
          <Route path="/profile" element={<ProtectedRoute><Profile /></ProtectedRoute>} />
          <Route path="*" element={<p className="arena-page">Page unavailable. <a href="/">CyberArena home</a></p>} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
