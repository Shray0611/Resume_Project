import React from 'react';
import { Sparkles } from 'lucide-react';
import CandidateLeftPanel from './CandidateLeftPanel';
import CandidateParseLoading from './CandidateParseLoading';
import CandidateProfileEditor from './CandidateProfileEditor';
import { Button, FieldInput, cn } from './ui';

function Field({ label, children, className }) {
  return (
    <label className={cn('block space-y-1.5', className)}>
      <span className="eyebrow text-[10px] text-gray-1000">{label}</span>
      {children}
    </label>
  );
}

export default function CandidateReviewForm({
  form,
  setField,
  setForm,
  parsedReady = false,
  parsing = false,
  showRightParseLoading = false,
  showLeftFileLoading = false,
  hasParsedOnce = false,
  resumeTab,
  setResumeTab,
  sourceResumeText,
  setSourceResumeText,
  onParseText,
  onUpload,
  candidateIdDraft,
  setCandidateIdDraft,
  resumeVersionDraft,
  setResumeVersionDraft,
  resumeCodePreview,
  candidateIdHint,
  candidateIdError,
  checkingCandidateId,
  idReadOnly = false,
  versionReadOnly = false,
  onSave,
  onCancel,
  saving = false,
  saveLabel = 'Create candidate',
  showAiVerifiedBanner = false,
  onBackToAi,
  showIdSection = true,
}) {
  if (!form) return null;

  const showFooter = parsedReady && (onSave || onCancel);

  const idSection =
    parsedReady && showIdSection ? (
      <section className="rounded-2xl border border-border bg-gray-100 p-1">
        <div className="grid gap-3 rounded-xl border border-border bg-card p-4 md:grid-cols-2">
          <Field label="Candidate ID">
            <FieldInput
              className="font-mono tnum"
              value={candidateIdDraft || ''}
              readOnly={idReadOnly}
              onChange={(e) => setCandidateIdDraft?.(e.target.value.toUpperCase())}
            />
            {checkingCandidateId && <p className="text-xs text-muted-foreground">Checking…</p>}
            {candidateIdError && <p className="text-xs text-destructive">{candidateIdError}</p>}
            {candidateIdHint && !candidateIdError && (
              <p className="text-xs text-muted-foreground">{candidateIdHint}</p>
            )}
          </Field>
          <Field label="Resume version">
            <div className="grid gap-2 sm:grid-cols-2">
              <FieldInput
                type="number"
                min={1}
                className="font-mono tnum"
                readOnly={versionReadOnly}
                value={resumeVersionDraft ?? ''}
                onChange={(e) =>
                  setResumeVersionDraft?.(e.target.value === '' ? '' : Number(e.target.value))
                }
              />
              <FieldInput
                className="bg-secondary font-mono tnum"
                readOnly
                value={resumeCodePreview || '—'}
                aria-label="Resume code"
              />
            </div>
          </Field>
        </div>
      </section>
    ) : null;

  const banner =
    showAiVerifiedBanner && parsedReady ? (
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-violet-500/35 bg-gradient-to-r from-violet-500/10 via-indigo-500/10 to-sky-500/10 px-4 py-2.5 text-xs">
        <span className="flex items-center gap-2 font-medium text-foreground">
          <Sparkles className="size-3.5 shrink-0 text-violet-400" />
          Review and edit any field before saving.
        </span>
        {onBackToAi && (
          <Button variant="outline" size="sm" onClick={onBackToAi}>
            Back to AI prompt
          </Button>
        )}
      </div>
    ) : null;

  const rightPane = showRightParseLoading ? (
    <CandidateParseLoading variant="panel" mode="parse" />
  ) : !parsedReady ? (
    <div className="flex min-h-[280px] items-center justify-center rounded-2xl border border-dashed border-border bg-card/50 p-10 text-center">
      <p className="max-w-sm text-sm leading-relaxed text-muted-foreground">
        Paste or upload a resume on the left, then choose{' '}
        <strong className="font-medium text-foreground">Extract details</strong> to edit the profile here.
      </p>
    </div>
  ) : (
    <>
      <CandidateProfileEditor
        form={form}
        setForm={setForm}
        setField={setField}
        idSection={idSection}
        banner={banner}
      />
      {showFooter ? <div className="h-24 shrink-0" aria-hidden /> : null}
    </>
  );

  const paneScrollClass =
    'h-0 min-h-0 flex-1 overflow-y-auto overflow-x-hidden overscroll-y-contain pr-1 [scrollbar-gutter:stable]';

  return (
    <div className="flex min-h-0 w-full flex-1 flex-col overflow-hidden">
      <div className="flex min-h-0 w-full flex-1 flex-col gap-4 overflow-hidden lg:flex-row lg:gap-6">
        <aside className="flex max-h-[min(58vh,560px)] min-h-[220px] min-w-0 shrink-0 flex-col gap-1 overflow-hidden lg:max-h-none lg:h-full lg:max-w-[min(440px,40%)] lg:basis-[min(440px,40%)]">
          <p className="eyebrow shrink-0 text-[9px] text-gray-1000">Source</p>
          <CandidateLeftPanel
            className="min-h-0 flex-1"
            resumeTab={resumeTab}
            setResumeTab={setResumeTab}
            sourceResumeText={sourceResumeText}
            setSourceResumeText={setSourceResumeText}
            onParseText={onParseText}
            onUpload={onUpload}
            parsing={parsing}
            showLeftFileLoading={showLeftFileLoading}
            hasParsedOnce={hasParsedOnce}
            reserveBottomBar={showFooter}
          />
        </aside>

        <div className="flex min-h-0 min-w-0 flex-1 flex-col gap-1 overflow-hidden">
          <p className="eyebrow shrink-0 text-[9px] text-gray-1000">Candidate details</p>
          <div className={cn(paneScrollClass, showFooter && 'pb-2')}>{rightPane}</div>
        </div>
      </div>

      {showFooter && (
        <div
          className="fixed inset-x-0 bottom-0 z-50 border-t border-border bg-background/95 shadow-[0_-8px_30px_-12px_rgba(0,0,0,0.45)] backdrop-blur-md md:left-[var(--sidebar-width,16rem)]"
          role="region"
          aria-label="Candidate actions"
        >
          <div className="mx-auto flex w-full max-w-[1440px] items-center justify-end gap-2 px-4 py-3 sm:px-6">
            {onCancel && (
              <Button variant="ghost" onClick={onCancel}>
                Cancel
              </Button>
            )}
            {onSave && (
              <Button
                variant="primary"
                onClick={() => {
                  document.activeElement?.blur?.();
                  onSave();
                }}
                disabled={saving || !!candidateIdError}
              >
                {saving ? 'Saving…' : saveLabel}
              </Button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}