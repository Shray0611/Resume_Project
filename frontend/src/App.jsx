import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import Layout from './components/Layout';
import OverviewPage from './pages/OverviewPage';
import ResumesLibraryPage from './pages/resumes/ResumesLibraryPage';
import ResumesUploadPage from './pages/resumes/ResumesUploadPage';
import MatchingPage from './pages/MatchingPage';
import RolesListPage from './pages/roles/RolesListPage';
import RoleNewPage from './pages/roles/RoleNewPage';
import RoleDetailPage from './pages/roles/RoleDetailPage';
import RoleEditPage from './pages/roles/RoleEditPage';

function App() {
  return (
    <BrowserRouter>
      <Layout>
        <Routes>
          <Route path="/" element={<OverviewPage />} />
          <Route path="/resumes" element={<ResumesLibraryPage />} />
          <Route path="/resumes/new" element={<ResumesUploadPage />} />
          <Route path="/roles" element={<RolesListPage />} />
          <Route path="/roles/new" element={<RoleNewPage />} />
          <Route path="/roles/:roleId" element={<RoleDetailPage />} />
          <Route path="/roles/:roleId/edit" element={<RoleEditPage />} />
          <Route path="/matching" element={<MatchingPage />} />
          <Route path="/jobs" element={<Navigate to="/roles" replace />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  );
}

export default App;