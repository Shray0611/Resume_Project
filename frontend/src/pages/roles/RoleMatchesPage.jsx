import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { ChevronDown, ChevronUp, Eye, RefreshCw, Sparkles, X } from 'lucide-react';
import {
  getJob,
  getJdSavedMatches,
  getResume,
  listJobs,
  patchJdResumeMatch,
  patchResumeJdMatch,
  scoreSavedMatch,
  patchJobStatus,
  rematchJd,
} from '../../api/client';
import CandidateParseLoading from '../../components/CandidateParseLoading';
import CandidatePreviewContent from '../../components/candidateDetail/CandidatePreviewContent';
import RoleDetailHeader from '../../components/roleDetail/RoleDetailHeader';
import RoleDetailTabs from '../../components/roleDetail/RoleDetailTabs';
import RoleVersionPickDialog from '../../components/roleDetail/RoleVersionPickDialog';
import { navigateRoleTab } from '../../components/roleDetail/roleTabNavigation';
import { llmFitSummaryLine, llmRowNarrative } from '../../utils/llmMatchDisplay';
import { isRoleOpen, roleId as roleCode, roleVersion } from '../../utils/roleHelpers';
import { Banner, Button, ScrollPage, cn } from '../../components/ui';

function scoresFromSaved(saved) {
  const next = {};
  for (const row of saved?.matches || []) {
    if (row.llmBreakdown && row.llmScore != null) next[row.id] = row.llmBreakdown;
  }
  return next;
}

function SimilarityBarControl({ value, onChange, disabled }) {
  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between text-sm">
        <span className="text-muted-foreground">Similarity bar</span>
        <span className="font-mono font-semibold text-foreground tnum">{value}%</span>
      </div>
      <div className="flex items-center gap-3">
        <button
          type="button"
          disabled={disabled || value <= 0}
          onClick={() => onChange(Math.max(0, value - 5))}
          className="flex size-9 shrink-0 items-center justify-center rounded-lg border border-border text-lg hover:bg-gray-300 disabled:opacity-40"
        >
          −
        </button>
        <input
          type="range"
          min={0}
          max={100}
          step={5}
          value={value}
          disabled={disabled}
          onChange={(e) => onChange(Number(e.target.value))}
          className="h-2 w-full cursor-pointer accent-foreground"
        />
        <button
          type="button"
          disabled={disabled || value >= 100}
          onClick={() => onChange(Math.min(100, value + 5))}
          className="flex size-9 shrink-0 items-center justify-center rounded-lg border border-border text-lg hover:bg-gray-300 disabled:opacity-40"
        >
          +
        </button>
      </div>
      <p className="text-xs text-muted-foreground">
        Candidates at or above this vector closeness are saved when you run Match or Re-match.
      </p>
    </div>
  );
}

function ClosenessBar({ pct, bar }) {
  const v = Math.max(0, Math.min(100, Number(pct) || 0));
  const mark = Math.max(0, Math.min(100, Number(bar) || 0));
  return (
    <div className="relative mt-2 h-3 w-full max-w-xs">
      <div className="absolute inset-x-0 top-0.5 h-1.5 rounded-full bg-gray-400">
        <div
          className={cn('h-full rounded-full', v >= mark ? 'bg-success' : 'bg-warning')}
          style={{ width: `${v}%` }}
        />
      </div>
      <div className="absolute top-0 h-3 w-px bg-foreground" style={{ left: `${mark}%` }} />
    </div>
  );
}

function vectorStrengthLabel(pct, bar) {
  const v = Number(pct) || 0;
  if (v >= 85) return { label: 'Strong', tone: 'success' };
  if (v >= 70) return { label: 'Good', tone: 'neutral' };
  if (v >= bar) return { label: 'Fair', tone: 'neutral' };
  return { label: 'Below bar', tone: 'warning' };
}

function llmStrengthLabel(finalScore) {
  const s = Number(finalScore);
  if (Number.isNaN(s)) return null;
  if (s >= 4.2) return { label: 'Strong', tone: 'success' };
  if (s >= 3.5) return { label: 'Good', tone: 'neutral' };
  return { label: 'Moderate', tone: 'warning' };
}

function llmScoreBoxClass(score, variant = 'default') {
  const s = Number(score);
  if (Number.isNaN(s)) return 'border-border bg-muted/40 text-muted-foreground';
  if (s >= 4) {
    return variant === 'green'
      ? 'border-emerald-500/45 bg-emerald-500/12 text-emerald-700 dark:text-emerald-300'
      : 'border-success/45 bg-success/12 text-success';
  }
  if (s >= 3) return 'border-border bg-card text-foreground shadow-sm';
  if (s >= 2) return 'border-warning/40 bg-warning/10 text-warning';
  return 'border-destructive/30 bg-destructive/8 text-destructive';
}

function LlmScoreCompact({ score, variant = 'default' }) {
  const s = Number(score);
  const main = Number.isNaN(s) ? '—' : Number.isInteger(s) ? String(s) : s.toFixed(1);
  return (
    <span
      className={cn(
        'inline-flex shrink-0 items-baseline gap-0.5 rounded-lg border px-2 py-0.5 font-mono tnum',
        llmScoreBoxClass(score, variant),
      )}
      aria-label={Number.isNaN(s) ? 'No score' : `Score ${main} out of 5`}
    >
      <span className="text-sm font-semibold leading-none">{main}</span>
      <span className="text-[10px] font-normal text-muted-foreground">/5</span>
    </span>
  );
}

function LlmScoreRow({ title, row, scoreVariant = 'default' }) {
  const narrative = llmRowNarrative(row);
  return (
    <li className="grid grid-cols-1 gap-x-4 gap-y-1.5 border-b border-border py-3 last:border-b-0 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-start">
      <p className="text-sm font-medium leading-snug text-foreground sm:col-start-1 sm:row-start-1">{title}</p>
      <div className="sm:col-start-2 sm:row-start-1 sm:justify-self-end">
        <LlmScoreCompact score={row.llm_score} variant={scoreVariant} />
      </div>
      {narrative ? (
        <p className="text-xs leading-relaxed text-muted-foreground sm:col-span-2">{narrative}</p>
      ) : null}
    </li>
  );
}

function StrengthBadge({ label, tone }) {
  const cls =
    tone === 'success'
      ? 'border-success/50 bg-success/15 text-success'
      : tone === 'warning'
        ? 'border-warning/50 bg-warning/15 text-warning'
        : 'border-border bg-muted text-foreground';
  return (
    <span className={cn('rounded-md border px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide', cls)}>
      {label}
    </span>
  );
}

function LlmBreakdown({ result, llmScoring }) {
  if (llmScoring) {
    return (
      <div className="mt-4 border-t border-border pt-4">
        <CandidateParseLoading variant="panel" mode="parse" title="Scoring requirements with LLM" />
      </div>
    );
  }
  if (!result) {
    return (
      <p className="mt-4 border-t border-border pt-4 text-sm text-muted-foreground">
        Run <span className="font-medium text-foreground">Score with LLM</span> to see per-requirement scores (not
        saved).
      </p>
    );
  }
  const reqs = result.matches || [];
  const total = result.total_requirements || reqs.length;
  const llmStrength = llmStrengthLabel(result.final_score);
  const greens = result.green_flag_matches || [];
  return (
    <div className="mt-4 space-y-4 border-t border-border pt-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-gray-200/35 px-4 py-3">
        <div className="flex min-w-0 flex-wrap items-center gap-2">
          {llmStrength ? <StrengthBadge {...llmStrength} /> : null}
          <span className="text-xs text-muted-foreground">LLM · not saved</span>
        </div>
        <LlmScoreCompact score={result.final_score} />
      </div>
      <p className="text-sm leading-relaxed text-muted-foreground">{llmFitSummaryLine(result)}</p>

      <div className="rounded-xl border border-border bg-card px-4 py-1">
        <p className="border-b border-border py-2.5 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
          Requirements · {reqs.length || total}
        </p>
        <ul>
          {reqs.map((r) => (
            <LlmScoreRow key={r.requirement_id} title={r.requirement_text} row={r} />
          ))}
        </ul>
      </div>

      {greens.length > 0 ? (
        <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/[0.03] px-4 py-1">
          <p className="border-b border-emerald-500/15 py-2.5 text-xs font-semibold uppercase tracking-wide text-emerald-700 dark:text-emerald-400">
            Green flags · {greens.length}
          </p>
          <ul>
            {greens.map((g) => (
              <LlmScoreRow key={g.green_flag_id} title={g.green_flag} row={g} scoreVariant="green" />
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  );
}

function PreviewPanel({ resumeId, onClose }) {
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!resumeId) return;
    setLoading(true);
    setDetail(null);
    getResume(resumeId)
      .then(setDetail)
      .finally(() => setLoading(false));
  }, [resumeId]);

  if (!resumeId) return null;

  return (
    <aside className="flex h-full min-h-0 w-full max-w-xl flex-col border-l border-border bg-card shadow-xl">
      <div className="flex shrink-0 items-center justify-between border-b border-border px-4 py-3">
        <p className="text-sm font-semibold text-foreground">Candidate preview</p>
        <button type="button" onClick={onClose} className="rounded-lg p-1 hover:bg-gray-300" aria-label="Close">
          <X className="size-4" />
        </button>
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto px-4 pt-4">
        {loading ? (
          <CandidateParseLoading variant="panel" mode="profile" />
        ) : detail ? (
          <CandidatePreviewContent detail={detail} />
        ) : (
          <p className="text-sm text-muted-foreground">Profile not found.</p>
        )}
      </div>
    </aside>
  );
}

export default function RoleMatchesPage() {
  const { roleId: jdId } = useParams();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const view = searchParams.get('view') === 'shortlist' ? 'shortlist' : 'matches';
  const [job, setJob] = useState(null);
  const [allJds, setAllJds] = useState([]);
  const [data, setData] = useState(null);
  const [statusOpen, setStatusOpen] = useState(false);
  const [jdMenuOpen, setJdMenuOpen] = useState(false);
  const [versionPick, setVersionPick] = useState(false);
  const [bar, setBar] = useState(50);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [previewResumeId, setPreviewResumeId] = useState(null);
  const [expandedId, setExpandedId] = useState(null);
  const [llmScores, setLlmScores] = useState({});
  const [llmLoading, setLlmLoading] = useState('');
  const [matchBusy, setMatchBusy] = useState(false);
  const savedBar = data?.match_similarity_bar ?? 50;
  const barDirty = data != null && bar !== savedBar;

  const load = useCallback(async () => {
    const [jdDetail, saved, list] = await Promise.all([
      getJob(jdId),
      getJdSavedMatches(jdId),
      listJobs(),
    ]);
    setJob(jdDetail);
    setAllJds(list.jds || []);
    const barValue = saved.match_similarity_bar != null ? saved.match_similarity_bar : 50;
    setBar(barValue);
    setData(saved);
    setLlmScores(scoresFromSaved(saved));
  }, [jdId]);

  const versions = useMemo(() => {
    if (!job) return [];
    const key = roleCode(job);
    return allJds
      .filter((j) => roleCode(j) === key)
      .sort((a, b) => roleVersion(b) - roleVersion(a));
  }, [allJds, job]);

  const toggleStatus = async () => {
    if (!job) return;
    const next = isRoleOpen(job) ? 'closed' : 'open';
    try {
      const updated = await patchJobStatus(job.id, next);
      setJob(updated);
    } catch (err) {
      setError(err.message);
    } finally {
      setStatusOpen(false);
    }
  };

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
      const saved = await rematchJd(jdId, bar);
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
      const patch = match.origin === 'candidate' ? patchResumeJdMatch : patchJdResumeMatch;
      await patch(match.id, { shortlisted: !match.shortlisted });
      await load();
    } catch (err) {
      setError(err.message);
    }
  };

  const scoreWithLlm = async (match) => {
    const key = match.id;
    setLlmLoading(key);
    setExpandedId(key);
    setError('');
    try {
      const saved = await scoreSavedMatch(key);
      const breakdown = saved.llmBreakdown || null;
      setLlmScores((s) => ({ ...s, [key]: breakdown }));
      setData((prev) => {
        if (!prev?.matches) return prev;
        return {
          ...prev,
          matches: prev.matches.map((row) =>
            row.id === key
              ? { ...row, llmScore: saved.llmScore, llmBreakdown: breakdown, llmScoredAt: saved.llmScoredAt }
              : row,
          ),
        };
      });
    } catch (err) {
      setError(err.message);
    } finally {
      setLlmLoading('');
    }
  };

  const matches = data?.matches || [];
  const shortlisted = matches.filter((m) => m.shortlisted);
  const crossShortlist = data?.cross_shortlist || [];
  const visibleMatches = view === 'shortlist' ? [...shortlisted, ...crossShortlist] : matches;

  const tabActive = view === 'shortlist' ? 'shortlist' : 'matches';
  const matchCount = matches.length;
  const shortlistCount = shortlisted.length + crossShortlist.length;
  const matchesQuery = view === 'shortlist' ? '?view=shortlist' : '';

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
          <Link to="/roles" className="hover:text-foreground">
            Roles
          </Link>
          <span className="mx-1.5 text-border">›</span>
          <span className="text-foreground">{job?.title}</span>
        </p>

        {error && <Banner variant="error">{error}</Banner>}

        {job ? (
          <RoleDetailHeader
            job={job}
            versions={versions}
            onNavigateJd={(id) => navigate(`/roles/${id}/matches${matchesQuery}`)}
            statusOpen={statusOpen}
            onStatusOpenChange={setStatusOpen}
            onToggleStatus={toggleStatus}
            jdMenuOpen={jdMenuOpen}
            onJdMenuOpenChange={setJdMenuOpen}
            onRoleSetup={() => setVersionPick(true)}
            showMatchLink={false}
          />
        ) : null}

        <RoleDetailTabs
          active={tabActive}
          matchCount={matchCount}
          shortlistCount={shortlistCount}
          onChange={(next) => navigateRoleTab(navigate, jdId, next)}
        />

        <section className="rounded-xl border border-border bg-gray-100 p-4">
          <SimilarityBarControl value={bar} onChange={setBar} disabled={matchBusy} />
          {barDirty && (
            <p className="mt-2 text-xs text-warning">Bar changed — run Re-match to refresh saved candidates.</p>
          )}
        </section>

        <section className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-muted-foreground">
            <span className="font-mono font-semibold text-foreground tnum">{visibleMatches.length}</span>{' '}
            {view === 'shortlist' ? 'shortlisted' : 'saved matches'}
            {shortlisted.length > 0 && (
              <span>
                {' '}
                · <span className="tnum">{shortlisted.length}</span> shortlisted
              </span>
            )}
            {matchBusy && <span className="ml-2 text-xs">Matching…</span>}
          </p>
          <div className="flex flex-wrap gap-2">
            {matches.length === 0 && view === 'matches' ? (
              <Button
                variant="primary"
                size="sm"
                icon={<RefreshCw className={cn('size-3.5', matchBusy && 'animate-spin')} />}
                disabled={matchBusy}
                onClick={runMatch}
              >
                Run match
              </Button>
            ) : (
              <Button
                variant="primary"
                size="sm"
                icon={<RefreshCw className={cn('size-3.5', matchBusy && 'animate-spin')} />}
                disabled={matchBusy}
                onClick={runMatch}
              >
                Re-match
              </Button>
            )}
          </div>
        </section>

        <div className="relative mt-4 space-y-3 pb-8">
          {matchBusy && (
            <div className="absolute inset-0 z-10 flex min-h-[280px] items-start justify-center rounded-xl bg-background/80 px-4 pt-8 backdrop-blur-[1px]">
              <div className="w-full max-w-lg">
                <CandidateParseLoading variant="panel" mode="match" />
              </div>
            </div>
          )}
          {visibleMatches.length === 0 && !matchBusy ? (
            <div className="rounded-xl border border-border bg-card px-4 py-12 text-center">
              <p className="text-sm text-muted-foreground">
                {view === 'shortlist'
                  ? 'No shortlisted candidates yet. Shortlist from Matches after you run match.'
                  : matches.length === 0
                    ? 'No saved matches yet. Set the similarity bar and run match to rank candidates.'
                    : `No shortlisted candidates at ${bar}%.`}
              </p>
              {view !== 'shortlist' && matches.length === 0 && (
                <Button className="mt-4" variant="primary" onClick={runMatch} disabled={matchBusy}>
                  Run match
                </Button>
              )}
            </div>
          ) : visibleMatches.length > 0 ? (
            visibleMatches.map((match) => {
              const expanded = expandedId === match.id;
              const llm = llmScores[match.id];
              const vectorStrength = vectorStrengthLabel(match.similarityPercentage, bar);
              const llmStrength = llm ? llmStrengthLabel(llm.final_score) : null;
              const hasLlm = llm && llm.final_score != null;
              return (
                <article
                  key={match.id}
                  className={cn(
                    'rounded-xl border border-border bg-card p-4',
                    match.shortlisted && 'ring-1 ring-success/40',
                  )}
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-xs text-muted-foreground tnum">#{match.rank}</span>
                        <h2 className="text-lg font-semibold text-foreground">{match.candidateName}</h2>
                        <StrengthBadge {...vectorStrength} />
                        {llmStrength ? <StrengthBadge {...llmStrength} /> : null}
                        {match.shortlisted && (
                          <span className="rounded-md border border-success/40 bg-success/10 px-2 py-0.5 text-[10px] font-semibold uppercase text-success">
                            Shortlisted
                          </span>
                        )}
                      </div>
                      <p className="mt-0.5 text-xs text-muted-foreground">
                        {match.domain || '—'}
                        {match.yearsExperience != null ? ` · ${match.yearsExperience} yrs` : ''}
                        <span className="ml-2 font-mono tnum">{match.resumeCode}</span>
                      </p>
                      <ClosenessBar pct={match.similarityPercentage} bar={bar} />
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="text-2xl font-semibold text-foreground tnum">{match.similarityPercentage}%</p>
                      {hasLlm ? <LlmScoreCompact score={llm.final_score} /> : null}
                      <Button
                        variant={match.shortlisted ? 'primary' : 'outline'}
                        size="sm"
                        onClick={() => toggleShortlist(match)}
                      >
                        {match.shortlisted ? 'Unshortlist' : 'Shortlist'}
                      </Button>
                      <Button variant="outline" size="sm" icon={<Eye className="size-3.5" />} onClick={() => setPreviewResumeId(match.resumeId)}>
                        Preview
                      </Button>
                      {match.origin !== 'candidate' ? (
                        <Button
                          variant="outline"
                          size="sm"
                          icon={<Sparkles className="size-3.5" />}
                          disabled={llmLoading === match.id}
                          onClick={() => scoreWithLlm(match)}
                        >
                          {llmLoading === match.id ? 'Scoring…' : 'Score with LLM'}
                        </Button>
                      ) : (
                        <span className="text-[10px] uppercase text-muted-foreground">From candidate shortlist</span>
                      )}
                      <button
                        type="button"
                        className="rounded-lg border border-border p-2 hover:bg-gray-300"
                        onClick={() => setExpandedId(expanded ? null : match.id)}
                        aria-label={expanded ? 'Collapse' : 'Expand'}
                      >
                        {expanded ? <ChevronUp className="size-4" /> : <ChevronDown className="size-4" />}
                      </button>
                    </div>
                  </div>
                  {expanded && (
                    <LlmBreakdown result={llm} llmScoring={llmLoading === match.id} />
                  )}
                  {llm && !expanded && (
                    <p className="mt-3 text-sm text-muted-foreground line-clamp-2">{llmFitSummaryLine(llm)}</p>
                  )}
                </article>
              );
            })
          ) : null}
        </div>

      </ScrollPage>
      {previewResumeId && <PreviewPanel resumeId={previewResumeId} onClose={() => setPreviewResumeId(null)} />}
      {job ? (
        <RoleVersionPickDialog
          open={versionPick}
          version={roleVersion(job)}
          jdId={job.id}
          onClose={() => setVersionPick(false)}
          onNavigate={(path) => navigate(path)}
        />
      ) : null}
    </div>
  );
}