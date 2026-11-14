import React, { useEffect, useState } from 'react';
import { listJobs, listResumes, matchPair, rankCandidates } from '../api/client';

function ScoreBar({ value }) {
  const pct = Math.max(0, Math.min(100, Number(value) || 0));
  return (
    <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
      <div
        className={`h-full ${pct >= 50 ? 'bg-emerald-500' : 'bg-amber-500'}`}
        style={{ width: `${pct}%` }}
      />
    </div>
  );
}

export default function MatchingPage() {
  const [jobs, setJobs] = useState([]);
  const [resumes, setResumes] = useState([]);
  const [jdId, setJdId] = useState('');
  const [resumeId, setResumeId] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [rankings, setRankings] = useState(null);
  const [pairResult, setPairResult] = useState(null);
  const [expanded, setExpanded] = useState(null);

  useEffect(() => {
    Promise.all([listJobs(), listResumes()])
      .then(([jobsRes, resumesRes]) => {
        setJobs(jobsRes.jds || []);
        setResumes(resumesRes.resumes || []);
        if (jobsRes.jds?.[0]) setJdId(jobsRes.jds[0].id);
        if (resumesRes.resumes?.[0]) setResumeId(resumesRes.resumes[0].id);
      })
      .catch((err) => setError(err.message));
  }, []);

  const runRank = async () => {
    if (!jdId) return;
    setLoading(true);
    setError('');
    setPairResult(null);
    try {
      const result = await rankCandidates(jdId);
      setRankings(result);
      setExpanded(result.rankings?.[0]?.resume_id || null);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const runPair = async () => {
    if (!jdId || !resumeId) return;
    setLoading(true);
    setError('');
    try {
      const result = await matchPair(jdId, resumeId);
      setPairResult(result);
      setRankings(null);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const renderBreakdown = (result) => (
    <div className="mt-4 space-y-3">
      {(result.matches || []).map((match) => (
        <div key={match.requirement_id} className="rounded-xl border border-slate-200 p-3">
          <div className="flex justify-between gap-3 text-sm">
            <p className="font-medium text-slate-800">{match.requirement_text}</p>
            <span className="shrink-0 text-indigo-600 font-semibold">
              {(match.similarity_score * 100).toFixed(1)}%
            </span>
          </div>
          <ScoreBar value={match.similarity_score * 100} />
          <p className="text-xs text-slate-500 mt-2">
            Best chunk ({match.best_chunk_type || 'n/a'}): {match.best_chunk_text}
          </p>
        </div>
      ))}
    </div>
  );

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-800">Matching engine</h1>
        <p className="text-slate-500 mt-1">
          Each JD requirement is scored against the candidate’s embedded chunks with cosine similarity, then rescaled to 0–100%.
        </p>
      </div>

      {error && <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm">{error}</div>}

      <div className="bg-white border border-slate-200 rounded-2xl p-5 space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <label className="text-sm text-slate-600">
            Job description
            <select
              value={jdId}
              onChange={(e) => setJdId(e.target.value)}
              className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
            >
              {jobs.length === 0 && <option value="">No JDs saved</option>}
              {jobs.map((job) => (
                <option key={job.id} value={job.id}>
                  {job.title} · {job.company}
                </option>
              ))}
            </select>
          </label>
          <label className="text-sm text-slate-600">
            Single candidate (optional)
            <select
              value={resumeId}
              onChange={(e) => setResumeId(e.target.value)}
              className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
            >
              {resumes.length === 0 && <option value="">No resumes saved</option>}
              {resumes.map((resume) => (
                <option key={resume.id} value={resume.id}>
                  {resume.name}
                </option>
              ))}
            </select>
          </label>
        </div>
        <div className="flex flex-wrap gap-3">
          <button
            onClick={runRank}
            disabled={loading || !jdId}
            className="px-5 py-2.5 bg-indigo-600 text-white rounded-xl font-medium hover:bg-indigo-700 disabled:opacity-50"
          >
            {loading ? 'Matching…' : 'Rank all candidates'}
          </button>
          <button
            onClick={runPair}
            disabled={loading || !jdId || !resumeId}
            className="px-5 py-2.5 bg-white border border-slate-200 rounded-xl font-medium hover:border-indigo-300 disabled:opacity-50"
          >
            Match selected pair
          </button>
        </div>
      </div>

      {rankings && (
        <div className="bg-white border border-slate-200 rounded-2xl overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-100">
            <h2 className="font-semibold text-slate-800">
              {rankings.job_title} at {rankings.company}
            </h2>
            <p className="text-sm text-slate-500">
              {rankings.candidates_evaluated} candidates · {rankings.passed_count} passed (≥ 50%)
            </p>
          </div>
          <div className="divide-y divide-slate-100">
            {(rankings.rankings || []).map((row) => (
              <div key={row.resume_id} className="p-5">
                <button
                  className="w-full text-left"
                  onClick={() => setExpanded(expanded === row.resume_id ? null : row.resume_id)}
                >
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <p className="font-medium text-slate-800">
                        #{row.rank} {row.candidate_name}
                      </p>
                      <p className="text-xs text-slate-500">
                        {row.matched_requirements}/{row.total_requirements} requirements with ≥ 0.45 similarity
                      </p>
                    </div>
                    <div className="text-right">
                      <p className="text-lg font-semibold text-slate-800">{row.match_percentage}%</p>
                      <span
                        className={`text-[10px] uppercase tracking-wide px-2 py-0.5 rounded-full ${
                          row.passed ? 'bg-emerald-100 text-emerald-700' : 'bg-amber-100 text-amber-700'
                        }`}
                      >
                        {row.passed ? 'Pass' : 'Below bar'}
                      </span>
                    </div>
                  </div>
                  <div className="mt-3">
                    <ScoreBar value={row.match_percentage} />
                  </div>
                </button>
                {expanded === row.resume_id && renderBreakdown(row)}
              </div>
            ))}
          </div>
        </div>
      )}

      {pairResult && (
        <div className="bg-white border border-slate-200 rounded-2xl p-5">
          <div className="flex flex-wrap justify-between gap-3">
            <div>
              <h2 className="font-semibold text-slate-800">{pairResult.candidate_name}</h2>
              <p className="text-sm text-slate-500">
                vs {pairResult.job_title} at {pairResult.company}
              </p>
            </div>
            <div className="text-right">
              <p className="text-2xl font-bold">{pairResult.match_percentage}%</p>
              <p className="text-xs text-slate-500">raw average {pairResult.raw_average}</p>
            </div>
          </div>
          <div className="mt-3">
            <ScoreBar value={pairResult.match_percentage} />
          </div>
          {renderBreakdown(pairResult)}
        </div>
      )}
    </div>
  );
}
