import React from 'react';
import { Building2, FileText, GitBranch } from 'lucide-react';
import { DetailCard } from './DetailCard';
import { AutoGrowTextarea, cn } from '../ui';

export const contextBodyClass =
  'text-sm leading-relaxed text-muted-foreground whitespace-pre-wrap break-words [overflow-wrap:anywhere]';

/** Role / company summary — same bright foreground as requirements & detail fields. */
export const summaryBodyClass =
  'text-sm font-medium leading-relaxed text-foreground whitespace-pre-wrap break-words [overflow-wrap:anywhere]';

export function ContextBody({ children, className, summary = false }) {
  const tone = summary ? summaryBodyClass : contextBodyClass;
  if (children == null || children === '') {
    return <p className={cn(tone, summary && 'font-normal text-muted-foreground', className)}>—</p>;
  }
  return <p className={cn(tone, className)}>{children}</p>;
}

export function ContextOnlyBadge({ className }) {
  return (
    <span
      className={cn(
        'inline-flex rounded-md border border-border bg-secondary/80 px-2 py-0.5 text-[9px] font-medium uppercase tracking-wide text-muted-foreground',
        className,
      )}
    >
      Context only · Not used in scoring
    </span>
  );
}

/** Read-only company narrative — left column, below company & industry. */
export function CompanySummaryReadCard({ value }) {
  const text = (value || '').trim();
  return (
    <DetailCard
      className="h-auto min-h-0"
      title="Company summary"
      icon={<Building2 className="size-4 text-muted-foreground" />}
    >
      <p className="eyebrow mb-2 text-[9px] text-gray-1000">Context only</p>
      <ContextBody summary>{text || null}</ContextBody>
      <ContextOnlyBadge className="mt-3" />
    </DetailCard>
  );
}

/** Read-only role narrative — right column, above interview process. */
export function RoleSummaryReadCard({ value }) {
  const text = (value || '').trim();
  return (
    <DetailCard
      className="h-auto min-h-0"
      title="Role summary"
      icon={<FileText className="size-4 text-muted-foreground" />}
    >
      <p className="eyebrow mb-2 text-[9px] text-gray-1000">Context only</p>
      <ContextBody summary>{text || null}</ContextBody>
      <ContextOnlyBadge className="mt-3" />
    </DetailCard>
  );
}

/** Right column on new/edit: role summary + interview process. */
export default function RoleJdSummarySection({
  roleSummary = '',
  interviewStages = '',
  setField,
}) {
  return (
    <section className="rounded-2xl border border-border bg-gray-100 p-1">
      <div className="space-y-4 rounded-xl border border-border bg-card p-4 sm:p-5">
        <div>
          <h2 className="flex items-center gap-2 text-sm font-semibold text-foreground">
            <FileText className="size-4 text-muted-foreground" />
            Role summary
          </h2>
          <p className="eyebrow mt-2 text-[9px] text-gray-1000">Context only</p>
        </div>
        <label className="block space-y-1.5">
          <span className="eyebrow text-[10px] text-gray-1000">About the role</span>
          <AutoGrowTextarea
            minRows={4}
            value={roleSummary || ''}
            onChange={(e) => setField?.('roleSummary', e.target.value)}
            placeholder="What the person will do, team context, and scope…"
          />
        </label>
        <label className="block space-y-1.5">
          <span className="flex items-center gap-2 text-sm font-semibold text-foreground">
            <GitBranch className="size-4 text-muted-foreground" />
            Interview process
          </span>
          <span className="eyebrow block text-[9px] text-gray-1000">Context only</span>
          <AutoGrowTextarea
            minRows={2}
            value={interviewStages || ''}
            onChange={(e) => setField?.('interviewStages', e.target.value)}
            placeholder="e.g. Recruiter screen → HM → onsite"
          />
          <ContextOnlyBadge />
        </label>
      </div>
    </section>
  );
}