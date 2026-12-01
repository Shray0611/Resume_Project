import React, { useMemo, useState } from 'react';
import { ListChecks, Sparkles } from 'lucide-react';
import RoleCriterionBoard from './RoleCriterionBoard';
import { Button, cn } from './ui';

const TABS = [
  { id: 'all', label: 'All', tone: 'default' },
  { id: 'req', label: 'Requirements', sub: 'rules out', tone: 'req' },
  { id: 'green', label: 'Green flags', sub: 'raises score', tone: 'green' },
  { id: 'red', label: 'Red flags', sub: 'lowers score', tone: 'red' },
  { id: 'confirm', label: 'Confirm', sub: 'with candidate', tone: 'confirm' },
];

function tabShellClass(tone, active) {
  const base =
    'flex w-full min-w-0 flex-col items-start gap-0.5 rounded-lg border px-2.5 py-2 text-left transition-all';
  if (!active) {
    return cn(
      base,
      'border-transparent bg-transparent text-muted-foreground hover:border-border hover:bg-secondary/50',
      tone === 'green' && 'hover:text-success',
      tone === 'red' && 'hover:text-destructive',
      tone === 'req' && 'hover:text-foreground',
    );
  }
  if (tone === 'green') {
    return cn(base, 'border-success/55 bg-success/12 text-success shadow-sm ring-1 ring-success/20');
  }
  if (tone === 'red') {
    return cn(base, 'border-destructive/55 bg-destructive/12 text-destructive shadow-sm ring-1 ring-destructive/20');
  }
  if (tone === 'req') {
    return cn(base, 'border-foreground/30 bg-card text-foreground shadow-sm ring-1 ring-border');
  }
  return cn(base, 'border-border bg-card text-foreground shadow-sm ring-1 ring-border/80');
}

function tabTitleClass(tone, active) {
  if (!active) {
    if (tone === 'green') return 'text-muted-foreground group-hover:text-success';
    if (tone === 'red') return 'text-muted-foreground group-hover:text-destructive';
    return 'text-muted-foreground group-hover:text-foreground';
  }
  if (tone === 'green') return 'text-success';
  if (tone === 'red') return 'text-destructive';
  return 'text-foreground';
}

function tabMetaClass(tone, active) {
  if (!active) return 'text-muted-foreground';
  if (tone === 'green') return 'text-success/80';
  if (tone === 'red') return 'text-destructive/80';
  return 'text-muted-foreground';
}

export default function RoleRequirementsSection({ form, setField, patchFields }) {
  const [tab, setTab] = useState('all');

  const counts = useMemo(
    () => ({
      req: (form.embeddable_requirements || []).filter(Boolean).length,
      green: (form.green_flags || []).filter(Boolean).length,
      red: (form.red_flags || []).filter(Boolean).length,
      confirm: (form.confirm_flags || []).filter(Boolean).length,
    }),
    [form],
  );
  const total = counts.req + counts.green + counts.red + counts.confirm;

  const countFor = (id) =>
    id === 'all'
      ? total
      : id === 'req'
        ? counts.req
        : id === 'green'
          ? counts.green
          : id === 'red'
            ? counts.red
            : counts.confirm;

  return (
    <section className="rounded-2xl border border-border bg-gray-100 p-1">
      <div className="space-y-5 rounded-xl border border-border bg-card p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0 space-y-2">
            <h2 className="text-sm font-semibold leading-snug text-foreground">
              <span className="inline-flex flex-wrap items-center gap-x-1.5 gap-y-1">
                <ListChecks className="size-4 shrink-0 text-muted-foreground" />
                <span>Requirements</span>
                <span className="font-normal text-muted-foreground">,</span>
                <span className="text-success">green flags</span>
                <span className="font-normal text-muted-foreground">&amp;</span>
                <span className="text-destructive">red flags</span>
                <span className="font-mono text-xs font-normal text-muted-foreground tnum">({total})</span>
              </span>
            </h2>
            <p className="max-w-2xl text-xs leading-relaxed text-muted-foreground">
              Requirements rule a candidate out. Green flags raise the score. Red flags lower the score but never rule
              someone out on their own when strong requirements and green flags outweigh them.
            </p>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="shrink-0 border-violet-500/45 bg-violet-500/10 text-violet-300 hover:border-violet-400/55 hover:bg-violet-500/15 hover:text-violet-200 disabled:opacity-50"
            icon={<Sparkles className="size-3.5 text-violet-400" />}
            disabled
          >
            Update with AI
          </Button>
        </div>

        <div className="space-y-1.5 rounded-xl border border-border bg-secondary/40 p-2" role="tablist" aria-label="Filter requirements">
          <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-4">
            {TABS.slice(0, 4).map((t) => {
              const n = countFor(t.id);
              const active = tab === t.id;
              return (
                <button
                  key={t.id}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setTab(t.id)}
                  className={cn('group', tabShellClass(t.tone, active))}
                >
                  <span className={cn('text-[11px] font-semibold leading-tight', tabTitleClass(t.tone, active))}>
                    {t.label}
                  </span>
                  <span className={cn('text-[10px] leading-tight', tabMetaClass(t.tone, active))}>
                    {t.sub ? (
                      <>
                        {t.sub}
                        <span className="mx-1 text-border">·</span>
                      </>
                    ) : null}
                    <span className="font-mono tnum">({n})</span>
                  </span>
                </button>
              );
            })}
          </div>
          <div className="grid grid-cols-2 gap-1.5 sm:max-w-[50%]">
            {(() => {
              const t = TABS[4];
              const n = countFor(t.id);
              const active = tab === t.id;
              return (
                <button
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setTab(t.id)}
                  className={cn('group col-span-2 sm:col-span-1', tabShellClass(t.tone, active))}
                >
                  <span className={cn('text-[11px] font-semibold leading-tight', tabTitleClass(t.tone, active))}>
                    {t.label}
                  </span>
                  <span className={cn('text-[10px] leading-tight', tabMetaClass(t.tone, active))}>
                    {t.sub}
                    <span className="mx-1 text-border">·</span>
                    <span className="font-mono tnum">({n})</span>
                  </span>
                </button>
              );
            })()}
          </div>
        </div>

        <p className="text-[11px] text-muted-foreground">Click Edit on any row to change text and type.</p>

        <RoleCriterionBoard form={form} setField={setField} patchFields={patchFields} filter={tab} />
      </div>
    </section>
  );
}