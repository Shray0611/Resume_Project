import React, { useRef } from 'react';
import { FileText, Sparkles, Upload } from 'lucide-react';
import ResumeUploader from './ResumeUploader';
import CandidateParseLoading from './CandidateParseLoading';
import { EXAMPLE_RESUME_RAW, RESUME_SOURCE_TABS } from '../utils/resumeSource';
import { AutoGrowTextarea, Button, cn } from './ui';

const rawTextareaClass =
  'min-h-[280px] w-full resize-y rounded-2xl border border-input bg-background px-4 py-3 font-mono text-[13px] leading-relaxed text-foreground focus-ring';

export default function CandidateLeftPanel({
  className,
  resumeTab,
  setResumeTab,
  sourceResumeText,
  setSourceResumeText,
  onParseText,
  onUpload,
  parsing = false,
  showLeftFileLoading = false,
  hasParsedOnce = false,
  reserveBottomBar = false,
}) {
  const fileRef = useRef(null);
  const onPasteTab = resumeTab === 'Paste text';
  const canExtract = onPasteTab && Boolean(sourceResumeText?.trim());

  return (
    <div className={cn('flex min-h-0 flex-1 flex-col overflow-hidden', className)}>
      <div className="min-h-0 flex-1 overflow-y-auto overflow-x-hidden overscroll-y-contain pr-1 [scrollbar-gutter:stable]">
        <div className="space-y-4 pb-3">
          <section className="rounded-2xl border border-border bg-gray-100 p-1">
            <div className="rounded-xl border border-border bg-card">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border px-5 py-3.5">
                <h2 className="flex items-center gap-2 text-sm font-semibold text-foreground">
                  <FileText className="size-4 text-muted-foreground" />
                  Resume source
                </h2>
                {(onPasteTab || !sourceResumeText?.trim()) && !hasParsedOnce && (
                  <button
                    type="button"
                    className="text-xs font-medium text-muted-foreground transition-colors hover:text-foreground"
                    onClick={() => setSourceResumeText(EXAMPLE_RESUME_RAW)}
                  >
                    Use example
                  </button>
                )}
              </div>

              <div className="space-y-3 px-5 py-4">
                <div className="inline-flex gap-0.5 rounded-xl border border-border bg-secondary/50 p-0.5">
                  {RESUME_SOURCE_TABS.map((opt) => (
                    <button
                      key={opt}
                      type="button"
                      onClick={() => setResumeTab(opt)}
                      className={cn(
                        'rounded-lg px-3 py-1.5 text-[11px] font-medium transition-colors sm:text-xs',
                        resumeTab === opt
                          ? 'bg-card text-foreground shadow-sm'
                          : 'text-muted-foreground hover:text-foreground',
                      )}
                    >
                      {opt}
                    </button>
                  ))}
                </div>

                {resumeTab === 'Upload file' && (
                  <div className="space-y-3">
                    {showLeftFileLoading ? (
                      <CandidateParseLoading variant="panel" mode="parse" />
                    ) : (
                      <>
                        <ResumeUploader
                          onUpload={onUpload}
                          isLoading={parsing}
                          title="Drop resume PDF or TXT"
                          hint="We extract text, then run AI parsing"
                        />
                        <Button
                          variant="outline"
                          size="sm"
                          icon={<Upload className="size-3.5" />}
                          onClick={() => fileRef.current?.click()}
                          disabled={parsing}
                        >
                          Choose file
                        </Button>
                        <input
                          ref={fileRef}
                          type="file"
                          accept=".pdf,.txt"
                          className="hidden"
                          onChange={(e) => {
                            const file = e.target.files?.[0];
                            if (file) onUpload(file);
                            e.target.value = '';
                          }}
                        />
                      </>
                    )}
                  </div>
                )}

                {onPasteTab && (
                  <>
                    <p className="eyebrow text-[9px] text-gray-1000">
                      {hasParsedOnce ? 'Raw resume text' : 'Paste resume text'}
                    </p>
                    <AutoGrowTextarea
                      className={rawTextareaClass}
                      value={sourceResumeText}
                      onChange={(e) => setSourceResumeText(e.target.value)}
                      placeholder="Paste or edit full resume text…"
                      minRows={14}
                      spellCheck={false}
                    />
                    <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                      <p className="text-xs text-muted-foreground">
                        {hasParsedOnce
                          ? 'Edit text, then re-extract to refresh fields on the right.'
                          : 'Paste or upload, then extract candidate details.'}
                      </p>
                      <Button
                        variant="primary"
                        size="sm"
                        className="shrink-0 gap-1.5"
                        disabled={!canExtract || parsing}
                        onClick={onParseText}
                      >
                        <Sparkles className="size-3.5" />
                        {parsing
                          ? 'Extracting…'
                          : hasParsedOnce
                            ? 'Re-extract details'
                            : 'Extract details'}
                      </Button>
                    </div>
                  </>
                )}
              </div>
            </div>
          </section>
        </div>
        {reserveBottomBar ? <div className="h-20 shrink-0" aria-hidden /> : null}
      </div>
    </div>
  );
}