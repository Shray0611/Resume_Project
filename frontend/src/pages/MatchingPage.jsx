import React, { useEffect, useState } from 'react';
import { listJobs, listResumes, matchPair, rankCandidates, rankJobs } from '../api/client';

function ScoreBar({ value, bar = 75 }) {
  const pct = Math.max(0, Math.min(100, Number(value) || 0));
  const mark = Math.max(0, Math.min(100, Number(bar) || 0));
  return (
    <div className="relative h-4">
      <div className="absolute inset-x-0 top-1 h-2 rounded-full bg-slate-100">
        <div
          className={`h-full rounded-full ${pct >= mark ? 'bg-emerald-500' : 'bg-amber-500'}`}
          style={{ width: `${pct}%` }}
        />
      </div>
      <div
        className="absolute top-0 h-4 w-0.5 bg-slate-900"
        style={{ left: `${mark}%` }}
        title={`Pass bar ${mark}%`}
      />
    </div>
  );
}

function clearsBar(score, bar) {
  return Number(score) + 0.001 >= Number(bar);
}

function outOfFive(row) {
  if (row?.final_score != null) return Number(row.final_score).toFixed(1);
  if (row?.llm_score != null) return Number(row.llm_score).toFixed(0);
  return null;
}

export default function MatchingPage() {
  const [jobs, setJobs] = useState([]);
  const [resumes, setResumes] = useState([]);
  const [jdId, setJdId] = useState('');
  const [resumeId, setResumeId] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [rankings, setRankings] = useState(null);
  const [jobRankings, setJobRankings] = useState(null);
  const [pairResult, setPairResult] = useState(null);
  const [expanded, setExpanded] = useState(null);
  const [minSimilarity, setMinSimilarity] = useState(75);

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
    setJobRankings(null);
    try {
      const result = await rankCandidates(jdId, minSimilarity / 100);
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
      const result = await matchPair(jdId, resumeId, minSimilarity / 100);
      setPairResult(result);
      setRankings(null);
      setJobRankings(null);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const runJobs = async () => {
    if (!resumeId) return;
    setLoading(true);
    setError('');
    setPairResult(null);
    setRankings(null);
    try {
      const result = await rankJobs(resumeId, minSimilarity / 100);
      setJobRankings(result);
      setExpanded(result.rankings?.[0]?.jd_id || null);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const renderBreakdown = (result) => (
    <div className="mt-4 space-y-3">
      {result.requirements_average != null && (
        <p className="text-xs text-slate-500">
          Requirements average {Number(result.requirements_average).toFixed(1)} / 5
          {result.green_flags_average == null
            ? '. No green flags, so this is the final score.'
            : `. Green flags average ${Number(result.green_flags_average).toFixed(1)} / 5. Final is the average of those two.`}
        </p>
      )}
      {(result.matches || []).map((match) => {
        const effective = (match.similarity_score || 0) * 100;
        const raw = match.raw_similarity != null ? match.raw_similarity * 100 : null;
        const cleared = clearsBar(effective, minSimilarity);
        const quotes = match.cited_chunks?.length ? match.cited_chunks : (
          match.best_chunk_text ? [{ section: match.best_chunk_type, text: match.best_chunk_text, matched_evidence: '' }] : []
        );
        return (
          <div
            key={match.requirement_id}
            className={`rounded-xl border p-3 ${cleared ? 'border-slate-200' : 'border-amber-200 bg-amber-50/40'}`}
          >
            <div className="flex justify-between gap-3 text-sm">
              <p className="font-medium text-slate-800">{match.requirement_text}</p>
              <span className={`shrink-0 font-semibold ${cleared ? 'text-indigo-600' : 'text-amber-700'}`}>
                {match.llm_score != null ? `${match.llm_score} / 5` : `${effective.toFixed(1)}%`}
              </span>
            </div>
            <ScoreBar value={effective} bar={minSimilarity} />
            <p className={`text-xs mt-1 ${cleared ? 'text-emerald-700' : 'text-amber-800'}`}>
              {cleared ? `Clears the ${minSimilarity}% bar.` : `Under the ${minSimilarity}% bar.`}
              {match.explanation ? ` ${match.explanation}` : ''}
            </p>
            {raw != null && (
              <p className="text-xs text-slate-400 mt-1">
                Vector search placed the closest section at {raw.toFixed(1)}% closeness. The 1–5 score is the match.
              </p>
            )}
            {quotes.map((chunk, index) => (
              <p key={`${match.requirement_id}-${index}`} className="text-xs text-slate-500 mt-2">
                {chunk.section || 'section'}: {chunk.text}
                {chunk.matched_evidence ? ` — ${chunk.matched_evidence}` : ''}
              </p>
            ))}
          </div>
        );
      })}
      {(result.green_flag_matches || []).length > 0 && (
        <div className="space-y-2 pt-2">
          <p className="text-xs font-medium uppercase tracking-wide text-slate-400">Green flags</p>
          {result.green_flag_matches.map((flag) => (
            <div key={flag.green_flag_id || flag.green_flag} className="rounded-xl border border-slate-200 p-3">
              <div className="flex justify-between gap-3 text-sm">
                <p className="font-medium text-slate-800">{flag.green_flag}</p>
                <span className="shrink-0 font-semibold text-indigo-600">{flag.llm_score} / 5</span>
              </div>
              {flag.explanation && <p className="text-xs text-slate-500 mt-1">{flag.explanation}</p>}
              {(flag.cited_chunks || []).map((chunk, index) => (
                <p key={`${flag.green_flag_id}-${index}`} className="text-xs text-slate-500 mt-2">
                  {chunk.section || 'section'}: {chunk.text}
                </p>
              ))}
            </div>
          ))}
        </div>
      )}
    </div>
  );

  const shiftBar = (delta) => {
    setMinSimilarity((current) => Math.min(95, Math.max(50, current + delta)));
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-800">Matching engine</h1>
        <p className="text-slate-500 mt-1">
          Rank candidates for one job, or rank every saved job for one candidate. Vector search finds the closest resume sections, then each requirement and green flag is scored from 1 to 5. A 5 is 100% on the bar. The pass bar starts at 75%.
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
            Candidate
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
        <div className="text-sm text-slate-600">
          <span className="flex justify-between">
            <span>Pass bar</span>
            <span className="font-medium text-slate-800">{minSimilarity}%</span>
          </span>
          <div className="mt-2 flex items-center gap-3">
            <button
              type="button"
              onClick={() => shiftBar(-5)}
              disabled={minSimilarity <= 50}
              className="h-9 w-9 shrink-0 rounded-lg border border-slate-200 text-lg leading-none hover:border-indigo-300 disabled:opacity-40"
              aria-label="Lower similarity bar"
            >
              −
            </button>
            <input
              type="range"
              min="50"
              max="95"
              step="5"
              value={minSimilarity}
              onChange={(e) => setMinSimilarity(Number(e.target.value))}
              className="h-2 w-full cursor-pointer accent-indigo-600"
              aria-label="Similarity bar"
            />
            <button
              type="button"
              onClick={() => shiftBar(5)}
              disabled={minSimilarity >= 95}
              className="h-9 w-9 shrink-0 rounded-lg border border-slate-200 text-lg leading-none hover:border-indigo-300 disabled:opacity-40"
              aria-label="Raise similarity bar"
            >
              +
            </button>
          </div>
          <span className="mt-1 block text-xs text-slate-400">
            The black line is this bar. A score of 4 out of 5 is 80%. Drag the bar, or use − and +. The scores stay the same. Who passes changes right away.
          </span>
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
            onClick={runJobs}
            disabled={loading || !resumeId}
            className="px-5 py-2.5 bg-white border border-slate-200 rounded-xl font-medium hover:border-indigo-300 disabled:opacity-50"
          >
            {loading ? 'Matching…' : 'Find best jobs'}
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
              {rankings.candidates_evaluated} candidates · {(rankings.rankings || []).filter((row) => clearsBar(row.match_percentage, minSimilarity)).length} passed (≥ {minSimilarity}%)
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
                        {(row.matches || []).filter((match) => clearsBar((match.similarity_score || 0) * 100, minSimilarity)).length}/{row.total_requirements} requirements cleared the bar
                      </p>
                    </div>
                    <div className="text-right">
                      <p className="text-lg font-semibold text-slate-800">{outOfFive(row) ? `${outOfFive(row)} / 5` : `${row.match_percentage}%`}</p>
                      <p className="text-xs text-slate-400">{row.match_percentage}%</p>
                      <span
                        className={`text-[10px] uppercase tracking-wide px-2 py-0.5 rounded-full ${
                          clearsBar(row.match_percentage, minSimilarity) ? 'bg-emerald-100 text-emerald-700' : 'bg-amber-100 text-amber-700'
                        }`}
                      >
                        {clearsBar(row.match_percentage, minSimilarity) ? 'Pass' : 'Below bar'}
                      </span>
                    </div>
                  </div>
                  <div className="mt-3">
                    <ScoreBar value={row.match_percentage} bar={minSimilarity} />
                  </div>
                </button>
                {expanded === row.resume_id && renderBreakdown(row)}
              </div>
            ))}
          </div>
        </div>
      )}

      {jobRankings && (
        <div className="bg-white border border-slate-200 rounded-2xl overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-100">
            <h2 className="font-semibold text-slate-800">{jobRankings.candidate_name}</h2>
            <p className="text-sm text-slate-500">
              {jobRankings.jobs_evaluated} jobs · {(jobRankings.rankings || []).filter((row) => clearsBar(row.match_percentage, minSimilarity)).length} passed (≥ {minSimilarity}%)
            </p>
          </div>
          <div className="divide-y divide-slate-100">
            {(jobRankings.rankings || []).map((row) => (
              <div key={row.jd_id} className="p-5">
                <button
                  className="w-full text-left"
                  onClick={() => setExpanded(expanded === row.jd_id ? null : row.jd_id)}
                >
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <p className="font-medium text-slate-800">
                        #{row.rank} {row.job_title}
                      </p>
                      <p className="text-xs text-slate-500">
                        {row.company} · {(row.matches || []).filter((match) => clearsBar((match.similarity_score || 0) * 100, minSimilarity)).length}/{row.total_requirements} requirements cleared the bar
                      </p>
                    </div>
                    <div className="text-right">
                      <p className="text-lg font-semibold text-slate-800">{outOfFive(row) ? `${outOfFive(row)} / 5` : `${row.match_percentage}%`}</p>
                      <p className="text-xs text-slate-400">{row.match_percentage}%</p>
                      <span
                        className={`text-[10px] uppercase tracking-wide px-2 py-0.5 rounded-full ${
                          clearsBar(row.match_percentage, minSimilarity) ? 'bg-emerald-100 text-emerald-700' : 'bg-amber-100 text-amber-700'
                        }`}
                      >
                        {clearsBar(row.match_percentage, minSimilarity) ? 'Pass' : 'Below bar'}
                      </span>
                    </div>
                  </div>
                  <div className="mt-3">
                    <ScoreBar value={row.match_percentage} bar={minSimilarity} />
                  </div>
                </button>
                {expanded === row.jd_id && renderBreakdown(row)}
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
              <p className="text-2xl font-bold">{outOfFive(pairResult) ? `${outOfFive(pairResult)} / 5` : `${pairResult.match_percentage}%`}</p>
              <p className="text-xs text-slate-400">{pairResult.match_percentage}%</p>
              <p className={`text-xs font-medium ${clearsBar(pairResult.match_percentage, minSimilarity) ? 'text-emerald-700' : 'text-amber-700'}`}>
                {clearsBar(pairResult.match_percentage, minSimilarity) ? 'Pass' : 'Below bar'} at {minSimilarity}%
              </p>
            </div>
          </div>
          <div className="mt-3">
            <ScoreBar value={pairResult.match_percentage} bar={minSimilarity} />
          </div>
          {renderBreakdown(pairResult)}
        </div>
      )}
    </div>
  );
}
