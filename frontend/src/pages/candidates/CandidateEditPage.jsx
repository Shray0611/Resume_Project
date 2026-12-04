import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import CandidateReviewForm from '../../components/CandidateReviewForm';
import CandidateParseLoading from '../../components/CandidateParseLoading';
import { ensureMinParseDuration } from '../../utils/parseTiming';
import {
  checkCandidateId,
  getResume,
  parseResumeFile,
  parseResumeText,
  saveResume,
  updateResume,
} from '../../api/client';
import {
  formFromSaved,
  payloadFromForm,
  parsedResumePayload,
  rawTextFromParseResult,
  resumeCodePreview as formatResumeCode,
} from '../../utils/candidateForm';
import { candidateKey, resumeVersion, resumeVersionCode } from '../../utils/candidateHelpers';
import { Banner, PageHeader, ScrollPage } from '../../components/ui';

export default function CandidateEditPage() {
  const { candidateId: resumeId } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const mode = searchParams.get('mode');
  const navigate = useNavigate();

  const [form, setForm] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [parsing, setParsing] = useState(false);
  const [reExtracting, setReExtracting] = useState(false);
  const [error, setError] = useState('');
  const [sourceResumeText, setSourceResumeText] = useState('');
  const [resumeTab, setResumeTab] = useState('Paste text');
  const [meta, setMeta] = useState(null);
  const [resumeVersionDraft, setResumeVersionDraft] = useState('');
  const [candidateIdHint, setCandidateIdHint] = useState('');
  const [candidateIdError, setCandidateIdError] = useState('');
  const [checkingCandidateId, setCheckingCandidateId] = useState(false);
  const sourceResumeRef = useRef('');
  const parseStartedRef = useRef(0);
  const versionTouched = useRef(false);
  const checkSeq = useRef(0);

  useEffect(() => {
    setLoading(true);
    getResume(resumeId)
      .then((detail) => {
        setMeta(detail);
        setForm(formFromSaved(detail));
        const raw = detail.sourceRawText || detail.raw_parsed?.raw_text || '';
        sourceResumeRef.current = raw;
        setSourceResumeText(raw);
        setResumeVersionDraft(detail.resumeVersion ?? 1);
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [resumeId]);

  useEffect(() => {
    if (mode !== 'new' || !meta?.candidateId) return;
    let cancelled = false;
    checkCandidateId(meta.candidateId)
      .then((result) => {
        if (cancelled || versionTouched.current) return;
        setResumeVersionDraft(result.resumeVersion || 1);
        setCandidateIdHint(`Next open version · ${result.resumeCode}`);
        setCandidateIdError('');
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [mode, meta?.candidateId]);

  useEffect(() => {
    if (mode !== 'new' || !meta?.candidateId || resumeVersionDraft === '') return;
    const seq = ++checkSeq.current;
    const timer = window.setTimeout(async () => {
      setCheckingCandidateId(true);
      try {
        const result = await checkCandidateId(meta.candidateId, resumeVersionDraft);
        if (seq !== checkSeq.current) return;
        if (!result.versionAvailable) {
          setCandidateIdError(`${result.resumeCode} is already saved.`);
          setCandidateIdHint('');
        } else {
          setCandidateIdError('');
          setCandidateIdHint(`${result.candidateId} · resume v${resumeVersionDraft}`);
        }
      } catch (err) {
        if (seq === checkSeq.current) setCandidateIdError(err.message);
      } finally {
        if (seq === checkSeq.current) setCheckingCandidateId(false);
      }
    }, 400);
    return () => window.clearTimeout(timer);
  }, [mode, meta?.candidateId, resumeVersionDraft]);

  const setSourceResume = useCallback((value) => {
    sourceResumeRef.current = value;
    setSourceResumeText(value);
  }, []);

  const handleParseText = async () => {
    if (!sourceResumeText.trim()) return;
    const text = sourceResumeText.trim();
    sourceResumeRef.current = text;
    setReExtracting(true);
    setParsing(true);
    setError('');
    parseStartedRef.current = Date.now();
    try {
      const result = await parseResumeText(text);
      const payload = parsedResumePayload(result);
      setForm(formFromSaved({ ...meta, raw_parsed: payload }));
      const raw = rawTextFromParseResult(result, text);
      if (raw) setSourceResume(raw);
      setResumeTab('Paste text');
    } catch (err) {
      setError(err.message);
    } finally {
      await ensureMinParseDuration(parseStartedRef.current);
      setParsing(false);
      setReExtracting(false);
    }
  };

  const handleFile = async (file) => {
    setParsing(true);
    setError('');
    parseStartedRef.current = Date.now();
    try {
      const result = await parseResumeFile(file);
      const text = rawTextFromParseResult(result, '');
      if (text) setSourceResume(text);
      const payload = parsedResumePayload(result);
      setForm(formFromSaved({ raw_parsed: payload, name: payload.name }));
      setResumeTab('Paste text');
    } catch (err) {
      setError(err.message);
    } finally {
      await ensureMinParseDuration(parseStartedRef.current);
      setParsing(false);
      setReExtracting(false);
    }
  };

  const handleSave = async () => {
    if (!form || !meta) return;
    if (mode === 'new' && candidateIdError) return;
    setSaving(true);
    setError('');
    const started = Date.now();
    try {
      const payload = payloadFromForm(form, {
        sourceResumeText: sourceResumeText.trim(),
        sourceLabel: meta?.sourceLabel,
        candidateId: mode === 'new' ? meta.candidateId : undefined,
        resumeVersion: mode === 'new' ? resumeVersionDraft : undefined,
      });
      if (mode === 'new') {
        const result = await saveResume(payload);
        await ensureMinParseDuration(started);
        const id = result.resume_id;
        if (id) navigate(`/candidates/${id}`);
        else setSaving(false);
        return;
      }
      await updateResume(resumeId, payload);
      await ensureMinParseDuration(started);
      navigate(`/candidates/${resumeId}`);
    } catch (err) {
      setError(err.message);
      setSaving(false);
    }
  };

  const setField = (key, value) => setForm((prev) => ({ ...prev, [key]: value }));

  if (!mode) {
    if (loading) {
      return (
        <ScrollPage>
          <p className="text-sm text-muted-foreground">Loading…</p>
        </ScrollPage>
      );
    }
    if (error || !meta) {
      return (
        <ScrollPage>
          <Link to="/candidates" className="text-sm text-muted-foreground hover:text-foreground">
            ← Back to candidates
          </Link>
          <Banner variant="error">{error || 'Candidate not found.'}</Banner>
        </ScrollPage>
      );
    }
    const v = resumeVersion(meta);
    return (
      <ScrollPage>
        <Link to={`/candidates/${resumeId}`} className="text-sm text-muted-foreground hover:text-foreground">
          ← Back to candidate
        </Link>
        <PageHeader
          title="Edit candidate"
          meta={`${candidateKey(meta)} · ${resumeVersionCode(meta)} · Choose how to save changes.`}
        />
        <div className="max-w-md space-y-3">
          <button
            type="button"
            onClick={() => setSearchParams({ mode: 'current' })}
            className="w-full rounded-xl border border-border px-4 py-3 text-left transition-colors hover:border-gray-700 hover:bg-secondary"
          >
            <p className="font-medium text-foreground">Edit current version</p>
            <p className="mt-0.5 text-xs text-muted-foreground">
              Updates v{v} in place ({resumeVersionCode(meta)}).
            </p>
          </button>
          <button
            type="button"
            onClick={() => setSearchParams({ mode: 'new' })}
            className="w-full rounded-xl border border-border px-4 py-3 text-left transition-colors hover:border-gray-700 hover:bg-secondary"
          >
            <p className="font-medium text-foreground">Create new version</p>
            <p className="mt-0.5 text-xs text-muted-foreground">
              New resume on {candidateKey(meta)} · next open version is filled in for you.
            </p>
          </button>
        </div>
      </ScrollPage>
    );
  }

  if (loading) {
    return (
      <ScrollPage>
        <p className="text-sm text-muted-foreground">Loading profile…</p>
      </ScrollPage>
    );
  }

  const v = resumeVersion(meta);
  const nextPreview = formatResumeCode(meta?.candidateId, resumeVersionDraft);
  const title = mode === 'new' ? `New version (${nextPreview})` : `Edit version ${v}`;

  return (
    <ScrollPage scroll={!saving} className="flex h-full min-h-0 max-h-full flex-col gap-2">
      {saving && <CandidateParseLoading variant="fullscreen" mode="save" title="Saving profile" />}

      <header className="shrink-0 py-0.5">
        <p className="text-xs text-muted-foreground">
          <Link to={`/candidates/${resumeId}`} className="hover:text-foreground">
            ← Back to candidate
          </Link>
        </p>
        <p className="mt-1 text-sm font-semibold text-foreground">{title}</p>
        {meta && mode === 'current' && (
          <p className="mt-1 font-mono text-[10px] text-muted-foreground tnum">
            {candidateKey(meta)} · {resumeVersionCode(meta)} · v{v}
          </p>
        )}
      </header>

      {error && !saving && <Banner variant="error">{error}</Banner>}

      {!saving && form && (
        <div className="flex min-h-0 flex-1 flex-col overflow-hidden">
          <CandidateReviewForm
            form={form}
            setField={setField}
            setForm={setForm}
            parsedReady
            parsing={parsing}
            showRightParseLoading={reExtracting && parsing}
            showLeftFileLoading={parsing && resumeTab === 'Upload file'}
            hasParsedOnce
            resumeTab={resumeTab}
            setResumeTab={setResumeTab}
            sourceResumeText={sourceResumeText}
            setSourceResumeText={setSourceResume}
            onParseText={handleParseText}
            onUpload={handleFile}
            showIdSection
            candidateIdDraft={meta?.candidateId || ''}
            resumeVersionDraft={mode === 'new' ? resumeVersionDraft : v}
            setResumeVersionDraft={(value) => {
              versionTouched.current = true;
              setResumeVersionDraft(value);
            }}
            resumeCodePreview={mode === 'new' ? nextPreview : resumeVersionCode(meta)}
            candidateIdHint={mode === 'new' ? candidateIdHint : 'This version stays on the same candidate.'}
            candidateIdError={mode === 'new' ? candidateIdError : ''}
            checkingCandidateId={mode === 'new' && checkingCandidateId}
            idReadOnly
            versionReadOnly={mode !== 'new'}
            onSave={handleSave}
            onCancel={() => navigate(`/candidates/${resumeId}`)}
            saving={saving}
            saveLabel={mode === 'new' ? `Save as ${nextPreview}` : 'Save changes'}
          />
        </div>
      )}
    </ScrollPage>
  );
}