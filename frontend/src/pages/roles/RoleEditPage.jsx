import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import RoleReviewForm from '../../components/RoleReviewForm';
import { createJobVersion, getJob, updateJob } from '../../api/client';
import { formFromSaved, payloadFromForm } from '../../utils/jobForm';
import { roleVersion } from '../../utils/roleHelpers';
import { Banner, PageHeader, ScrollPage } from '../../components/ui';

export default function RoleEditPage() {
  const { roleId } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const mode = searchParams.get('mode');
  const navigate = useNavigate();

  const [form, setForm] = useState(null);
  const [base, setBase] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (mode !== 'current' && mode !== 'new') {
      setLoading(true);
      getJob(roleId)
        .then((job) => setBase(job))
        .catch((err) => setError(err.message))
        .finally(() => setLoading(false));
      return;
    }
    setLoading(true);
    getJob(roleId)
      .then((job) => {
        setBase(job);
        setForm(formFromSaved(job));
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [roleId, mode]);

  const setField = (key, value) => setForm((prev) => ({ ...prev, [key]: value }));

  const handleSave = async () => {
    if (!form || !base) return;
    setSaving(true);
    setError('');
    try {
      const extras =
        mode === 'new'
          ? {
              roleKey: base.roleKey || roleId,
              jdVersion: roleVersion(base) + 1,
              status: 'open',
            }
          : { jdVersion: roleVersion(base), roleKey: base.roleKey, status: base.status || 'open' };

      const payload = payloadFromForm(form, extras);

      const result =
        mode === 'new'
          ? await createJobVersion(roleId, payload)
          : await updateJob(roleId, payload);

      const id = result.jd_id || result.data?.id || roleId;
      navigate(`/roles/${id}`);
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  if (!mode) {
    if (loading) {
      return (
        <ScrollPage>
          <p className="text-sm text-muted-foreground">Loading…</p>
        </ScrollPage>
      );
    }
    if (error || !base) {
      return (
        <ScrollPage>
          <Link to="/roles" className="text-sm text-muted-foreground hover:text-foreground">
            ← Back to roles
          </Link>
          <Banner variant="error">{error || 'Role not found.'}</Banner>
        </ScrollPage>
      );
    }
    const v = roleVersion(base);
    return (
      <ScrollPage>
        <Link to={`/roles/${roleId}`} className="text-sm text-muted-foreground hover:text-foreground">
          ← Back to role
        </Link>
        <PageHeader title="Edit role" meta={`Current version v${v}. Choose how to save changes.`} />
        <div className="max-w-md space-y-3">
          <button
            type="button"
            onClick={() => setSearchParams({ mode: 'current' })}
            className="w-full rounded-xl border border-border px-4 py-3 text-left transition-colors hover:border-gray-700 hover:bg-secondary"
          >
            <p className="font-medium text-foreground">Edit current version</p>
            <p className="mt-0.5 text-xs text-muted-foreground">Updates v{v} in place.</p>
          </button>
          <button
            type="button"
            onClick={() => setSearchParams({ mode: 'new' })}
            className="w-full rounded-xl border border-border px-4 py-3 text-left transition-colors hover:border-gray-700 hover:bg-secondary"
          >
            <p className="font-medium text-foreground">Create new version</p>
            <p className="mt-0.5 text-xs text-muted-foreground">Saves as v{v + 1}.</p>
          </button>
        </div>
      </ScrollPage>
    );
  }

  if (loading) {
    return (
      <ScrollPage>
        <p className="text-sm text-muted-foreground">Loading…</p>
      </ScrollPage>
    );
  }

  const title = mode === 'new' ? `New version (v${roleVersion(base) + 1})` : `Edit version ${roleVersion(base)}`;

  return (
    <ScrollPage>
      <Link to={`/roles/${roleId}`} className="text-sm text-muted-foreground hover:text-foreground">
        ← Back to role
      </Link>
      <PageHeader
        title={title}
        meta={
          mode === 'new'
            ? 'Saving creates a new JD row with a higher version number.'
            : 'Saving updates this version and rebuilds requirement embeddings.'
        }
      />
      {error && <Banner variant="error">{error}</Banner>}
      {form && (
        <RoleReviewForm
          form={form}
          setField={setField}
          onSave={handleSave}
          saving={saving}
          saveLabel={mode === 'new' ? `Save as v${roleVersion(base) + 1}` : 'Save changes'}
        />
      )}
    </ScrollPage>
  );
}