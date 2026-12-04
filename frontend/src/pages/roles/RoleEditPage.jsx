import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import RoleReviewForm from '../../components/RoleReviewForm';
import { createJobVersion, parseJobFile, parseJobText, updateJob } from '../../api/client';
import { invalidateLibraryData, useJob } from '../../api/hooks';
import { queryClient } from '../../api/queryClient';
import { queryKeys } from '../../api/queryKeys';
import { composeJdDisplayText } from '../../utils/jdDisplay';
import { formFromParsed, formFromSaved, payloadFromForm } from '../../utils/jobForm';
import { parsedJdPayload, rawTextFromParseResult } from '../../utils/parseJdResult';
import { jdCode, roleId as roleCode, roleVersion } from '../../utils/roleHelpers';
import { Banner, PageHeader, ScrollPage } from '../../components/ui';
export default function RoleEditPage() {
  const { roleId: jdId } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const mode = searchParams.get('mode');
  const navigate = useNavigate();

  const { data: base, isResolving, isError, error: loadError } = useJob(jdId);
  const [form, setForm] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [sourceJdText, setSourceJdText] = useState('');
  const [jdTab, setJdTab] = useState('Paste text');
  const [parsing, setParsing] = useState(false);
  const [reExtracting, setReExtracting] = useState(false);
  const sourceJdRef = useRef('');

  useEffect(() => {
    if (isResolving) {
      setLoading(true);
      return;
    }
    if (!base) {
      setLoading(false);
      if (loadError) setError(loadError.message);
      return;
    }
    if (mode !== 'current' && mode !== 'new') {
      setLoading(false);
      return;
    }
    setForm(formFromSaved(base));
    const raw = composeJdDisplayText(base);
    sourceJdRef.current = raw;
    setSourceJdText(raw);
    setLoading(false);
  }, [base, isResolving, loadError, jdId, mode]);

  const setField = (key, value) => setForm((prev) => ({ ...prev, [key]: value }));

  const setSourceJd = useCallback((value) => {
    sourceJdRef.current = value;
    setSourceJdText(value);
  }, []);

  const applyParsed = (apiResult, sourceText = '') => {
    const payload = parsedJdPayload(apiResult);
    setForm((prev) => ({
      ...formFromParsed(payload),
      roleId: prev?.roleId || base?.roleId,
      jdCode: prev?.jdCode || base?.jdCode,
      jdVersion: prev?.jdVersion || base?.jdVersion,
    }));
    const raw = rawTextFromParseResult(apiResult, sourceText || sourceJdRef.current);
    if (raw) {
      sourceJdRef.current = raw;
      setSourceJdText(raw);
    }
    setJdTab('Paste text');
  };

  const handleParseText = async () => {
    if (!sourceJdText.trim()) return;
    const text = sourceJdText.trim();
    sourceJdRef.current = text;
    setReExtracting(true);
    setParsing(true);
    setError('');
    try {
      const result = await parseJobText(text);
      applyParsed(result, text);
    } catch (err) {
      setError(err.message);
    } finally {
      setParsing(false);
      setReExtracting(false);
    }
  };

  const handleFile = async (file) => {
    setParsing(true);
    setError('');
    try {
      const result = await parseJobFile(file);
      const text = rawTextFromParseResult(result, sourceJdRef.current);
      applyParsed(result, text);
    } catch (err) {
      setError(err.message);
    } finally {
      setParsing(false);
    }
  };

  const handleSave = async () => {
    if (!form || !base) return;
    setSaving(true);
    setError('');
    try {
      const extras =
        mode === 'new'
          ? { status: 'open' }
          : { status: base.roleStatus || base.status || 'open' };

      const payload = payloadFromForm(form, {
        ...extras,
        sourceJdText: sourceJdText.trim(),
      });

      const result =
        mode === 'new'
          ? await createJobVersion(jdId, payload)
          : await updateJob(jdId, payload);

      const id = result.jd_id || result.data?.id || jdId;
      invalidateLibraryData(queryClient);
      queryClient.invalidateQueries({ queryKey: queryKeys.job(id) });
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
          parsing={parsing}
          showRightParseLoading={parsing && reExtracting}
          hasParsedOnce
          jdTab={jdTab}
          setJdTab={setJdTab}
          sourceJdText={sourceJdText}
          setSourceJdText={setSourceJd}
          onParseText={handleParseText}
          onUpload={handleFile}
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