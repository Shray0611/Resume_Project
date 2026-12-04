import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { Link, useNavigate } from 'react-router-dom';
import { SlidersHorizontal, Sparkles } from 'lucide-react';
import RoleAiIntake from '../../components/RoleAiIntake';
import RoleReviewForm from '../../components/RoleReviewForm';
import RoleParseLoading from '../../components/RoleParseLoading';
import { ensureMinParseDuration } from '../../utils/parseTiming';
import { checkRoleId, getNextRoleId, parseJobFile, parseJobText, saveJob } from '../../api/client';
import { invalidateLibraryData } from '../../api/hooks';
import { EMPTY_ROLE_FORM, formFromParsed, payloadFromForm } from '../../utils/jobForm';
import { parsedJdPayload, rawTextFromParseResult } from '../../utils/parseJdResult';
import { Banner, ScrollPage, cn } from '../../components/ui';

export default function RoleNewPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [entryMode, setEntryMode] = useState('ai');
  const [parsing, setParsing] = useState(false);
  const [parsedReady, setParsedReady] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [sourceJdText, setSourceJdText] = useState('');
  const [aiRawText, setAiRawText] = useState('');
  const [jdTab, setJdTab] = useState('Paste text');
  const [form, setForm] = useState(null);
  const parseStartedRef = useRef(0);

  const [roleIdDraft, setRoleIdDraft] = useState('');
  const [jdCodePreview, setJdCodePreview] = useState('');
  const [roleIdHint, setRoleIdHint] = useState('');
  const [roleIdError, setRoleIdError] = useState('');
  const [checkingRoleId, setCheckingRoleId] = useState(false);
  const [cameFromAi, setCameFromAi] = useState(false);
  const [hasParsedOnce, setHasParsedOnce] = useState(false);
  const [parseVia, setParseVia] = useState(null);
  const [reExtracting, setReExtracting] = useState(false);
  const sourceJdRef = useRef('');

  const enterManualReview = useCallback(() => {
    setEntryMode('manual');
    setForm((prev) => prev || { ...EMPTY_ROLE_FORM });
    setParsedReady(false);
    setHasParsedOnce(false);
  }, []);

  useEffect(() => {
    if (entryMode === 'manual' && !form && !parsing) {
      enterManualReview();
    }
  }, [entryMode, form, parsing, enterManualReview]);

  const loadNextRoleId = useCallback(async () => {
    try {
      const next = await getNextRoleId();
      setRoleIdDraft(next.roleId || '');
      setJdCodePreview(next.jdCode || '');
      setRoleIdHint(`Next available: ${next.roleId} · ${next.jdCode}`);
      setRoleIdError('');
    } catch {
      setRoleIdHint('');
    }
  }, []);

  const validateRoleId = useCallback(async (value) => {
    const id = (value || '').trim();
    if (!id) {
      setRoleIdError('Role ID is required.');
      return false;
    }
    setCheckingRoleId(true);
    setRoleIdError('');
    try {
      const result = await checkRoleId(id);
      if (!result.valid) {
        setRoleIdError('Use format HS-### (e.g. HS-005).');
        return false;
      }
      if (!result.available) {
        setRoleIdError(`${result.roleId} is already in use.`);
        return false;
      }
      setRoleIdDraft(result.roleId);
      setJdCodePreview(result.jdCode || '');
      setRoleIdHint(`${result.roleId} is available · JD ${result.jdCode}`);
      return true;
    } catch (err) {
      setRoleIdError(err.message);
      return false;
    } finally {
      setCheckingRoleId(false);
    }
  }, []);

  useEffect(() => {
    if (!parsedReady || !roleIdDraft) return;
    const timer = window.setTimeout(() => validateRoleId(roleIdDraft), 400);
    return () => window.clearTimeout(timer);
  }, [roleIdDraft, parsedReady, validateRoleId]);

  const applyParsed = async (apiResult, sourceText = '', viaAi = false) => {
    const payload = parsedJdPayload(apiResult);
    setForm(formFromParsed(payload));
    const raw = rawTextFromParseResult(apiResult, sourceText || sourceJdRef.current);
    if (raw) {
      sourceJdRef.current = raw;
      setSourceJdText(raw);
    }
    setJdTab('Paste text');
    setParsedReady(true);
    setHasParsedOnce(true);
    setEntryMode('manual');
    setCameFromAi(viaAi);
    await loadNextRoleId();
  };

  const beginParse = (via) => {
    parseStartedRef.current = Date.now();
    setParseVia(via);
    const isReextract = hasParsedOnce && via === 'text';
    setReExtracting(isReextract);
    setParsing(true);
    if (isReextract) setParsedReady(false);
    setError('');
    setForm((prev) => prev || { ...EMPTY_ROLE_FORM });
  };

  const endParse = async () => {
    await ensureMinParseDuration(parseStartedRef.current);
    setParsing(false);
    setReExtracting(false);
  };

  const runAiSetup = async () => {
    const text = aiRawText.trim();
    if (!text) {
      setError('Paste role data or choose an example to continue.');
      return;
    }
    sourceJdRef.current = text;
    setSourceJdText(text);
    beginParse('text');
    try {
      const result = await parseJobText(text);
      await applyParsed(result, text, true);
    } catch (err) {
      setError(err.message);
    } finally {
      await endParse();
    }
  };

  const handleFile = async (file) => {
    beginParse('file');
    try {
      const result = await parseJobFile(file);
      const text = rawTextFromParseResult(result, sourceJdRef.current);
      await applyParsed(result, text);
    } catch (err) {
      setError(err.message);
    } finally {
      await endParse();
    }
  };

  const handleFileFromIntake = async (file) => {
    setSourceJdText('');
    setAiRawText('');
    await handleFile(file);
  };

  const handleParseText = async () => {
    if (!sourceJdText.trim()) return;
    const text = sourceJdText.trim();
    sourceJdRef.current = text;
    beginParse('text');
    try {
      const result = await parseJobText(text);
      await applyParsed(result, text);
    } catch (err) {
      setError(err.message);
    } finally {
      await endParse();
    }
  };

  const handleSave = async () => {
    if (!form || !parsedReady) return;
    const ok = await validateRoleId(roleIdDraft);
    if (!ok) return;
    setSaving(true);
    setError('');
    try {
      const payload = payloadFromForm(form, {
        status: 'open',
        roleId: roleIdDraft,
        sourceJdText: sourceJdText.trim(),
      });
      const result = await saveJob(payload);
      invalidateLibraryData(queryClient);
      const id = result.jd_id || result.data?.id;
      if (id) navigate(`/roles/${id}`);
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const setField = (key, value) => setForm((prev) => ({ ...prev, [key]: value }));

  const setSourceJd = useCallback((value) => {
    sourceJdRef.current = value;
    setSourceJdText(value);
  }, []);

  const showRightParseLoading = parsing && reExtracting;
  const showLeftFileLoading = parsing && parseVia === 'file';

  const showSplit = entryMode === 'manual' && form;
  const showAiIntake = entryMode === 'ai' && !parsing;

  const switchToAi = () => {
    setEntryMode('ai');
    if (!parsedReady) {
      setForm(null);
    }
  };

  const modeToggle = showSplit ? (
    <div className="inline-flex items-center gap-1 rounded-2xl border border-border bg-gray-100 p-1">
      <button
        type="button"
        onClick={switchToAi}
        className="inline-flex h-8 items-center gap-1.5 rounded-xl px-3.5 text-xs text-muted-foreground transition-colors hover:text-foreground"
      >
        <Sparkles className="size-3.5 text-violet-500" />
        Find with AI
      </button>
      <span className="inline-flex h-8 items-center gap-1.5 rounded-xl border border-border bg-card px-3.5 text-xs text-foreground shadow-sm">
        <SlidersHorizontal className="size-3.5" />
        Manual
      </span>
    </div>
  ) : null;

  return (
    <ScrollPage
      scroll={!showSplit}
      className={cn(showSplit && 'flex h-full min-h-0 max-h-full flex-col gap-2', showAiIntake && 'max-w-none')}
    >
      {showSplit ? (
        <header className="flex shrink-0 flex-wrap items-center justify-between gap-2 py-0.5">
          <p className="text-xs text-muted-foreground">
            <Link to="/roles" className="hover:text-foreground">
              ← Back
            </Link>
            <span className="mx-1.5 text-border">·</span>
            Roles <span className="text-border">›</span> New role
          </p>
          {modeToggle}
        </header>
      ) : (
        <Link to="/roles" className="text-sm text-muted-foreground hover:text-foreground">
          ← Back to roles
        </Link>
      )}

      {error && <Banner variant="error">{error}</Banner>}

      {parsing && entryMode === 'ai' && <RoleParseLoading variant="fullscreen" />}

      {showAiIntake && (
        <RoleAiIntake
          value={aiRawText}
          onChange={setAiRawText}
          onSubmit={runAiSetup}
          onUploadFile={handleFileFromIntake}
          onManualSetup={enterManualReview}
          busy={parsing}
        />
      )}

      {showSplit && (
        <div className="flex min-h-0 flex-1 flex-col overflow-hidden">
          <RoleReviewForm
            mode="create"
            form={form || EMPTY_ROLE_FORM}
            setField={setField}
            setForm={setForm}
            parsedReady={parsedReady}
            parsing={parsing}
            showRightParseLoading={showRightParseLoading}
            showLeftFileLoading={showLeftFileLoading}
            hasParsedOnce={hasParsedOnce}
            jdTab={jdTab}
            setJdTab={setJdTab}
            sourceJdText={sourceJdText}
            setSourceJdText={setSourceJd}
            onParseText={handleParseText}
            onUpload={handleFile}
            roleIdDraft={roleIdDraft}
            setRoleIdDraft={setRoleIdDraft}
            jdCodePreview={jdCodePreview}
            roleIdHint={roleIdHint}
            roleIdError={roleIdError}
            checkingRoleId={checkingRoleId}
            onSave={handleSave}
            onCancel={() => navigate('/roles')}
            saving={saving}
            saveLabel="Save role (v1)"
            showAiVerifiedBanner={cameFromAi}
            onBackToAi={switchToAi}
          />
        </div>
      )}
    </ScrollPage>
  );
}