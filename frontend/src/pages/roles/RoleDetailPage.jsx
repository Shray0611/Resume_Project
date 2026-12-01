import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { getJob } from '../../api/client';
import { placeLabel, yearsLabel } from '../../utils/formatProfile';
import { jdCode, roleId, roleStatusLabel, roleVersion } from '../../utils/roleHelpers';
import { Banner, Button, PageHeader, ScrollPage } from '../../components/ui';

function Tag({ children }) {
  return (
    <span className="inline-flex h-6 items-center rounded-md border border-border bg-secondary px-2 text-xs text-foreground">
      {children}
    </span>
  );
}

export default function RoleDetailPage() {
  // Route param is the JD row UUID (`job.id`), not the HS-### role code.
  const { roleId: jdId } = useParams();
  const navigate = useNavigate();
  const [job, setJob] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [versionPick, setVersionPick] = useState(false);

  useEffect(() => {
    setLoading(true);
    getJob(jdId)
      .then(setJob)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [jdId]);

  if (loading) {
    return (
      <ScrollPage>
        <p className="text-sm text-muted-foreground">Loading role…</p>
      </ScrollPage>
    );
  }

  if (error || !job) {
    return (
      <ScrollPage>
        <Link to="/roles" className="text-sm text-muted-foreground hover:text-foreground">
          ← Back to roles
        </Link>
        <Banner variant="error">{error || 'Role not found.'}</Banner>
      </ScrollPage>
    );
  }

  return (
    <ScrollPage>
      <Link to="/roles" className="text-sm text-muted-foreground hover:text-foreground">
        ← Back to roles
      </Link>

      <PageHeader
        title={job.title}
        meta={job.company}
        actions={
          <>
            <Button variant="outline" onClick={() => setVersionPick(true)}>
              Edit role
            </Button>
            <Link
              to={`/matching?jd=${job.id}`}
              className="inline-flex h-9 items-center rounded-2xl border border-transparent bg-primary px-4 text-sm btn-type text-primary-foreground hover:opacity-90"
            >
              Match resumes
            </Link>
          </>
        }
      />

      <div className="flex flex-wrap gap-2">
        <Tag>{roleStatusLabel(job)}</Tag>
        <Tag>{jdCode(job)}</Tag>
        <Tag>{roleId(job)}</Tag>
        <Tag>v{roleVersion(job)}</Tag>
        <Tag>{job.workLocation || 'n/a'}</Tag>
        <Tag>{placeLabel(job.location) || 'n/a'}</Tag>
        <Tag>{yearsLabel(job.minExperience, job.maxExperience, job.yoe) || 'YOE n/a'}</Tag>
        <Tag>{job.domain || 'Domain n/a'}</Tag>
      </div>

      {job.embeddable_requirements?.length > 0 && (
        <section className="rounded-2xl border border-border bg-gray-100 p-1">
          <div className="rounded-xl border border-border bg-card p-5">
            <h2 className="eyebrow mb-2 text-gray-1000">Requirements</h2>
            <ul className="list-inside list-disc space-y-1 text-sm text-muted-foreground">
              {job.embeddable_requirements.map((req, idx) => (
                <li key={idx}>{req}</li>
              ))}
            </ul>
          </div>
        </section>
      )}

      {job.suggested_flags && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <section className="rounded-2xl border border-border bg-gray-100 p-1">
            <div className="rounded-xl border border-border bg-card p-4">
              <h3 className="mb-1 text-sm font-semibold text-success">Green flags</h3>
              <ul className="list-inside list-disc space-y-1 text-sm text-muted-foreground">
                {(job.suggested_flags.green || []).map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            </div>
          </section>
          <section className="rounded-2xl border border-border bg-gray-100 p-1">
            <div className="rounded-xl border border-border bg-card p-4">
              <h3 className="mb-1 text-sm font-semibold text-destructive">Red flags</h3>
              <ul className="list-inside list-disc space-y-1 text-sm text-muted-foreground">
                {(job.suggested_flags.red || []).map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            </div>
          </section>
        </div>
      )}

      {versionPick && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-[1px]">
          <div className="w-full max-w-md space-y-4 rounded-2xl border border-border bg-card p-5 shadow-custom-hover">
            <h2 className="text-lg title-type text-foreground">How do you want to edit?</h2>
            <p className="text-sm text-muted-foreground">
              You are on version {roleVersion(job)}. Update in place or save a new version.
            </p>
            <button
              type="button"
              onClick={() => navigate(`/roles/${job.id}/edit?mode=current`)}
              className="w-full rounded-xl border border-border px-4 py-3 text-left transition-colors hover:border-gray-700 hover:bg-secondary"
            >
              <p className="font-medium text-foreground">Edit current version</p>
              <p className="mt-0.5 text-xs text-muted-foreground">Keeps v{roleVersion(job)} on this record.</p>
            </button>
            <button
              type="button"
              onClick={() => navigate(`/roles/${job.id}/edit?mode=new`)}
              className="w-full rounded-xl border border-border px-4 py-3 text-left transition-colors hover:border-gray-700 hover:bg-secondary"
            >
              <p className="font-medium text-foreground">Create new version</p>
              <p className="mt-0.5 text-xs text-muted-foreground">Saves as v{roleVersion(job) + 1}.</p>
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