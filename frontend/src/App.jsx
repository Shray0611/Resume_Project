import React from "react";
import { QueryClientProvider } from "@tanstack/react-query";
import {
  BrowserRouter,
  Navigate,
  Route,
  Routes,
  useParams,
} from "react-router-dom";
import { queryClient } from "./api/queryClient";
import Layout from "./components/Layout";
import OverviewPage from "./pages/OverviewPage";
import CandidatesListPage from "./pages/candidates/CandidatesListPage";
import CandidateNewPage from "./pages/candidates/CandidateNewPage";
import CandidateDetailPage from "./pages/candidates/CandidateDetailPage";
import CandidateMatchesPage from "./pages/candidates/CandidateMatchesPage";
import CandidateEditPage from "./pages/candidates/CandidateEditPage";
import RoleMatchesPage from "./pages/roles/RoleMatchesPage";
import RolesListPage from "./pages/roles/RolesListPage";
import RoleNewPage from "./pages/roles/RoleNewPage";
import RoleDetailPage from "./pages/roles/RoleDetailPage";
import RoleEditPage from "./pages/roles/RoleEditPage";

function LegacyResumeDetailRedirect() {
  const { id } = useParams();
  return <Navigate to={id ? `/candidates/${id}` : "/candidates"} replace />;
}

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Layout>
          <Routes>
          <Route path="/" element={<OverviewPage />} />
          <Route path="/candidates" element={<CandidatesListPage />} />
          <Route path="/candidates/new" element={<CandidateNewPage />} />
          <Route
            path="/candidates/:candidateId/edit"
            element={<CandidateEditPage />}
          />
          <Route
            path="/candidates/:candidateId/matches"
            element={<CandidateMatchesPage />}
          />
          <Route
            path="/candidates/:candidateId"
            element={<CandidateDetailPage />}
          />
          <Route
            path="/resumes"
            element={<Navigate to="/candidates" replace />}
          />
          <Route
            path="/resumes/new"
            element={<Navigate to="/candidates/new" replace />}
          />
          <Route path="/resumes/:id" element={<LegacyResumeDetailRedirect />} />
          <Route path="/roles" element={<RolesListPage />} />
          <Route path="/roles/new" element={<RoleNewPage />} />
          <Route path="/roles/:roleId" element={<RoleDetailPage />} />
          <Route path="/roles/:roleId/edit" element={<RoleEditPage />} />
          <Route path="/roles/:roleId/matches" element={<RoleMatchesPage />} />
          <Route path="/matching" element={<Navigate to="/roles" replace />} />
          <Route path="/jobs" element={<Navigate to="/roles" replace />} />
          <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Layout>
      </BrowserRouter>
    </QueryClientProvider>
  );
}

export default App;
