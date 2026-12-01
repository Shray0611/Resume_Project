import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Briefcase, Building2, CircleCheck, ListChecks, Lock, Plus, Search } from 'lucide-react';
import { listJobs, patchJobStatus } from '../../api/client';
import { isRoleOpen, jdCode, roleId, roleStatusLabel, roleSummaryLine, roleVersion } from '../../utils/roleHelpers';
import { Banner, Button, PageHeader, ScrollPage, cn } from '../../components/ui';

const TABS = ['Open', 'Closed', 'All'];

export default function RolesListPage() {
  const navigate = useNavigate();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [tab, setTab] = useState('Open');
  const [q, setQ] = useState('');

  const refresh = async () => {
    const data = await listJobs();
    setItems(data.jds || []);
  };

  useEffect(() => {
    refresh()
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  const rows = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return items
      .filter((r) => {
        if (tab === 'All') return true;
        const open = isRoleOpen(r);
        return tab === 'Open' ? open : !open;
      })
      .filter((r) => {
        if (!needle) return true;
        return `${r.title} ${r.company} ${r.domain || ''}`.toLowerCase().includes(needle);
      });
  }, [items, tab, q]);

  const openCount = items.filter((r) => isRoleOpen(r)).length;

  const setClosed = async (e, id) => {
    e.stopPropagation();
    try {
      await patchJobStatus(id, 'closed');
      await refresh();
    } catch (err) {
      setError(err.message);
    }
  };

  const setOpen = async (e, id) => {
    e.stopPropagation();
    try {
      await patchJobStatus(id, 'open');
      await refresh();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <ScrollPage>
      <PageHeader
        title="Roles"
        meta={`${openCount} open`}
        actions={
          <Button variant="primary" icon={<Plus className="size-4" />} onClick={() => navigate('/roles/new')}>
            New role
          </Button>
        }
      />

      {error && <Banner variant="error">{error}</Banner>}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex items-center gap-1 rounded-2xl border border-border bg-card p-1">
          {TABS.map((t) => {
            const active = tab === t;
            const Icon = t === 'Open' ? CircleCheck : t === 'Closed' ? Lock : Briefcase;
            return (
              <button
                key={t}
                type="button"
                onClick={() => setTab(t)}
                className={cn(
                  'inline-flex h-8 items-center gap-1.5 rounded-xl border px-3 text-xs btn-type transition-colors',
                  active
                    ? 'border-border bg-primary text-primary-foreground'
                    : 'border-transparent text-muted-foreground hover:bg-secondary hover:text-foreground',
                )}
              >
                <Icon className="size-3.5" />
                {t}
              </button>
            );
          })}
        </div>
        <div className="relative w-full max-w-xs">
          <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search roles…"
            aria-label="Search roles"
            className="h-9 w-full rounded-2xl border border-border bg-background pl-9 pr-3 text-sm text-foreground focus-ring"
          />
        </div>
      </div>

      <section className="flex min-h-0 flex-1 flex-col rounded-2xl border border-border bg-gray-100 p-1">
        <div className="min-h-0 flex-1 overflow-auto rounded-xl border border-border bg-card">
          <table className="w-full border-separate border-spacing-0 text-left text-sm">
            <thead className="sticky top-0 z-10 bg-gray-100">
              <tr className="h-9 divide-x divide-border border-b border-border [&>th]:bg-gray-100/95">
                <th className="eyebrow px-3 py-2 text-gray-1000">
                  <span className="inline-flex items-center gap-1.5">
                    <Briefcase className="size-3" />
                    Role
                  </span>
                </th>
                <th className="eyebrow px-3 py-2 text-gray-1000">
                  <span className="inline-flex items-center gap-1.5">
                    <Building2 className="size-3" />
                    Company
                  </span>
                </th>
                <th className="eyebrow px-3 py-2 text-gray-1000">
                  <span className="inline-flex items-center gap-1.5">
                    <ListChecks className="size-3" />
                    Requirements
                  </span>
                </th>
                <th className="eyebrow w-28 px-3 py-2 text-gray-1000">Status</th>
                <th className="eyebrow w-36 px-3 py-2 text-right text-gray-1000">Actions</th>
              </tr>
            </thead>
            <tbody className="[&>tr:not(:last-child)>td]:border-b [&>tr:not(:last-child)>td]:border-border">
              {loading ? (
                <tr>
                  <td colSpan={5} className="px-4 py-10 text-center text-muted-foreground">
                    Loading roles…
                  </td>
                </tr>
              ) : rows.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-4 py-14 text-center">
                    <p className="text-muted-foreground">No roles match.</p>
                    <Link to="/roles/new" className="mt-2 inline-block text-sm text-foreground underline-offset-2 hover:underline">
                      Upload a job description
                    </Link>
                  </td>
                </tr>
              ) : (
                rows.map((job) => {
                  const open = isRoleOpen(job);
                  return (
                    <tr
                      key={job.id}
                      onClick={() => navigate(`/roles/${job.id}`)}
                      className="group/row h-14 cursor-pointer divide-x divide-border transition-colors hover:bg-secondary/50"
                    >
                      <td className="px-3 align-middle">
                        <div className="flex min-w-0 items-center gap-2">
                          <span
                            className={cn('size-2 shrink-0 rounded-full', open ? 'bg-success' : 'bg-destructive')}
                          />
                          <div className="min-w-0">
                            <p className="truncate font-semibold text-foreground">{job.title}</p>
                            <p className="mt-0.5 max-w-[260px] truncate text-xs text-muted-foreground">
                              {roleSummaryLine(job)}
                            </p>
                            <span className="mt-0.5 inline-flex flex-wrap gap-2 font-mono text-[10px] text-gray-1000 tnum">
                              <span>{jdCode(job)}</span>
                              <span>{roleId(job)}</span>
                            </span>
                          </div>
                        </div>
                      </td>
                      <td className="px-3 align-middle">
                        <p className="font-medium text-foreground">{job.company}</p>
                        <p className="mt-0.5 text-xs text-muted-foreground">
                          {job.industry || job.jobCategory || '—'}
                        </p>
                      </td>
                      <td className="px-3 align-middle">
                        <span className="font-mono text-xs text-muted-foreground tnum">
                          {job.requirements_count || 0} reqs · {job.embeddings_count || 0} embedded
                        </span>
                      </td>
                      <td className="px-3 align-middle">
                        <span
                          className={cn(
                            'inline-flex h-6 items-center rounded-md border px-2 text-[11px] font-medium',
                            open
                              ? 'border-success/40 bg-success/10 text-success'
                              : 'border-destructive/40 bg-destructive/10 text-destructive',
                          )}
                        >
                          {roleStatusLabel(job)}
                        </span>
                      </td>
                      <td className="px-3 text-right align-middle" onClick={(e) => e.stopPropagation()}>
                        <Link
                          to={`/roles/${job.id}/edit`}
                          className="mr-3 text-xs font-medium text-foreground hover:underline"
                        >
                          Edit
                        </Link>
                        {open ? (
                          <button
                            type="button"
                            onClick={(e) => setClosed(e, job.id)}
                            className="text-xs text-muted-foreground hover:text-destructive"
                          >
                            Close
                          </button>
                        ) : (
                          <button
                            type="button"
                            onClick={(e) => setOpen(e, job.id)}
                            className="text-xs text-muted-foreground hover:text-success"
                          >
                            Reopen
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </section>
    </ScrollPage>
  );
}