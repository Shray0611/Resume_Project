import React, { useState } from 'react';
import Layout from './components/Layout';
import OverviewPage from './pages/OverviewPage';
import ResumesPage from './pages/ResumesPage';
import JobsPage from './pages/JobsPage';
import MatchingPage from './pages/MatchingPage';

function App() {
  const [view, setView] = useState('overview');

  return (
    <Layout view={view} onNavigate={setView}>
      {view === 'overview' && <OverviewPage onNavigate={setView} />}
      {view === 'resumes' && <ResumesPage />}
      {view === 'jobs' && <JobsPage />}
      {view === 'matching' && <MatchingPage />}
    </Layout>
  );
}

export default App;
