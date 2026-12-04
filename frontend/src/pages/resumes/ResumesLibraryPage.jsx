import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Briefcase, CircleCheck, FileText, Plus, Search, User, Workflow } from 'lucide-react';
import { listResumes } from '../../api/client';
import {
  formatResumeCreated,
  initialsFromName,
  resumeSourceLabel,
} from '../../utils/candidateHelpers';
import { Banner, Button, PageHeader, ScrollPage } from '../../components/ui';

function Avatar({ initials, size = 28 }) {
  return (
    <span
      className="inline-flex shrink-0 items-center justify-center rounded-full border border-border bg-secondary text-[10px] font-semibold text-foreground"
      style={{ width: size, height: size }}
    >
      {initials}
    </span>
  );
}

export default function ResumesLibraryPage() {
  const navigate = useNavigate();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [q, setQ] = useState('');

  useEffect(() => {
    listResumes()
      .then((data) => setItems(data.resumes || []))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  const rows = useMemo(() => {
    const needle = q.trim().toLowerCase();
    if (!needle) return items;
    return items.filter((row) => {
      const blob = [
        row.name,
        row.headline,
        row.targetRoleHint,
        row.workExperience,
        row.workExperienceMeta,
        row.resumeCode,
        row.candidateId,
        row.domain,
      ]
        .filter(Boolean)
        .join(' ')
        .toLowerCase();
      return blob.includes(needle);
    });
  }, [items, q]);

  return (
    <ScrollPage className="max-w-[1440px]">
      <PageHeader
        title="Resumes"
        meta={<span className="tnum">{items.length} versions</span>}
        actions={
          <Button variant="primary" icon={<Plus className="size-4" />} onClick={() => navigate('/resumes/new')}>
            Add resume
          </Button>
        }
      />

      {error && <Banner variant="error">{error}</Banner>}

      <div className="flex flex-wrap items-center justify-end gap-3">
        <div className="relative w-full max-w-xs">
          <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search candidates…"
            aria-label="Search resumes"
            className="h-9 w-full rounded-2xl border border-border bg-background pl-9 pr-3 text-sm text-foreground focus-ring"
          />
        </div>
      </div>

      <section className="flex min-h-0 flex-1 flex-col rounded-2xl border border-border bg-gray-100 p-1">
        <div className="min-h-0 flex-1 overflow-auto rounded-xl border border-border bg-card">
          <table className="w-full min-w-[920px] border-separate border-spacing-0 text-left text-sm">
            <thead className="sticky top-0 z-10 bg-gray-100">
              <tr className="h-9 divide-x divide-border border-b border-border [&>th]:bg-gray-100/95">
                <th className="eyebrow min-w-[220px] px-3 py-2 text-gray-1000">
                  <span className="inline-flex items-center gap-1.5">
                    <User className="size-3" />
                    Candidate &amp; source
                  </span>
                </th>
                <th className="eyebrow min-w-[200px] px-3 py-2 text-gray-1000">
                  <span className="inline-flex items-center gap-1.5">
                    <Workflow className="size-3" />
                    Work experience
                  </span>
                </th>
                <th className="eyebrow min-w-[200px] px-3 py-2 text-gray-1000">
                  <span className="inline-flex items-center gap-1.5">
                    <Briefcase className="size-3" />
                    Target role
                  </span>
                </th>
                <th className="eyebrow min-w-[140px] px-3 py-2 text-gray-1000">
                  <span className="inline-flex items-center gap-1.5">
                    <CircleCheck className="size-3" />
                    Status
                  </span>
                </th>
                <th className="eyebrow w-32 px-3 py-2 text-right text-gray-1000">Actions</th>
              </tr>
            </thead>
            <tbody className="[&>tr:not(:last-child)>td]:border-b [&>tr:not(:last-child)>td]:border-border">
              {loading ? (
                <tr>
                  <td colSpan={5} className="px-4 py-12 text-center text-muted-foreground">
                    Loading resumes…
                  </td>
                </tr>
              ) : rows.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-4 py-14 text-center">
                    <p className="text-sm font-medium text-foreground">No resumes match</p>
                    <p className="mt-1 text-xs text-muted-foreground">
                      {items.length === 0 ? 'Upload a resume to create HS-C-001.' : 'Try a different search.'}
                    </p>
                    {items.length === 0 && (
                      <Button className="mt-4" variant="primary" onClick={() => navigate('/resumes/new')}>
                        Add resume
                      </Button>
                    )}
                  </td>
                </tr>
              ) : (
                rows.map((row) => {
                  const hint = row.targetRoleHint || row.headline || '—';
                  const work = row.workExperience || '—';
                  const workMeta = row.workExperienceMeta || '';
                  return (
                    <tr
                      key={row.id}
                      className="h-[58px] align-middle transition-colors hover:bg-secondary/30"
                    >
                      <td className="px-3 py-2">
                        <div className="flex min-w-0 items-center gap-2.5">
                          <Avatar initials={initialsFromName(row.name)} />
                          <div className="min-w-0">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <span className="max-w-[140px] truncate text-[13px] font-semibold text-foreground">
                                {row.name}
                              </span>
                              <span className="inline-flex h-[18px] items-center gap-1 rounded-md border border-border bg-secondary px-1.5 text-[10px] font-medium text-muted-foreground">
                                <FileText className="size-2.5" />
                                {resumeSourceLabel(row)}
                              </span>
                            </div>
                            <p className="mt-0.5 font-mono text-[10px] text-muted-foreground tnum">
                              {row.candidateId || '—'}
                              {row.resumeCode ? ` · ${row.resumeCode}` : ''}
                            </p>
                          </div>
                        </div>
                      </td>
                      <td className="px-3 py-2">
                        <p className="max-w-[240px] text-xs font-medium leading-snug text-foreground">{work}</p>
                        {workMeta ? (
                          <p className="mt-0.5 max-w-[240px] truncate text-[11px] text-muted-foreground">{workMeta}</p>
                        ) : null}
                      </td>
                      <td className="px-3 py-2">
                        <p className="max-w-[240px] text-xs font-medium leading-snug text-foreground">{hint}</p>
                      </td>
                      <td className="px-3 py-2">
                        {row.ready ? (
                          <span className="inline-flex items-center gap-1 text-[11px] text-muted-foreground">
                            <CircleCheck className="size-3 shrink-0 text-success" />
                            Ready · {formatResumeCreated(row.created_at)}
                          </span>
                        ) : (
                          <span className="text-[11px] text-muted-foreground">
                            Processing · {formatResumeCreated(row.created_at)}
                          </span>
                        )}
                      </td>
                      <td className="px-3 py-2 text-right">
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => navigate(`/resumes/new?preview=${row.id}`)}
                        >
                          Open
                        </Button>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border px-4 py-2 text-xs text-muted-foreground">
          <span className="tnum">
            Showing {rows.length ? 1 : 0}–{rows.length} of {rows.length}
          </span>
          <span>Page 1 of 1</span>
        </div>
      </section>
    </ScrollPage>
  );
}