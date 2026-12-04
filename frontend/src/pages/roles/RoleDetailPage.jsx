import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ChevronDown, Pencil } from 'lucide-react';
import { getJob, listJobs, patchJobStatus } from '../../api/client';
import RoleDetailTabs from '../../components/roleDetail/RoleDetailTabs';
import RoleDetailsTab from '../../components/roleDetail/RoleDetailsTab';
import RoleDetailStaticTab from '../../components/roleDetail/RoleDetailStaticTab';
import { isRoleOpen, jdCode, roleId as roleCode, roleStatusLabel, roleVersion } from '../../utils/roleHelpers';
import { Banner, Button, ScrollPage, cn } from '../../components/ui';

export default function RoleDetailPage() {
  const { roleId: jdId } = useParams();
  const navigate = useNavigate();
  const [job, setJob] = useState(null);
  const [allJds, setAllJds] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [tab, setTab] = useState('details');
  const [versionPick, setVersionPick] = useState(false);
  const [statusOpen, setStatusOpen] = useState(false);
  const [jdMenuOpen, setJdMenuOpen] = useState(false);

  useEffect(() => {
    setLoading(true);
    setError('');
    Promise.all([getJob(jdId), listJobs()])
      .then(([detail, list]) => {
        setJob(detail);
        setAllJds(list.jds || []);
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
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

  if (loading) {
    return (
      <ScrollPage>
        <p className="text-sm text-muted-foreground">Loading role…</p>
      </ScrollPage>
    );
  }

  if (error && !job) {
    return (
      <ScrollPage>
        <Link to="/roles" className="text-sm text-muted-foreground hover:text-foreground">
          ← Back to roles
        </Link>
        <Banner variant="error">{error}</Banner>
      </ScrollPage>
    );
  }

  if (!job) {
    return (
      <ScrollPage>
        <Banner variant="error">Role not found.</Banner>
      </ScrollPage>
    );
  }

  const open = isRoleOpen(job);
  const v = roleVersion(job);
  const domain = job.domain || 'Technical';
  const category = job.jobCategory || 'Product';

  return (
    <ScrollPage className="space-y-4">
      <p className="text-xs text-muted-foreground">
        <Link to="/roles" className="hover:text-foreground">
          Roles
        </Link>
        <span className="mx-1.5 text-border">›</span>
        <span className="text-foreground">{job.title}</span>
      </p>

      {error ? <Banner variant="error">{error}</Banner> : null}

      <header className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0 space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="title-type text-2xl font-semibold tracking-tight text-foreground sm:text-[1.65rem]">
              {job.title}
            </h1>
          </div>
          <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-muted-foreground">
            <span className="font-semibold text-foreground">{job.company}</span>
            <span className="rounded-md border border-border bg-secondary px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-foreground">
              {(job.companyType || 'Client').toUpperCase()}
            </span>
            <span className="text-border">·</span>
            <span>
              {category} · {domain}
            </span>
            <span className="font-mono text-[10px] text-gray-1000 tnum">
              {roleCode(job)} · {jdCode(job)}
            </span>
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Button variant="outline" size="sm" onClick={() => setStatusOpen((o) => !o)}>
              {roleStatusLabel(job)}
              <ChevronDown className="size-3.5" />
            </Button>
            {statusOpen ? (
              <div className="absolute right-0 z-20 mt-1 min-w-[8rem] rounded-xl border border-border bg-card p-1 shadow-lg">
                <button
                  type="button"
                  className="block w-full rounded-lg px-3 py-2 text-left text-xs hover:bg-secondary"
                  onClick={toggleStatus}
                >
                  Mark {open ? 'closed' : 'open'}
                </button>
              </div>
            ) : null}
          </div>

          <div className="relative">
            <Button variant="outline" size="sm" onClick={() => setJdMenuOpen((o) => !o)}>
              JD v{v}
              <ChevronDown className="size-3.5" />
            </Button>
            {jdMenuOpen && versions.length > 0 ? (
              <div className="absolute right-0 z-20 mt-1 max-h-60 min-w-[10rem] overflow-y-auto rounded-xl border border-border bg-card p-1 shadow-lg">
                {versions.map((row) => (
                  <button
                    key={row.id}
                    type="button"
                    className={cn(
                      'block w-full rounded-lg px-3 py-2 text-left text-xs hover:bg-secondary',
                      row.id === job.id && 'bg-secondary font-medium',
                    )}
                    onClick={() => {
                      setJdMenuOpen(false);
                      if (row.id !== job.id) navigate(`/roles/${row.id}`);
                    }}
                  >
                    JD v{roleVersion(row)} {row.id === job.id ? '(current)' : ''}
                  </button>
                ))}
              </div>
            ) : null}
          </div>

          <Link
            to={`/matching?jd=${job.id}`}
            className="inline-flex h-8 items-center rounded-2xl border border-border bg-card px-3 text-xs font-medium text-foreground hover:bg-secondary"
          >
            Match resumes
          </Link>

          <Button
            variant="outline"
            size="sm"
            icon={<Pencil className="size-3.5" />}
            onClick={() => setVersionPick(true)}
          >
            Role setup
          </Button>
        </div>
      </header>

      <RoleDetailTabs active={tab} onChange={setTab} />

      {tab === 'details' && <RoleDetailsTab job={job} versions={versions} />}
      {tab === 'matches' && (
        <RoleDetailStaticTab
          title="Matches"
          description="Ranked candidates for this role will appear here once matching is wired to this tab."
        />
      )}
      {tab === 'shortlist' && (
        <RoleDetailStaticTab
          title="Shortlist"
          description="Your shortlist of candidates for this opening will live here."
        />
      )}

      {versionPick && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-[1px]">
          <div className="w-full max-w-md space-y-4 rounded-2xl border border-border bg-card p-5 shadow-custom-hover">
            <h2 className="text-lg title-type text-foreground">How do you want to edit?</h2>
            <p className="text-sm text-muted-foreground">
              You are on version {v}. Update in place or save a new version.
            </p>
            <button
              type="button"
              onClick={() => navigate(`/roles/${job.id}/edit?mode=current`)}
              className="w-full rounded-xl border border-border px-4 py-3 text-left transition-colors hover:border-gray-700 hover:bg-secondary"
            >
              <p className="font-medium text-foreground">Edit current version</p>
              <p className="mt-0.5 text-xs text-muted-foreground">Keeps v{v} on this record.</p>
            </button>
            <button
              type="button"
              onClick={() => navigate(`/roles/${job.id}/edit?mode=new`)}
              className="w-full rounded-xl border border-border px-4 py-3 text-left transition-colors hover:border-gray-700 hover:bg-secondary"
            >
              <p className="font-medium text-foreground">Create new version</p>
              <p className="mt-0.5 text-xs text-muted-foreground">Saves as v{v + 1}.</p>
            </button>
            <Button variant="ghost" className="w-full" onClick={() => setVersionPick(false)}>
              Cancel
            </Button>
          </div>
        </div>
      )}
    </ScrollPage>
  );
}