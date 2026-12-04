import React from 'react';
import { Sparkles } from 'lucide-react';
import { jdCode, roleId as roleCode, roleVersion } from '../utils/roleHelpers';
import { locationInputValue } from '../utils/jobForm';
import RoleLeftPanel from './RoleLeftPanel';
import RoleParseLoading from './RoleParseLoading';
import RoleRequirementsSection from './RoleRequirementsSection';
import RoleJdSummarySection from './roleDetail/RoleJdSummarySection';
import { Button, FieldInput, FieldTextarea, cn } from './ui';

const WORK_MODES = ['Remote', 'Hybrid', 'Onsite'];
const DOMAINS = ['Technical', 'Sales', 'Marketing'];

function Field({ label, badge, children, className }) {
  return (
    <label className={cn('block space-y-1.5', className)}>
      <span className="flex items-center gap-2">
        <span className="eyebrow text-[10px] text-gray-1000">{label}</span>
        {badge}
      </span>
      {children}
    </label>
  );
}

export default function RoleReviewForm({
  mode = 'create',
  form,
  setField,
  setForm,
  parsedReady = true,
  parsing = false,
  showRightParseLoading = false,
  showLeftFileLoading = false,
  hasParsedOnce = false,
  jdTab,
  setJdTab,
  sourceJdText,
  setSourceJdText,
  onParseText,
  onUpload,
  roleIdDraft,
  setRoleIdDraft,
  jdCodePreview,
  roleIdHint,
  roleIdError,
  checkingRoleId,
  onSave,
  onCancel,
  saving,
  saveLabel,
  showAiVerifiedBanner = false,
  onBackToAi,
}) {
  if (!form) return null;

  const patchFields = (updates) => {
    if (setForm) {
      setForm((prev) => ({ ...prev, ...updates }));
    } else {
      Object.entries(updates).forEach(([key, value]) => setField(key, value));
    }
  };

  const showRoleIdEditor = mode === 'create' && parsedReady;
  const counts = {
    req: (form.embeddable_requirements || []).filter(Boolean).length,
    green: (form.green_flags || []).filter(Boolean).length,
    red: (form.red_flags || []).filter(Boolean).length,
  };

  const showFooter = parsedReady && (onSave || onCancel);

  const rightPane = showRightParseLoading ? (
    <RoleParseLoading variant="panel" />
  ) : !parsedReady ? (
    <div className="flex min-h-[280px] items-center justify-center rounded-2xl border border-dashed border-border bg-card/50 p-10 text-center">
      <p className="max-w-sm text-sm leading-relaxed text-muted-foreground">
        Paste or upload a job description on the left, then choose <strong className="font-medium text-foreground">Extract role details</strong>{' '}
        to populate requirements, flags, and title here.
      </p>
    </div>
  ) : (
    <div className="space-y-5">
      {showAiVerifiedBanner && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-violet-500/35 bg-gradient-to-r from-violet-500/10 via-indigo-500/10 to-sky-500/10 px-4 py-2.5 text-xs">
          <span className="flex items-center gap-2 font-medium text-foreground">
            <Sparkles className="size-3.5 shrink-0 text-violet-400" />
            AI set up this role from your pasted context — verify company on the left and requirements below.
          </span>
          {onBackToAi && (
            <Button variant="outline" size="sm" onClick={onBackToAi}>
              Back to AI prompt
            </Button>
          )}
        </div>
      )}

      {showRoleIdEditor && (
        <section className="rounded-2xl border border-border bg-gray-100 p-1">
          <div className="grid gap-3 rounded-xl border border-border bg-card p-4 md:grid-cols-2">
            <Field label="Role ID">
              <FieldInput
                className="font-mono tnum"
                value={roleIdDraft || ''}
                onChange={(e) => setRoleIdDraft?.(e.target.value.toUpperCase())}
              />
              {checkingRoleId && <p className="text-xs text-muted-foreground">Checking…</p>}
              {roleIdError && <p className="text-xs text-destructive">{roleIdError}</p>}
              {roleIdHint && !roleIdError && <p className="text-xs text-muted-foreground">{roleIdHint}</p>}
            </Field>
            <Field label="JD code (v1)">
              <FieldInput className="bg-secondary font-mono tnum" readOnly value={jdCodePreview || '—'} />
            </Field>
          </div>
        </section>
      )}

      {mode !== 'create' && (
        <p className="font-mono text-xs text-muted-foreground tnum">
          {roleCode(form)} · {jdCode(form)} · v{roleVersion(form)}
        </p>
      )}

      <section className="rounded-2xl border border-border bg-gray-100 p-1">
        <div className="rounded-xl border border-border bg-card p-4 sm:p-5">
          <Field
            label="Role title"
            badge={
              <span className="rounded border border-border px-1.5 py-px text-[9px] font-medium tracking-wide text-muted-foreground">
                JD
              </span>
            }
          >
            <FieldInput
              className="h-12 border-0 bg-transparent px-0 text-xl font-semibold tracking-tight shadow-none focus-visible:ring-0"
              value={form.title || ''}
              onChange={(e) => setField('title', e.target.value)}
              placeholder="e.g. Senior Product Manager"
            />
          </Field>
          <p className="mt-2 font-mono text-[11px] text-muted-foreground tnum">
            {counts.req} req · <span className="text-success">{counts.green} green</span> ·{' '}
            <span className="text-destructive">{counts.red} red</span>
          </p>
        </div>
      </section>

      <RoleJdSummarySection
        roleSummary={form.roleSummary}
        interviewStages={form.interviewStages}
        setField={setField}
      />

      <RoleRequirementsSection form={form} setField={setField} patchFields={patchFields} />

      <details className="rounded-2xl border border-border bg-card p-4 sm:p-5">
        <summary className="cursor-pointer text-sm font-medium text-foreground">Location, compensation &amp; benefits</summary>
        <CategoryFields form={form} setField={setField} />
      </details>

      {showFooter ? <div className="h-24 shrink-0" aria-hidden /> : null}
    </div>
  );

  const paneScrollClass =
    'h-0 min-h-0 flex-1 overflow-y-auto overflow-x-hidden overscroll-y-contain pr-1 [scrollbar-gutter:stable]';
  const rightScrollClass = cn(paneScrollClass, showFooter && 'pb-2');

  return (
    <div className="flex min-h-0 w-full flex-1 flex-col overflow-hidden">
      <div className="flex min-h-0 w-full flex-1 flex-col gap-4 overflow-hidden lg:flex-row lg:gap-6">
        <aside className="flex max-h-[min(58vh,560px)] min-h-[220px] min-w-0 shrink-0 flex-col gap-1 overflow-hidden lg:max-h-none lg:h-full lg:max-w-[min(440px,40%)] lg:basis-[min(440px,40%)]">
          <p className="eyebrow shrink-0 text-[9px] text-gray-1000">Source</p>
          <RoleLeftPanel
            className="min-h-0 flex-1"
            form={form}
            setField={setField}
            jdTab={jdTab}
            setJdTab={setJdTab}
            sourceJdText={sourceJdText}
            setSourceJdText={setSourceJdText}
            onParseText={onParseText}
            onUpload={onUpload}
            parsing={parsing}
            showLeftFileLoading={showLeftFileLoading}
            hasParsedOnce={hasParsedOnce}
            reserveBottomBar={showFooter}
            showContextFields={parsedReady}
          />
        </aside>

        <div className="flex min-h-0 min-w-0 flex-1 flex-col gap-1 overflow-hidden">
          <p className="eyebrow shrink-0 text-[9px] text-gray-1000">Role details</p>
          <div className={rightScrollClass}>{rightPane}</div>
        </div>
      </div>

      {showFooter && (
        <div
          className="fixed inset-x-0 bottom-0 z-50 border-t border-border bg-background/95 shadow-[0_-8px_30px_-12px_rgba(0,0,0,0.45)] backdrop-blur-md md:left-[var(--sidebar-width,16rem)]"
          role="region"
          aria-label="Role actions"
        >
          <div className="mx-auto flex w-full max-w-[1440px] items-center justify-end gap-2 px-4 py-3 sm:px-6">
            {onCancel && (
              <Button variant="ghost" onClick={onCancel}>
                Cancel
              </Button>
            )}
            {onSave && (
              <Button variant="primary" onClick={onSave} disabled={saving || !!roleIdError}>
                {saving ? 'Saving…' : saveLabel || 'Save role'}
              </Button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function CategoryFields({ form, setField }) {
  return (
    <div className="mt-4 space-y-4">
      <div className="grid gap-3 md:grid-cols-3">
        <Field label="Work mode">
          <select
            className="w-full rounded-lg border border-input bg-background px-3 py-2 text-sm focus-ring"
            value={form.workLocation || 'Remote'}
            onChange={(e) => setField('workLocation', e.target.value)}
          >
            {WORK_MODES.map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Location" className="md:col-span-2">
          <FieldInput value={locationInputValue(form)} onChange={(e) => setField('location', e.target.value)} />
        </Field>
      </div>
      <div className="grid gap-3 md:grid-cols-3">
        <Field label="Domain">
          <select
            className="w-full rounded-lg border border-input bg-background px-3 py-2 text-sm focus-ring"
            value={form.domain || 'Technical'}
            onChange={(e) => setField('domain', e.target.value)}
          >
            {DOMAINS.map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>
        </Field>
        <Field label="YOE (as written)">
          <FieldInput value={form.yoe || ''} onChange={(e) => setField('yoe', e.target.value)} />
        </Field>
        <Field label="Min experience (years + months)">
          <div className="flex flex-wrap gap-2">
            <FieldInput
              type="number"
              min={0}
              placeholder="Years"
              className="tnum"
              value={form.minYears ?? ''}
              onChange={(e) => setField('minYears', e.target.value === '' ? null : Number(e.target.value))}
            />
            <FieldInput
              type="number"
              min={0}
              max={11}
              placeholder="Mo"
              className="tnum w-20"
              value={form.minExperienceMonths ?? ''}
              onChange={(e) =>
                setField(
                  'minExperienceMonths',
                  e.target.value === '' ? 0 : Math.min(11, Number(e.target.value)),
                )
              }
            />
          </div>
        </Field>
        <Field label="Max experience (years + months)">
          <div className="flex flex-wrap gap-2">
            <FieldInput
              type="number"
              min={0}
              placeholder="Years"
              className="tnum"
              value={form.maxYears ?? ''}
              onChange={(e) => setField('maxYears', e.target.value === '' ? null : Number(e.target.value))}
            />
            <FieldInput
              type="number"
              min={0}
              max={11}
              placeholder="Mo"
              className="tnum w-20"
              value={form.maxExperienceMonths ?? ''}
              onChange={(e) =>
                setField(
                  'maxExperienceMonths',
                  e.target.value === '' ? 0 : Math.min(11, Number(e.target.value)),
                )
              }
            />
          </div>
        </Field>
      </div>
      <Field label="Benefits">
        <FieldTextarea rows={2} value={form.benefits || ''} onChange={(e) => setField('benefits', e.target.value)} />
      </Field>
    </div>
  );
}