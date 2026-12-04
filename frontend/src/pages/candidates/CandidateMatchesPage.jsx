import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { ChevronDown, ChevronUp, Eye, RefreshCw, Sparkles, X } from 'lucide-react';
import {
  getJob,
  getResume,
  getResumeJobMatches,
  patchJdResumeMatch,
  patchResumeJdMatch,
  rematchResumeJobs,
  scoreResumeJobMatch,
} from '../../api/client';
import CandidateParseLoading from '../../components/CandidateParseLoading';
import CandidateDetailTabs from '../../components/candidateDetail/CandidateDetailTabs';
import { llmFitSummaryLine, llmRowNarrative } from '../../utils/llmMatchDisplay';
import { Banner, Button, ScrollPage, cn } from '../../components/ui';

function scoresFromSaved(saved) {
  const next = {};
  for (const row of saved?.matches || []) {
    if (row.llmBreakdown && row.llmScore != null && row.origin !== 'role') next[row.id] = row.llmBreakdown;
  }
  return next;
}

function scoreClass(score) {
  const s = Number(score);
  if (Number.isNaN(s)) return 'border-border text-muted-foreground';
  if (s >= 4) return 'border-success/45 bg-success/12 text-success';
  if (s >= 3) return 'border-border bg-card text-foreground';
  if (s >= 2) return 'border-warning/40 bg-warning/10 text-warning';
  return 'border-destructive/30 bg-destructive/8 text-destructive';
}

function ScorePill({ score }) {
  const s = Number(score);
  const main = Number.isNaN(s) ? '—' : Number.isInteger(s) ? String(s) : s.toFixed(1);
  return (
    <span className={cn('inline-flex items-baseline gap-0.5 rounded-lg border px-2 py-0.5 font-mono tnum', scoreClass(score))}>
      <span className="text-sm font-semibold">{main}</span>
      <span className="text-[10px] text-muted-foreground">/5</span>
    </span>
  );
}

function JobPreview({ jdId, onClose }) {
  const [job, setJob] = useState(null);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    if (!jdId) return;
    setLoading(true);
    getJob(jdId)
      .then(setJob)
      .finally(() => setLoading(false));
  }, [jdId]);
  if (!jdId) return null;
  const reqs = job?.requirements || job?.requirement_texts || [];
  return (
    <aside className="flex h-full min-h-0 w-full max-w-xl flex-col border-l border-border bg-card shadow-xl">
      <div className="flex items-center justify-between border-b border-border px-4 py-3">
        <p className="text-sm font-semibold">Role preview</p>
        <button type="button" onClick={onClose} className="rounded-lg p-1 hover:bg-gray-300" aria-label="Close">
          <X className="size-4" />
        </button>
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto p-4">
        {loading ? (
          <CandidateParseLoading variant="panel" mode="profile" title="Loading role" />
        ) : job ? (
          <div className="space-y-4">
            <div>
              <h2 className="text-xl font-semibold">{job.title}</h2>
              <p className="text-sm text-muted-foreground">{job.company}</p>
              <p className="mt-1 text-xs text-muted-foreground">{job.domain || '—'}</p>
            </div>
            {job.summary || job.description ? (
              <p className="text-sm leading-relaxed text-muted-foreground">{job.summary || job.description}</p>
            ) : null}
            {Array.isArray(reqs) && reqs.length > 0 ? (
              <ul className="space-y-2">
                {reqs.map((req, i) => (
                  <li key={req.id || i} className="rounded-lg border border-border px-3 py-2 text-sm">
                    {typeof req === 'string' ? req : req.text}
                  </li>
                ))}
              </ul>
            ) : null}
            <Link to={`/roles/${job.id}`} className="inline-block text-sm font-medium underline-offset-2 hover:underline">
              Open full role
            </Link>
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">Role not found.</p>
        )}
      </div>
    </aside>
  );
}

export default function CandidateMatchesPage() {
  const { candidateId: resumeId } = useParams();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const view = searchParams.get('view') === 'shortlist' ? 'shortlist' : 'matches';
  const [resume, setResume] = useState(null);
  const [data, setData] = useState(null);
  const [bar, setBar] = useState(50);
  const [loading, setLoading] = useState(true);
  const [matchBusy, setMatchBusy] = useState(false);
  const [error, setError] = useState('');
  const [previewJdId, setPreviewJdId] = useState(null);
  const [expandedId, setExpandedId] = useState(null);
  const [llmScores, setLlmScores] = useState({});
  const [llmLoading, setLlmLoading] = useState('');

  const load = useCallback(async () => {
    const [person, saved] = await Promise.all([getResume(resumeId), getResumeJobMatches(resumeId)]);
    setResume(person);
    setData(saved);
    setBar(saved.match_similarity_bar ?? 50);
    setLlmScores(scoresFromSaved(saved));
  }, [resumeId]);

  useEffect(() => {
    setLoading(true);
    setError('');
    load()
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [load]);

  const runMatch = async () => {
    setMatchBusy(true);
    setError('');
    try {
      const saved = await rematchResumeJobs(resumeId, bar);
      setData(saved);
      setLlmScores(scoresFromSaved(saved));
      setBar(saved.match_similarity_bar ?? bar);
    } catch (err) {
      setError(err.message);
    } finally {
      setMatchBusy(false);
    }
  };

  const toggleShortlist = async (match) => {
    try {
      const patch = match.origin === 'role' ? patchJdResumeMatch : patchResumeJdMatch;
      await patch(match.id, { shortlisted: !match.shortlisted });
      await load();
    } catch (err) {
      setError(err.message);
    }
  };

  const scoreWithLlm = async (match) => {
    setLlmLoading(match.id);
    setExpandedId(match.id);
    setError('');
    try {
      const saved = await scoreResumeJobMatch(match.id);
      setLlmScores((s) => ({ ...s, [match.id]: saved.llmBreakdown }));
    } catch (err) {
      setError(err.message);
    } finally {
      setLlmLoading('');
    }
  };

  const matches = data?.matches || [];
  const shortlisted = matches.filter((m) => m.shortlisted);
  const cross = data?.cross_shortlist || [];
  const visible = view === 'shortlist' ? [...shortlisted, ...cross] : matches;
  const barDirty = data != null && bar !== (data.match_similarity_bar ?? 50);

  if (loading) {
    return (
      <ScrollPage>
        <p className="text-sm text-muted-foreground">Loading matches…</p>
      </ScrollPage>
    );
  }

  return (
    <div className="flex h-full min-h-0">
      <ScrollPage className="min-h-0 flex-1 max-w-none space-y-4">
        <p className="text-xs text-muted-foreground">
          <Link to="/candidates" className="hover:text-foreground">Candidates</Link>
          <span className="mx-1.5">›</span>
          <span className="text-foreground">{resume?.name}</span>
        </p>
        {error ? <Banner variant="error">{error}</Banner> : null}
        <header>
          <h1 className="title-type text-2xl font-semibold">{resume?.name}</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {resume?.headline || resume?.domain || 'Candidate'}
            <span className="ml-2 font-mono text-xs tnum">{resume?.resumeCode}</span>
          </p>
        </header>
        <CandidateDetailTabs
          active={view}
          matchCount={matches.length}
          shortlistCount={shortlisted.length + cross.length}
          onChange={(next) => {
            if (next === 'profile') navigate(`/candidates/${resumeId}`);
            else if (next === 'shortlist') navigate(`/candidates/${resumeId}/matches?view=shortlist`);
            else navigate(`/candidates/${resumeId}/matches`);
          }}
        />
        <section className="rounded-xl border border-border bg-gray-100 p-4">
          <div className="flex items-center justify-between text-sm">
            <span className="text-muted-foreground">Similarity bar</span>
            <span className="font-mono font-semibold tnum">{bar}%</span>
          </div>
          <input
            type="range"
            min={0}
            max={100}
            step={5}
            value={bar}
            disabled={matchBusy}
            onChange={(e) => setBar(Number(e.target.value))}
            className="mt-2 h-2 w-full cursor-pointer accent-foreground"
          />
          <p className="mt-2 text-xs text-muted-foreground">
            Roles at or above this closeness are saved when you run Match or Re-match. This list is separate from role → candidate matching.
          </p>
          {barDirty ? <p className="mt-2 text-xs text-warning">Bar changed — run Re-match to refresh saved roles.</p> : null}
        </section>
        <section className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-muted-foreground">
            <span className="font-mono font-semibold text-foreground tnum">{visible.length}</span>{' '}
            {view === 'shortlist' ? 'shortlisted roles' : 'saved role matches'}
          </p>
          <Button variant="primary" size="sm" icon={<RefreshCw className={cn('size-3.5', matchBusy && 'animate-spin')} />} disabled={matchBusy} onClick={runMatch}>
            {matches.length === 0 ? 'Run match' : 'Re-match'}
          </Button>
        </section>
        <div className="relative space-y-3 pb-8">
          {matchBusy ? (
            <div className="rounded-xl border border-border bg-card p-4">
              <CandidateParseLoading variant="panel" mode="match" title="Finding roles for this candidate" />
            </div>
          ) : null}
          {!matchBusy && visible.length === 0 ? (
            <div className="rounded-xl border border-border bg-card px-4 py-12 text-center text-sm text-muted-foreground">
              {view === 'shortlist'
                ? 'No shortlisted roles yet. Shortlist from Matches, or a role can shortlist this candidate.'
                : 'No saved role matches yet. Set the bar and run match.'}
            </div>
          ) : null}
          {!matchBusy &&
            visible.map((match) => {
              const llm = llmScores[match.id];
              const expanded = expandedId === match.id;
              const ownsScore = match.origin !== 'role';
              return (
                <article key={`${match.origin}-${match.id}`} className={cn('rounded-xl border border-border bg-card p-4', match.shortlisted && 'ring-1 ring-success/40')}>
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-xs text-muted-foreground">#{match.rank}</span>
                        <h2 className="text-lg font-semibold">{match.jobTitle}</h2>
                        {match.shortlisted ? (
                          <span className="rounded-md border border-success/40 bg-success/10 px-2 py-0.5 text-[10px] font-semibold uppercase text-success">Shortlisted</span>
                        ) : null}
                      </div>
                      <p className="mt-0.5 text-xs text-muted-foreground">
                        {match.company}
                        {match.domain ? ` · ${match.domain}` : ''}
                        {match.jdCode ? ` · ${match.jdCode}` : ''}
                      </p>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="text-2xl font-semibold tnum">{match.similarityPercentage}%</p>
                      {ownsScore && llm?.final_score != null ? <ScorePill score={llm.final_score} /> : null}
                      <Button variant={match.shortlisted ? 'primary' : 'outline'} size="sm" onClick={() => toggleShortlist(match)}>
                        {match.shortlisted ? 'Unshortlist' : 'Shortlist'}
                      </Button>
                      <Button variant="outline" size="sm" icon={<Eye className="size-3.5" />} onClick={() => setPreviewJdId(match.jdId)}>
                        Preview
                      </Button>
                      {ownsScore ? (
                        <Button variant="outline" size="sm" icon={<Sparkles className="size-3.5" />} disabled={llmLoading === match.id} onClick={() => scoreWithLlm(match)}>
                          {llmLoading === match.id ? 'Scoring…' : 'Score with LLM'}
                        </Button>
                      ) : (
                        <span className="text-[10px] uppercase text-muted-foreground">From role shortlist</span>
                      )}
                      {ownsScore ? (
                        <button type="button" className="rounded-lg border border-border p-2" onClick={() => setExpandedId(expanded ? null : match.id)} aria-label="Expand">
                          {expanded ? <ChevronUp className="size-4" /> : <ChevronDown className="size-4" />}
                        </button>
                      ) : null}
                    </div>
                  </div>
                  {expanded && ownsScore ? (
                    <div className="mt-4 space-y-3 border-t border-border pt-4">
                      {llmLoading === match.id ? (
                        <CandidateParseLoading variant="panel" mode="parse" title="Scoring this role for the candidate" />
                      ) : llm ? (
                        <>
                          <p className="text-sm text-muted-foreground">{llmFitSummaryLine(llm)}</p>
                          <ul className="divide-y divide-border rounded-xl border border-border px-3">
                            {(llm.matches || []).map((row) => (
                              <li key={row.requirement_id} className="flex items-start justify-between gap-3 py-3">
                                <div>
                                  <p className="text-sm font-medium">{row.requirement_text}</p>
                                  <p className="mt-1 text-xs text-muted-foreground">{llmRowNarrative(row)}</p>
                                </div>
                                <ScorePill score={row.llm_score} />
                              </li>
                            ))}
                          </ul>
                        </>
                      ) : (
                        <p className="text-sm text-muted-foreground">Run Score with LLM to see how this role fits the resume.</p>
                      )}
                    </div>
                  ) : null}
                </article>
              );
            })}
        </div>
      </ScrollPage>
      {previewJdId ? <JobPreview jdId={previewJdId} onClose={() => setPreviewJdId(null)} /> : null}
    </div>
  );
}