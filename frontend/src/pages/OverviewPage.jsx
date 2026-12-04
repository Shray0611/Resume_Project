import React from 'react';
import { Link } from 'react-router-dom';
import { Briefcase, Sparkles, Users } from 'lucide-react';
import { useDashboard } from '../api/hooks';
import { Banner, ScrollPage } from '../components/ui';

function StatCard({ label, value, sub }) {
  return (
    <div className="rounded-2xl border border-border bg-card p-4">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="mt-2 text-3xl font-semibold text-foreground tnum">{value ?? '—'}</p>
      {sub ? <p className="mt-1 text-[11px] text-muted-foreground">{sub}</p> : null}
    </div>
  );
}

function shortlistFromLabel(from) {
  if (from === 'both') return 'Role & candidate';
  if (from === 'role') return 'Role';
  if (from === 'candidate') return 'Candidate';
  return '—';
}

export default function OverviewPage() {
  const { data: stats, isPending, isError, error } = useDashboard();
  const rows = stats?.shortlisted || [];

  return (
    <ScrollPage className="space-y-6">
      <div>
        <h1 className="title-type text-2xl font-semibold text-foreground">Overview</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Pipeline snapshot — candidates and roles you have shortlisted across match runs.
        </p>
      </div>

      {isError ? <Banner variant="error">{error?.message}</Banner> : null}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatCard
          label="Candidates"
          value={stats?.candidates}
          sub={stats ? `${stats.resume_versions} resume versions` : null}
        />
        <StatCard label="Roles" value={stats?.roles} sub="JD versions" />
        <StatCard
          label="Shortlisted candidates"
          value={stats?.shortlisted_candidates_count}
          sub={stats ? `${stats.unique_shortlisted_pairs} role pairings` : null}
        />
        <StatCard
          label="Shortlist actions"
          value={
            stats ? (stats.role_shortlisted || 0) + (stats.candidate_shortlisted || 0) : null
          }
          sub={
            stats
              ? `${stats.role_shortlisted ?? 0} from roles · ${stats.candidate_shortlisted ?? 0} on candidates`
              : null
          }
        />
      </div>

      <section className="overflow-hidden rounded-2xl border border-border bg-card">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border px-4 py-3">
          <div>
            <p className="text-sm font-semibold text-foreground">Shortlisted candidates</p>
            <p className="text-xs text-muted-foreground">One row per candidate ↔ role shortlist (deduped)</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link
              to="/candidates"
              className="inline-flex h-8 items-center gap-1.5 rounded-2xl border border-border bg-background px-3 text-xs font-medium hover:bg-muted"
            >
              <Users className="size-3.5" /> Candidates
            </Link>
            <Link
              to="/roles"
              className="inline-flex h-8 items-center gap-1.5 rounded-2xl border border-border bg-background px-3 text-xs font-medium hover:bg-muted"
            >
              <Briefcase className="size-3.5" /> Roles
            </Link>
          </div>
        </div>

        {isPending && !stats ? (
          <p className="px-4 py-10 text-center text-sm text-muted-foreground">Loading…</p>
        ) : rows.length === 0 ? (
          <p className="px-4 py-10 text-center text-sm text-muted-foreground">
            No shortlists yet. Run match on a role or candidate, then shortlist from the Matches tab.
          </p>
        ) : (
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-border text-xs text-muted-foreground">
                <th className="px-4 py-2.5 font-medium">Candidate</th>
                <th className="px-4 py-2.5 font-medium">Role</th>
                <th className="px-4 py-2.5 font-medium tnum">Closeness</th>
                <th className="px-4 py-2.5 font-medium">Shortlisted on</th>
                <th className="px-4 py-2.5 font-medium" />
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {rows.map((row) => (
                <tr key={`${row.jdId}-${row.resumeId}`} className="hover:bg-muted/30">
                  <td className="px-4 py-3 font-medium text-foreground">{row.candidateName}</td>
                  <td className="px-4 py-3">
                    <p className="font-medium text-foreground">{row.jobTitle}</p>
                    <p className="text-xs text-muted-foreground">{row.company}</p>
                  </td>
                  <td className="px-4 py-3 font-mono font-semibold tnum">
                    {Math.round(row.similarityPercentage)}%
                  </td>
                  <td className="px-4 py-3 text-xs text-muted-foreground">
                    {shortlistFromLabel(row.shortlistFrom)}
                  </td>
                  <td className="px-4 py-3 text-right whitespace-nowrap">
                    <Link
                      to={`/roles/${row.jdId}/matches?view=shortlist`}
                      className="text-xs font-medium text-foreground underline-offset-2 hover:underline"
                    >
                      Role
                    </Link>
                    <span className="mx-1 text-muted-foreground">·</span>
                    <Link
                      to={`/candidates/${row.resumeId}/matches?view=shortlist`}
                      className="text-xs font-medium text-foreground underline-offset-2 hover:underline"
                    >
                      Candidate
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
        <Link
          to="/candidates/new"
          className="rounded-2xl border border-primary/30 bg-primary/10 p-4 transition hover:bg-primary/15"
        >
          <p className="flex items-center gap-2 text-sm font-semibold text-foreground">
            <Users className="size-4" /> Add candidate
          </p>
          <p className="mt-1 text-xs text-muted-foreground">Parse and save a resume version.</p>
        </Link>
        <Link
          to="/roles/new"
          className="rounded-2xl border border-border bg-card p-4 transition hover:bg-muted/40"
        >
          <p className="flex items-center gap-2 text-sm font-semibold text-foreground">
            <Briefcase className="size-4" /> Add role
          </p>
          <p className="mt-1 text-xs text-muted-foreground">Parse a JD and save requirements.</p>
        </Link>
        <Link
          to="/roles"
          className="rounded-2xl border border-border bg-card p-4 transition hover:bg-muted/40"
        >
          <p className="flex items-center gap-2 text-sm font-semibold text-foreground">
            <Sparkles className="size-4" /> Start matching
          </p>
          <p className="mt-1 text-xs text-muted-foreground">Pick a role or candidate, then run match.</p>
        </Link>
      </div>
    </ScrollPage>
  );
}