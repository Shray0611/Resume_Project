import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { Link, useNavigate } from 'react-router-dom';
import { SlidersHorizontal, Sparkles } from 'lucide-react';
import CandidateAiIntake from '../../components/CandidateAiIntake';
import CandidateReviewForm from '../../components/CandidateReviewForm';
import CandidateParseLoading from '../../components/CandidateParseLoading';
import { ensureMinParseDuration } from '../../utils/parseTiming';
import {
  checkCandidateId,
  getNextCandidateId,
  parseResumeFile,
  parseResumeText,
  saveResume,
} from '../../api/client';
import { invalidateLibraryData } from '../../api/hooks';
import {
  EMPTY_CANDIDATE_FORM,
  formFromParsed,
  parsedResumePayload,
  payloadFromForm,
  rawTextFromParseResult,
  resumeCodePreview as formatResumeCode,
} from '../../utils/candidateForm';
import { Banner, ScrollPage, cn } from '../../components/ui';

export default function CandidateNewPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [entryMode, setEntryMode] = useState('ai');
  const [parsing, setParsing] = useState(false);
  const [parsedReady, setParsedReady] = useState(false);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState('');
  const [sourceResumeText, setSourceResumeText] = useState('');
  const [aiRawText, setAiRawText] = useState('');
  const [resumeTab, setResumeTab] = useState('Paste text');
  const [form, setForm] = useState(null);
  const [uploadFileName, setUploadFileName] = useState('');
  const parseStartedRef = useRef(0);
  const sourceResumeRef = useRef('');
  const idDraftRef = useRef('');
  const checkSeq = useRef(0);

  const [candidateIdDraft, setCandidateIdDraft] = useState('');
  const [resumeVersionDraft, setResumeVersionDraft] = useState(1);
  const [resumeCodePreview, setResumeCodePreview] = useState('');
  const [candidateIdHint, setCandidateIdHint] = useState('');
  const [candidateIdError, setCandidateIdError] = useState('');
  const [checkingCandidateId, setCheckingCandidateId] = useState(false);
  const [cameFromAi, setCameFromAi] = useState(false);
  const [hasParsedOnce, setHasParsedOnce] = useState(false);
  const [parseVia, setParseVia] = useState(null);
  const [reExtracting, setReExtracting] = useState(false);

  const enterManualReview = useCallback(() => {
    setEntryMode('manual');
    setForm((prev) => prev || { ...EMPTY_CANDIDATE_FORM });
    setParsedReady(false);
    setHasParsedOnce(false);
  }, []);

  useEffect(() => {
    if (entryMode === 'manual' && !form && !parsing) {
      enterManualReview();
    }
  }, [entryMode, form, parsing, enterManualReview]);

  useEffect(() => {
    idDraftRef.current = candidateIdDraft;
  }, [candidateIdDraft]);

  useEffect(() => {
    setResumeCodePreview(formatResumeCode(candidateIdDraft, resumeVersionDraft));
  }, [candidateIdDraft, resumeVersionDraft]);

  const loadNextCandidateId = useCallback(async () => {
    if (idDraftRef.current) return;
    try {
      const next = await getNextCandidateId();
      if (idDraftRef.current) return;
      setCandidateIdDraft(next.candidateId || '');
      setResumeVersionDraft(next.resumeVersion ?? 1);
      setCandidateIdHint(`Next available: ${next.candidateId} · ${next.resumeCode}`);
      setCandidateIdError('');
    } catch {
      setCandidateIdHint('');
    }
  }, []);

  const validateCandidateId = useCallback(async (cid, ver) => {
    const id = (cid || '').trim();
    const seq = ++checkSeq.current;
    if (!id) {
      setCandidateIdError('Candidate ID is required.');
      return false;
    }
    setCheckingCandidateId(true);
    setCandidateIdError('');
    try {
      const result = await checkCandidateId(id, ver);
      if (seq !== checkSeq.current) return false;
      if (!result.valid) {
        setCandidateIdError('Use format HS-C-### (e.g. HS-C-007).');
        return false;
      }
      if (!result.versionAvailable) {
        setCandidateIdError(`${result.resumeCode} is already saved.`);
        return false;
      }
      setCandidateIdHint(
        result.exists
          ? `${result.candidateId} · resume v${ver}`
          : `${result.candidateId} is available · ${result.resumeCode}`,
      );
      return true;
    } catch (err) {
      if (seq !== checkSeq.current) return false;
      setCandidateIdError(err.message);
      return false;
    } finally {
      if (seq === checkSeq.current) setCheckingCandidateId(false);
    }
  }, []);

  useEffect(() => {
    if (!parsedReady || !candidateIdDraft) return;
    const timer = window.setTimeout(
      () => validateCandidateId(candidateIdDraft, resumeVersionDraft),
      400,
    );
    return () => window.clearTimeout(timer);
  }, [candidateIdDraft, resumeVersionDraft, parsedReady, validateCandidateId]);

  const applyParsed = async (apiResult, sourceText = '', viaAi = false) => {
    const payload = parsedResumePayload(apiResult);
    setForm(formFromParsed(payload));
    const raw = rawTextFromParseResult(apiResult, sourceText || sourceResumeRef.current);
    if (raw) {
      sourceResumeRef.current = raw;
      setSourceResumeText(raw);
    }
    setResumeTab('Paste text');
    setParsedReady(true);
    setHasParsedOnce(true);
    setEntryMode('manual');
    setCameFromAi(viaAi);
    await loadNextCandidateId();
  };

  const beginParse = (via) => {
    parseStartedRef.current = Date.now();
    setParseVia(via);
    const isReextract = hasParsedOnce && via === 'text';
    setReExtracting(isReextract);
    setParsing(true);
    if (isReextract) setParsedReady(false);
    setError('');
    setForm((prev) => prev || { ...EMPTY_CANDIDATE_FORM });
  };

  const endParse = async () => {
    await ensureMinParseDuration(parseStartedRef.current);
    setParsing(false);
    setReExtracting(false);
  };

  const runAiSetup = async () => {
    const text = aiRawText.trim();
    if (!text) {
      setError('Paste resume text or choose the example to continue.');
      return;
    }
    sourceResumeRef.current = text;
    setSourceResumeText(text);
    beginParse('text');
    try {
      const result = await parseResumeText(text);
      await applyParsed(result, text, true);
    } catch (err) {
      setError(err.message);
    } finally {
      await endParse();
    }
  };

  const handleFile = async (file) => {
    setUploadFileName(file.name || 'Resume');
    setResumeTab('Paste text');
    beginParse('file');
    try {
      const result = await parseResumeFile(file);
      const text = rawTextFromParseResult(result, '');
      if (text) {
        sourceResumeRef.current = text;
        setSourceResumeText(text);
      }
      await applyParsed(result, text);
    } catch (err) {
      setError(err.message);
    } finally {
      await endParse();
    }
  };

  const handleFileFromIntake = async (file) => {
    setSourceResumeText('');
    setAiRawText('');
    await handleFile(file);
  };

  const handleParseText = async () => {
    if (!sourceResumeText.trim()) return;
    const text = sourceResumeText.trim();
    sourceResumeRef.current = text;
    beginParse('text');
    try {
      const result = await parseResumeText(text);
      await applyParsed(result, text);
    } catch (err) {
      setError(err.message);
    } finally {
      await endParse();
    }
  };

  const setSourceResume = useCallback((value) => {
    sourceResumeRef.current = value;
    setSourceResumeText(value);
  }, []);

  const handleSave = async () => {
    if (!form || !parsedReady) return;
    if (!form.name?.trim()) {
      setError('Full name is required.');
      return;
    }
    const ok = await validateCandidateId(candidateIdDraft, resumeVersionDraft);
    if (!ok) return;
    setCreating(true);
    setError('');
    const saveStarted = Date.now();
    try {
      const label = uploadFileName ? uploadFileName.replace(/\.[^.]+$/, '') : 'Resume';
      const payload = payloadFromForm(form, {
        sourceResumeText: sourceResumeText.trim(),
        sourceLabel: label,
        candidateId: candidateIdDraft,
        resumeVersion: resumeVersionDraft,
      });
      const result = await saveResume(payload);
      invalidateLibraryData(queryClient);
      await ensureMinParseDuration(saveStarted);
      const id = result.resume_id;
      if (id) navigate(`/candidates/${id}`);
      else setCreating(false);
    } catch (err) {
      setError(err.message);
      setCreating(false);
    }
  };

  const setField = (key, value) => setForm((prev) => ({ ...prev, [key]: value }));

  const showRightParseLoading = parsing && reExtracting;
  const showLeftFileLoading = parsing && parseVia === 'file';
  const showSplit = entryMode === 'manual' && form;
  const showAiIntake = entryMode === 'ai' && !parsing && !creating;

  const switchToAi = () => {
    setEntryMode('ai');
    if (!parsedReady) setForm(null);
  };

  const modeToggle = showSplit ? (
    <div className="inline-flex items-center gap-1 rounded-2xl border border-border bg-gray-100 p-1">
      <button
        type="button"
        onClick={switchToAi}
        className="inline-flex h-8 items-center gap-1.5 rounded-xl px-3.5 text-xs text-muted-foreground transition-colors hover:text-foreground"
      >
        <Sparkles className="size-3.5 text-violet-400" />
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
      scroll={!showSplit || creating}
      className={cn(showSplit && !creating && 'flex h-full min-h-0 max-h-full flex-col gap-2', showAiIntake && 'max-w-none')}
    >
      {creating && <CandidateParseLoading variant="fullscreen" mode="save" />}

      {showSplit ? (
        <header className="flex shrink-0 flex-wrap items-center justify-between gap-2 py-0.5">
          <p className="text-xs text-muted-foreground">
            <Link to="/candidates" className="hover:text-foreground">
              ← Back
            </Link>
            <span className="mx-1.5 text-border">·</span>
            Candidates <span className="text-border">›</span> New candidate
          </p>
          {modeToggle}
        </header>
      ) : (
        !creating && (
          <Link to="/candidates" className="text-sm text-muted-foreground hover:text-foreground">
            ← Back to candidates
          </Link>
        )
      )}

      {error && !creating && <Banner variant="error">{error}</Banner>}

      {parsing && entryMode === 'ai' && <CandidateParseLoading variant="fullscreen" mode="parse" />}

      {showAiIntake && (
        <CandidateAiIntake
          value={aiRawText}
          onChange={setAiRawText}
          onSubmit={runAiSetup}
          onUploadFile={handleFileFromIntake}
          onManualSetup={enterManualReview}
          busy={parsing}
        />
      )}

      {showSplit && !creating && (
        <div className="flex min-h-0 flex-1 flex-col overflow-hidden">
          <CandidateReviewForm
            form={form || EMPTY_CANDIDATE_FORM}
            setField={setField}
            setForm={setForm}
            parsedReady={parsedReady}
            parsing={parsing}
            showRightParseLoading={showRightParseLoading}
            showLeftFileLoading={showLeftFileLoading}
            hasParsedOnce={hasParsedOnce}
            resumeTab={resumeTab}
            setResumeTab={setResumeTab}
            sourceResumeText={sourceResumeText}
            setSourceResumeText={setSourceResume}
            onParseText={handleParseText}
            onUpload={handleFile}
            candidateIdDraft={candidateIdDraft}
            setCandidateIdDraft={setCandidateIdDraft}
            resumeVersionDraft={resumeVersionDraft}
            setResumeVersionDraft={setResumeVersionDraft}
            resumeCodePreview={resumeCodePreview}
            candidateIdHint={candidateIdHint}
            candidateIdError={candidateIdError}
            checkingCandidateId={checkingCandidateId}
            onSave={handleSave}
            onCancel={() => navigate('/candidates')}
            saving={creating}
            saveLabel="Create candidate"
            showAiVerifiedBanner={cameFromAi}
            onBackToAi={switchToAi}
          />
        </div>
      )}
    </ScrollPage>
  );
}