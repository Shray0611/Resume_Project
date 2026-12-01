import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import RoleReviewForm from '../../components/RoleReviewForm';
import { createJobVersion, getJob, updateJob } from '../../api/client';
import { formFromSaved, payloadFromForm } from '../../utils/jobForm';
import { jdCode, roleId as roleCode, roleVersion } from '../../utils/roleHelpers';
import { Banner, PageHeader, ScrollPage } from '../../components/ui';

export default function RoleEditPage() {
  const { roleId: jdId } = useParams();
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
      getJob(jdId)
        .then((job) => setBase(job))
        .catch((err) => setError(err.message))
        .finally(() => setLoading(false));
      return;
    }
    setLoading(true);
    getJob(jdId)
      .then((job) => {
        setBase(job);
        setForm(formFromSaved(job));
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [jdId, mode]);

  const setField = (key, value) => setForm((prev) => ({ ...prev, [key]: value }));

  const handleSave = async () => {
    if (!form || !base) return;
    setSaving(true);
    setError('');
    try {
      const extras =
        mode === 'new'
          ? { status: 'open' }
          : { status: base.roleStatus || base.status || 'open' };

      const payload = payloadFromForm(form, extras);

      const result =
        mode === 'new'
          ? await createJobVersion(jdId, payload)
          : await updateJob(jdId, payload);

      const id = result.jd_id || result.data?.id || jdId;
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
        <Link to={`/roles/${jdId}`} className="text-sm text-muted-foreground hover:text-foreground">
          ← Back to role
        </Link>
        <PageHeader
          title="Edit role"
          meta={`${roleCode(base)} · ${jdCode(base)} · Choose how to save changes.`}
        />
        <div className="max-w-md space-y-3">
          <button
            type="button"
            onClick={() => setSearchParams({ mode: 'current' })}
            className="w-full rounded-xl border border-border px-4 py-3 text-left transition-colors hover:border-gray-700 hover:bg-secondary"
          >
            <p className="font-medium text-foreground">Edit current version</p>
            <p className="mt-0.5 text-xs text-muted-foreground">Updates v{v} in place ({jdCode(base)}).</p>
          </button>
          <button
            type="button"
            onClick={() => setSearchParams({ mode: 'new' })}
            className="w-full rounded-xl border border-border px-4 py-3 text-left transition-colors hover:border-gray-700 hover:bg-secondary"
          >
            <p className="font-medium text-foreground">Create new version</p>
            <p className="mt-0.5 text-xs text-muted-foreground">
              New JD row on {roleCode(base)} · becomes v{v + 1}.
            </p>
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

  const v = roleVersion(base);
  const title = mode === 'new' ? `New version (v${v + 1})` : `Edit version ${v}`;

  return (
    <ScrollPage scroll={false} className="flex h-full max-h-full min-h-0 flex-col gap-2">
      <Link to={`/roles/${jdId}`} className="text-sm text-muted-foreground hover:text-foreground">
        ← Back to role
      </Link>
      <PageHeader
        title={title}
        meta={
          mode === 'new'
            ? `Keeps role ${roleCode(base)}. Saving creates a new JD row and re-embeds requirements.`
            : `Updates ${jdCode(base)} and syncs the opening record.`
        }
      />
      {error && <Banner variant="error">{error}</Banner>}
      {form && (
        <div className="flex min-h-0 flex-1 flex-col overflow-hidden">
          <RoleReviewForm
          mode={mode === 'new' ? 'version' : 'edit'}
          form={{ ...form, roleId: base.roleId, jdCode: base.jdCode, jdVersion: base.jdVersion }}
          setField={setField}
          setForm={setForm}
          parsedReady
          jdTab="Paste text"
          setJdTab={() => {}}
          sourceJdText=""
          setSourceJdText={() => {}}
          onParseText={() => {}}
          onUpload={() => {}}
          readOnlyCodes={{ roleId: base.roleId, jdCode: base.jdCode }}
          onSave={handleSave}
          onCancel={() => navigate(`/roles/${jdId}`)}
          saving={saving}
          saveLabel={mode === 'new' ? `Save as v${v + 1}` : 'Save changes'}
          />
        </div>
      )}
    </ScrollPage>
  );
}