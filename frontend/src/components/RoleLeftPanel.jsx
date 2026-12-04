import React from 'react';
import { Building2, FileText, GitBranch, Sparkles } from 'lucide-react';
import ResumeUploader from './ResumeUploader';
import RoleParseLoading from './RoleParseLoading';
import { EXAMPLE_JD_RAW, JD_SOURCE_TABS } from '../utils/jdSource';
import { AutoGrowTextarea, Button, cn } from './ui';

const panelInput =
  'h-10 w-full rounded-2xl border border-input bg-background px-3.5 text-sm text-foreground shadow-sm focus-ring';

function SectionShell({ icon, title, badge, children, className }) {
  return (
    <section className={cn('rounded-2xl border border-border bg-gray-100 p-1', className)}>
      <div className="rounded-xl border border-border bg-card">
        <h2 className="flex items-center gap-2 border-b border-border px-5 py-3.5 text-sm font-semibold text-foreground">
          {icon}
          {title}
          {badge}
        </h2>
        <div className="px-5 py-4">{children}</div>
      </div>
    </section>
  );
}

function FormField({ label, optional, children, className }) {
  return (
    <label className={cn('block', className)}>
      <span className="mb-1.5 flex min-h-[15px] items-center gap-1.5">
        <span className="eyebrow text-[10px] text-gray-1000">{label}</span>
        {optional ? <span className="text-[10px] text-muted-foreground">(optional)</span> : null}
      </span>
      {children}
    </label>
  );
}

function Divider() {
  return <div className="my-4 border-t border-border" role="presentation" />;
}

function Segment({ value, onChange, options }) {
  return (
    <div className="-mx-1 overflow-x-auto pb-0.5">
      <div className="inline-flex min-w-full gap-0.5 rounded-xl border border-border bg-secondary/50 p-0.5 sm:min-w-0">
        {options.map((opt) => (
          <button
            key={opt}
            type="button"
            onClick={() => onChange(opt)}
            className={cn(
              'whitespace-nowrap rounded-lg px-2.5 py-1.5 text-[11px] font-medium transition-colors sm:px-3 sm:text-xs',
              value === opt ? 'bg-card text-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground',
            )}
          >
            {opt}
          </button>
        ))}
      </div>
    </div>
  );
}

const rawTextareaClass =
  'min-h-[240px] w-full resize-y rounded-2xl border border-input bg-background px-4 py-3 font-mono text-[13px] leading-relaxed text-foreground focus-ring';

export default function RoleLeftPanel({
  className,
  form,
  setField,
  jdTab,
  setJdTab,
  sourceJdText,
  setSourceJdText,
  onParseText,
  onUpload,
  parsing = false,
  showLeftFileLoading = false,
  hasParsedOnce = false,
  reserveBottomBar = false,
  showContextFields = false,
}) {
  const contact = form?.hiringContact || {};
  const contactName = form?.contactName ?? contact.name ?? '';
  const contactEmail = form?.contactEmail ?? contact.email ?? '';

  const canExtract =
    Boolean(sourceJdText?.trim()) && (jdTab === 'Paste text' || hasParsedOnce);

  const showPasteEditor = jdTab === 'Paste text' || hasParsedOnce;

  return (
    <div className={cn('flex min-h-0 flex-1 flex-col overflow-hidden', className)}>
      <div className="min-h-0 flex-1 overflow-y-auto overflow-x-hidden overscroll-y-contain pr-1 [scrollbar-gutter:stable]">
        <div className="space-y-4 pb-3">
          <SectionShell icon={<Building2 className="size-4 text-muted-foreground" />} title="Company">
            <FormField label="Company name">
              <input
                className={panelInput}
                value={form?.company || ''}
                onChange={(e) => setField('company', e.target.value)}
                placeholder="e.g. Northwind Pay"
              />
            </FormField>

            <Divider />

            <FormField label="Company industry">
              <input
                className={panelInput}
                value={form?.industry || ''}
                onChange={(e) => setField('industry', e.target.value)}
                placeholder="e.g. Payments / Fintech"
              />
            </FormField>

            <Divider />

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <FormField label="Contact name" optional>
                <input
                  className={panelInput}
                  value={contactName}
                  onChange={(e) => setField('contactName', e.target.value)}
                  placeholder="Sean Ellis"
                />
              </FormField>
              <FormField label="Contact email" optional>
                <input
                  type="email"
                  className={panelInput}
                  value={contactEmail}
                  onChange={(e) => setField('contactEmail', e.target.value)}
                  placeholder="name@company.com"
                />
              </FormField>
            </div>

            {showContextFields ? (
              <>
                <Divider />
                <div className="space-y-3">
                  <h3 className="flex items-center gap-2 text-sm font-semibold text-foreground">
                    <Building2 className="size-4 text-muted-foreground" />
                    Company summary
                  </h3>
                  <p className="eyebrow text-[9px] text-gray-1000">Context only</p>
                  <AutoGrowTextarea
                    minRows={4}
                    value={form?.companySummary || ''}
                    onChange={(e) => setField('companySummary', e.target.value)}
                    placeholder="Company mission, product, stage, and culture from the JD…"
                  />
                  <p className="text-[10px] text-muted-foreground">Context only · not used in resume scoring</p>
                </div>
              </>
            ) : null}
          </SectionShell>

          <SectionShell
            icon={<FileText className="size-4 text-muted-foreground" />}
            title="Job description"
            badge={<span className="eyebrow ml-1 text-[9px] font-normal text-gray-1000">REQUIRED</span>}
          >
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <Segment value={jdTab} onChange={setJdTab} options={JD_SOURCE_TABS} />
              {(jdTab === 'Paste text' || !sourceJdText?.trim()) && (
                <button
                  type="button"
                  className="text-xs font-medium text-muted-foreground transition-colors hover:text-foreground"
                  onClick={() => setSourceJdText(EXAMPLE_JD_RAW)}
                >
                  Use example JD
                </button>
              )}
            </div>

            {showPasteEditor && (
              <>
                <textarea
                  className={rawTextareaClass}
                  value={sourceJdText}
                  onChange={(e) => setSourceJdText(e.target.value)}
                  placeholder="Paste raw JD & intake notes — company line, call link, bullets…"
                  spellCheck={false}
                />
                <div className="mt-3 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                  <p className="text-xs text-muted-foreground">
                    {hasParsedOnce
                      ? 'Edit raw JD, then re-extract to refresh the right panel.'
                      : 'Paste or upload a JD, then extract role details.'}
                  </p>
                  <Button
                    variant="primary"
                    className="w-full shrink-0 gap-1.5 sm:w-auto"
                    disabled={parsing || !canExtract}
                    onClick={onParseText}
                  >
                    <Sparkles className="size-3.5" />
                    {parsing
                      ? 'Extracting…'
                      : hasParsedOnce
                        ? 'Re-extract role details'
                        : 'Extract role details'}
                  </Button>
                </div>
              </>
            )}

            {jdTab === 'Upload file' && !hasParsedOnce && (
              <>
                {showLeftFileLoading ? (
                  <RoleParseLoading variant="panel" title="Reading your job description" />
                ) : (
                  <ResumeUploader onUpload={onUpload} isLoading={false} title="Drop a job description" hint="PDF or TXT" />
                )}
              </>
            )}
          </SectionShell>
          {reserveBottomBar ? <div className="h-20 shrink-0" aria-hidden /> : null}
        </div>
      </div>
    </div>
  );
}