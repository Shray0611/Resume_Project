import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { listJobs, listResumes, matchPair, rankCandidates, rankJobs } from '../api/client';
import { yearsLabel } from '../utils/formatProfile';

const SCORE_BAR = 75;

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
        title={`Similarity bar ${mark}%`}
      />
    </div>
  );
}

function clearsBar(score, bar) {
  return Number(score) + 0.001 >= Number(bar);
}

function outOfFive(row) {
  if (row?.final_score != null) return Number(row.final_score).toFixed(1);
  return null;
}

export default function MatchingPage() {
  const [searchParams] = useSearchParams();
  const preselectedJd = searchParams.get('jd') || '';
  const [jobs, setJobs] = useState([]);
  const [resumes, setResumes] = useState([]);
  const [jdId, setJdId] = useState('');
  const [resumeId, setResumeId] = useState('');
  const [loading, setLoading] = useState(false);
  const [scoringId, setScoringId] = useState('');
  const [error, setError] = useState('');
  const [rankings, setRankings] = useState(null);
  const [jobRankings, setJobRankings] = useState(null);
  const [scores, setScores] = useState({});
  const [similarityBar, setSimilarityBar] = useState(50);

  useEffect(() => {
    Promise.all([listJobs(), listResumes()])
      .then(([jobsRes, resumesRes]) => {
        setJobs(jobsRes.jds || []);
        setResumes(resumesRes.resumes || []);
        const pick =
          preselectedJd && jobsRes.jds?.some((j) => j.id === preselectedJd)
            ? preselectedJd
            : jobsRes.jds?.find((j) => j.isScoringVersion)?.id || jobsRes.jds?.[0]?.id;
        if (pick) setJdId(pick);
        const resumePick =
          resumesRes.resumes?.find((r) => r.isScoringVersion)?.id || resumesRes.resumes?.[0]?.id;
        if (resumePick) setResumeId(resumePick);
      })
      .catch((err) => setError(err.message));
  }, [preselectedJd]);

  const runRank = async () => {
    if (!jdId) return;
    setLoading(true);
    setError('');
    setJobRankings(null);
    setScores({});
    try {
      setRankings(await rankCandidates(jdId));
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
    setRankings(null);
    setScores({});
    try {
      setJobRankings(await rankJobs(resumeId));
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const scoreResume = async (targetResumeId, targetJdId) => {
    const key = `${targetJdId}:${targetResumeId}`;
    setScoringId(key);
    setError('');
    try {
      const result = await matchPair(targetJdId, targetResumeId, SCORE_BAR / 100);
      setScores((current) => ({ ...current, [key]: result }));
    } catch (err) {
      setError(err.message);
    } finally {
      setScoringId('');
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
        const cleared = clearsBar(effective, SCORE_BAR);
        const quotes = match.cited_chunks?.length ? match.cited_chunks : (
          match.best_chunk_text ? [{ section: match.best_chunk_type, text: match.best_chunk_text }] : []
        );
        return (
          <div
            key={match.requirement_id}
            className={`rounded-xl border p-3 ${cleared ? 'border-slate-200' : 'border-amber-200 bg-amber-50/40'}`}
          >
            <div className="flex justify-between gap-3 text-sm">
              <p className="font-medium text-slate-800">{match.requirement_text}</p>
              <span className={`shrink-0 font-semibold ${cleared ? 'text-indigo-600' : 'text-amber-700'}`}>
                {match.llm_score != null ? `${match.llm_score} / 5` : `${effective.toFixed(0)}%`}
              </span>
            </div>
            <p className={`text-xs mt-1 ${cleared ? 'text-emerald-700' : 'text-amber-800'}`}>
              {match.explanation || match.evidence}
            </p>
            {quotes.map((chunk, index) => (
              <p key={`${match.requirement_id}-${index}`} className="text-xs text-slate-500 mt-2">
                {chunk.section || 'section'}: {chunk.text}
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
            </div>
          ))}
        </div>
      )}
    </div>
  );

  const visibleRankings = (rankings?.rankings || []).filter((row) =>
    clearsBar(row.similarity_percentage, similarityBar)
  );
  const visibleJobs = (jobRankings?.rankings || []).filter((row) =>
    clearsBar(row.similarity_percentage, similarityBar)
  );

  const shiftBar = (delta) => {
    setSimilarityBar((current) => Math.min(100, Math.max(0, current + delta)));
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-800">Matching engine</h1>
        <p className="text-slate-500 mt-1">
          Years come first, then domain. Technical stays separate. Sales and Marketing stay together. The remaining resumes are ordered by vector closeness. Score runs the 1-to-5 judge on that resume only.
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
                  {resume.name}{(() => {
                    const years = resume.years_experience ?? resume.profile?.years_experience;
                    return years != null ? ` · ${years} years` : '';
                  })()}
                </option>
              ))}
            </select>
          </label>
        </div>
        <div className="text-sm text-slate-600">
          <span className="flex justify-between">
            <span>Similarity bar</span>
            <span className="font-medium text-slate-800">{similarityBar}%</span>
          </span>
          <div className="mt-2 flex items-center gap-3">
            <button
              type="button"
              onClick={() => shiftBar(-5)}
              disabled={similarityBar <= 0}
              className="h-9 w-9 shrink-0 rounded-lg border border-slate-200 text-lg leading-none hover:border-indigo-300 disabled:opacity-40"
              aria-label="Lower similarity bar"
            >
              −
            </button>
            <input
              type="range"
              min="0"
              max="100"
              step="5"
              value={similarityBar}
              onChange={(e) => setSimilarityBar(Number(e.target.value))}
              className="h-2 w-full cursor-pointer accent-indigo-600"
              aria-label="Similarity bar"
            />
            <button
              type="button"
              onClick={() => shiftBar(5)}
              disabled={similarityBar >= 100}
              className="h-9 w-9 shrink-0 rounded-lg border border-slate-200 text-lg leading-none hover:border-indigo-300 disabled:opacity-40"
              aria-label="Raise similarity bar"
            >
              +
            </button>
          </div>
          <span className="mt-1 block text-xs text-slate-400">
            The line is vector closeness. Resumes under it stay hidden. Moving it does not call the scorer.
          </span>
        </div>
        <div className="flex flex-wrap gap-3">
          <button
            onClick={runRank}
            disabled={loading || !jdId}
            className="px-5 py-2.5 bg-indigo-600 text-white rounded-xl font-medium hover:bg-indigo-700 disabled:opacity-50"
          >
            {loading ? 'Searching…' : 'Find similar resumes'}
          </button>
          <button
            onClick={runJobs}
            disabled={loading || !resumeId}
            className="px-5 py-2.5 bg-white border border-slate-200 rounded-xl font-medium hover:border-indigo-300 disabled:opacity-50"
          >
            {loading ? 'Searching…' : 'Find similar jobs'}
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
              {rankings.domain || 'Domain not set'}
              {yearsLabel(rankings.min_years, rankings.max_years) ? ` · ${yearsLabel(rankings.min_years, rankings.max_years)}` : ''}
              {' · '}
              {visibleRankings.length} shown of {rankings.kept_count} after the filters
            </p>
          </div>
          <div className="divide-y divide-slate-100">
            {visibleRankings.map((row) => {
              const key = `${rankings.jd_id}:${row.resume_id}`;
              const scored = scores[key];
              return (
                <div key={row.resume_id} className="p-5">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <p className="font-medium text-slate-800">
                        #{row.rank} {row.candidate_name}
                      </p>
                      <p className="text-xs text-slate-500">
                        {row.domain || 'Domain not set'}
                        {row.years_experience != null ? ` · ${row.years_experience} years` : ' · years not found'}
                      </p>
                    </div>
                    <div className="flex items-center gap-3">
                      <div className="text-right">
                        <p className="text-lg font-semibold text-slate-800">{row.similarity_percentage}%</p>
                        <p className="text-[10px] uppercase tracking-wide text-slate-400">closeness</p>
                      </div>
                      <button
                        type="button"
                        onClick={() => scoreResume(row.resume_id, rankings.jd_id)}
                        disabled={scoringId === key}
                        className="px-4 py-2 rounded-xl bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700 disabled:opacity-50"
                      >
                        {scoringId === key ? 'Scoring…' : scored ? 'Score again' : 'Score'}
                      </button>
                    </div>
                  </div>
                  <div className="mt-3">
                    <ScoreBar value={row.similarity_percentage} bar={similarityBar} />
                  </div>
                  {scored && (
                    <div className="mt-4 rounded-xl bg-slate-50 p-4">
                      <div className="flex justify-between gap-3">
                        <p className="text-sm font-medium text-slate-700">1-to-5 score</p>
                        <p className="text-lg font-semibold text-slate-800">
                          {outOfFive(scored)} / 5
                          <span className="ml-2 text-xs font-normal text-slate-400">{scored.match_percentage}%</span>
                        </p>
                      </div>
                      {renderBreakdown(scored)}
                    </div>
                  )}
                </div>
              );
            })}
            {visibleRankings.length === 0 && (
              <p className="p-5 text-sm text-slate-500">No resume is at or above {similarityBar}% closeness.</p>
            )}
          </div>
          {(rankings.filtered_out || []).length > 0 && (
            <div className="border-t border-slate-100 px-5 py-4">
              <p className="text-xs font-medium uppercase tracking-wide text-slate-400">Filtered out</p>
              <ul className="mt-2 space-y-1 text-sm text-slate-500">
                {rankings.filtered_out.map((row) => (
                  <li key={row.resume_id}>
                    {row.candidate_name}: {row.reason}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {jobRankings && (
        <div className="bg-white border border-slate-200 rounded-2xl overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-100">
            <h2 className="font-semibold text-slate-800">{jobRankings.candidate_name}</h2>
            <p className="text-sm text-slate-500">
              {jobRankings.domain || 'Domain not set'}
              {jobRankings.years_experience != null ? ` · ${jobRankings.years_experience} years` : ''}
              {' · '}
              {visibleJobs.length} shown of {jobRankings.kept_count} after the filters
            </p>
          </div>
          <div className="divide-y divide-slate-100">
            {visibleJobs.map((row) => {
              const key = `${row.jd_id}:${jobRankings.resume_id}`;
              const scored = scores[key];
              return (
                <div key={row.jd_id} className="p-5">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <p className="font-medium text-slate-800">#{row.rank} {row.job_title}</p>
                      <p className="text-xs text-slate-500">
                        {row.company} · {row.domain || 'Domain not set'}
                        {yearsLabel(row.min_years, row.max_years) ? ` · ${yearsLabel(row.min_years, row.max_years)}` : ''}
                      </p>
                    </div>
                    <div className="flex items-center gap-3">
                      <p className="text-lg font-semibold text-slate-800">{row.similarity_percentage}%</p>
                      <button
                        type="button"
                        onClick={() => scoreResume(jobRankings.resume_id, row.jd_id)}
                        disabled={scoringId === key}
                        className="px-4 py-2 rounded-xl bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700 disabled:opacity-50"
                      >
                        {scoringId === key ? 'Scoring…' : scored ? 'Score again' : 'Score'}
                      </button>
                    </div>
                  </div>
                  <div className="mt-3">
                    <ScoreBar value={row.similarity_percentage} bar={similarityBar} />
                  </div>
                  {scored && (
                    <div className="mt-4 rounded-xl bg-slate-50 p-4">
                      <p className="text-lg font-semibold text-slate-800">{outOfFive(scored)} / 5</p>
                      {renderBreakdown(scored)}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
          {(jobRankings.filtered_out || []).length > 0 && (
            <div className="border-t border-slate-100 px-5 py-4">
              <p className="text-xs font-medium uppercase tracking-wide text-slate-400">Filtered out</p>
              <ul className="mt-2 space-y-1 text-sm text-slate-500">
                {jobRankings.filtered_out.map((row) => (
                  <li key={row.jd_id}>{row.job_title}: {row.reason}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
