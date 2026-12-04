const API_BASE = import.meta.env.VITE_API_BASE || '';

function formatDetail(detail) {
  if (!detail) return 'Request failed';
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    return detail.map((item) => item.msg || item.message || JSON.stringify(item)).join('; ');
  }
  if (typeof detail === 'object') {
    return detail.message || JSON.stringify(detail);
  }
  return String(detail);
}

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options);
  let data = null;
  try {
    data = await res.json();
  } catch {
    data = null;
  }
  if (!res.ok) {
    throw new Error(formatDetail(data?.detail) || `Request failed (${res.status})`);
  }
  return data;
}

export function getDashboard() {
  return request('/api/v1/dashboard');
}

export function listCandidates() {
  return request('/api/v1/candidates');
}

/** @deprecated use listCandidates */
export function listResumes() {
  return request('/api/v1/resumes');
}

export function getResume(id) {
  return request(`/api/v1/resumes/${id}`);
}

export function updateResume(id, payload) {
  return request(`/api/v1/resumes/${id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export function listProfiles() {
  return request('/api/v1/candidate-profiles');
}

export function parseResumeFile(file) {
  const form = new FormData();
  form.append('file', file);
  return request('/api/v1/parse-resume-file', { method: 'POST', body: form });
}

export function parseResumeText(rawText) {
  return request('/api/v1/parse-resume', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ raw_text: rawText }),
  });
}

export function getNextCandidateId() {
  return request('/api/v1/candidates/next-id');
}

export function checkCandidateId(candidateId, resumeVersion) {
  const q = encodeURIComponent(candidateId || '');
  const v =
    resumeVersion != null && resumeVersion !== ''
      ? `&resume_version=${encodeURIComponent(String(resumeVersion))}`
      : '';
  return request(`/api/v1/candidates/check?candidate_id=${q}${v}`);
}

export function saveResume(payload) {
  return request('/api/v1/ingest-resume', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export function listJobs() {
  return request('/api/v1/jds');
}

export function getJob(id) {
  return request(`/api/v1/jds/${id}`);
}

export function parseJobFile(file) {
  const form = new FormData();
  form.append('file', file);
  return request('/api/v1/parse-jd-file', { method: 'POST', body: form });
}

export function parseJobText(rawText) {
  return request('/api/v1/parse-jd', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ raw_text: rawText }),
  });
}

export function getNextRoleId() {
  return request('/api/v1/roles/next-id');
}

export function checkRoleId(roleId) {
  const q = encodeURIComponent(roleId || '');
  return request(`/api/v1/roles/check?role_id=${q}`);
}

export function saveJob(payload) {
  return request('/api/v1/ingest-jd', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export function updateJob(jdId, payload) {
  return request(`/api/v1/jds/${jdId}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export function createJobVersion(jdId, payload) {
  return request(`/api/v1/jds/${jdId}/versions`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export function patchJobStatus(jdId, status) {
  return request(`/api/v1/jds/${jdId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status }),
  });
}

export function setCandidateScoringResume(candidateId, resumeId) {
  return request(`/api/v1/candidates/${encodeURIComponent(candidateId)}/scoring-resume`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ resume_id: resumeId }),
  });
}

export function setRoleScoringJd(roleId, jdId) {
  return request(`/api/v1/roles/${encodeURIComponent(roleId)}/scoring-jd`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ jd_id: jdId }),
  });
}

export function deleteResumeVersion(resumeId) {
  return request(`/api/v1/resumes/${resumeId}`, { method: 'DELETE' });
}

export function deleteCandidateProfile(candidateId) {
  return request(`/api/v1/candidates/${encodeURIComponent(candidateId)}`, { method: 'DELETE' });
}

export function deleteJdVersion(jdId) {
  return request(`/api/v1/jds/${jdId}`, { method: 'DELETE' });
}

export function deleteRoleOpening(roleId) {
  return request(`/api/v1/roles/${encodeURIComponent(roleId)}`, { method: 'DELETE' });
}

export function matchPair(jdId, resumeId, minSimilarity = 0.75) {
  return request('/api/v1/match', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      jd_id: jdId,
      resume_id: resumeId,
      min_similarity: minSimilarity,
    }),
  });
}

export function rankCandidates(jdId, minSimilarity = 0.75) {
  return request('/api/v1/match-jd', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ jd_id: jdId, min_similarity: minSimilarity }),
  });
}

export function rankJobs(resumeId, minSimilarity = 0.75) {
  return request('/api/v1/match-resume', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ resume_id: resumeId, min_similarity: minSimilarity }),
  });
}

export function getJdSavedMatches(jdId) {
  return request(`/api/v1/jds/${jdId}/matches`);
}

export function rematchJd(jdId, minSimilarityPct = 50) {
  return request(`/api/v1/jds/${jdId}/matches/rematch`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ min_similarity_pct: minSimilarityPct }),
  });
}

export function syncJdMatches(jdId, minSimilarityPct = 50) {
  return request(`/api/v1/jds/${jdId}/matches/sync`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ min_similarity_pct: minSimilarityPct }),
  });
}

export function scoreSavedMatch(matchId) {
  return request(`/api/v1/jd-resume-matches/${matchId}/llm-score`, { method: 'POST' });
}

export function patchJdResumeMatch(matchId, payload) {
  return request(`/api/v1/jd-resume-matches/${matchId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export function getResumeShortlistedMatches(resumeId) {
  return request(`/api/v1/resumes/${resumeId}/shortlisted-matches`);
}

export function getResumeJobMatches(resumeId) {
  return request(`/api/v1/resumes/${resumeId}/job-matches`);
}

export function rematchResumeJobs(resumeId, minSimilarityPct = 50) {
  return request(`/api/v1/resumes/${resumeId}/job-matches/rematch`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ min_similarity_pct: minSimilarityPct }),
  });
}

export function patchResumeJdMatch(matchId, payload) {
  return request(`/api/v1/resume-jd-matches/${matchId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export function scoreResumeJobMatch(matchId) {
  return request(`/api/v1/resume-jd-matches/${matchId}/llm-score`, { method: 'POST' });
}
