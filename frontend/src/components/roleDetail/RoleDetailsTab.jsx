import React, { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Building2, ChevronDown, FileText, History } from 'lucide-react';
import { formFromSaved } from '../../utils/jobForm';
import { composeJdDisplayText } from '../../utils/jdDisplay';
import { jdCode, roleVersion } from '../../utils/roleHelpers';
import { formatRelativeTime } from '../../utils/formatProfile';
import { DetailCard, DetailField } from './DetailCard';
import {
  CompanySummaryReadCard,
  ContextBody,
  ContextOnlyBadge,
  RoleSummaryReadCard,
} from './RoleJdSummarySection';
import RoleRequirementsSection from '../RoleRequirementsSection';
import RoleCompensationSection from './RoleCompensationSection';
import { cn } from '../ui';

const noop = () => {};

function TypeBadge({ children }) {
  return (
    <span className="inline-flex h-6 items-center rounded-md border border-border bg-secondary px-2 text-[10px] font-semibold tracking-wide text-foreground">
      {children}
    </span>
  );
}

export default function RoleDetailsTab({ job, versions = [] }) {
  const form = useMemo(() => formFromSaved(job), [job]);
  const jdText = composeJdDisplayText(job);
  const interview = job.interviewStages || '';
  const v = roleVersion(job);
  const [jdOpen, setJdOpen] = useState(true);

  const contactName =
    (form.contactName || form.hiringContact?.name || job.contactName || '').trim() || '—';
  const contactEmail =
    (form.contactEmail || form.hiringContact?.email || job.contactEmail || '').trim() || '—';
  const companyType = (form.companyType || 'Client').toUpperCase();

  return (
    <div className="space-y-4">
      <div className="grid items-start gap-4 lg:grid-cols-2">
        <div className="flex min-h-0 flex-col gap-4 overflow-visible">
          <DetailCard
            className="min-h-0 h-auto"
            title="Company & industry"
            icon={<Building2 className="size-4 text-muted-foreground" />}
          >
            <div className="grid gap-4 sm:grid-cols-2">
              <DetailField label="Company">{job.company || '—'}</DetailField>
              <DetailField label="Type">
                <TypeBadge>{companyType}</TypeBadge>
              </DetailField>
              <DetailField label="Company industry" className="sm:col-span-2">
                <span className="inline-flex flex-wrap items-center gap-2">
                  {job.industry || job.jobCategory || '—'}
                  {job.industry ? (
                    <span className="rounded-md border border-success/40 bg-success/10 px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-wide text-success">
                      Green flag (default)
                    </span>
                  ) : null}
                </span>
              </DetailField>
              <DetailField label="Source">Client JD</DetailField>
              <DetailField label="Contact name">{contactName}</DetailField>
              <DetailField label="Hiring contact">
                {contactEmail !== '—' ? (
                  <a href={`mailto:${contactEmail}`} className="hover:text-foreground hover:underline">
                    {contactEmail}
                  </a>
                ) : (
                  '—'
                )}
              </DetailField>
            </div>
          </DetailCard>
          <CompanySummaryReadCard value={form.companySummary} />
        </div>

        <div className="flex min-h-0 flex-col gap-4 overflow-visible">
          <RoleSummaryReadCard value={form.roleSummary} />
          <DetailCard
            className="min-h-0 h-auto"
            title="Interview process"
            icon={<FileText className="size-4 text-muted-foreground" />}
          >
            <p className="eyebrow mb-2 text-[9px] text-gray-1000">Context only</p>
            <ContextBody summary>{interview.trim() || null}</ContextBody>
            <ContextOnlyBadge className="mt-3" />
          </DetailCard>
        </div>
      </div>

      <RoleCompensationSection job={job} form={form} />

      <RoleRequirementsSection
        form={form}
        setField={noop}
        patchFields={noop}
        readOnly
      />

      <div className="grid gap-4 lg:grid-cols-2">
        <DetailCard
            title="Job description"
            badge={
              <span className="font-mono text-[10px] font-normal text-muted-foreground tnum">{jdCode(job)}</span>
            }
            icon={<FileText className="size-4 text-muted-foreground" />}
          >
            <button
              type="button"
              onClick={() => setJdOpen((o) => !o)}
              className="mb-3 flex w-full items-center justify-between gap-2 rounded-lg border border-border bg-secondary/30 px-3 py-2 text-left text-sm font-medium text-foreground"
            >
              <span>Job description text (JD v{v})</span>
              <ChevronDown className={cn('size-4 shrink-0 transition-transform', jdOpen && 'rotate-180')} />
            </button>
            {jdOpen ? (
              <pre className="max-h-[min(420px,50vh)] overflow-y-auto whitespace-pre-wrap rounded-2xl border border-border bg-background px-4 py-3 font-mono text-[12px] leading-relaxed text-foreground">
                {jdText || 'No JD text saved for this version.'}
              </pre>
            ) : null}
          </DetailCard>

        <DetailCard
            title="Version history"
            icon={<History className="size-4 text-muted-foreground" />}
            action={
              <button type="button" className="text-xs font-medium text-muted-foreground" disabled>
                Compare
              </button>
            }
          >
            <ul className="space-y-0 divide-y divide-border">
              {(versions.length ? versions : [{ ...job, _current: true }]).map((row) => {
                const ver = roleVersion(row);
                const isCurrent = row.id === job.id;
                return (
                  <li key={row.id} className="flex flex-wrap items-baseline justify-between gap-2 py-3 first:pt-0">
                    <div>
                      <p className="text-sm font-medium text-foreground">
                        JD v{ver}
                        {isCurrent ? (
                          <span className="ml-2 text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">
                            Current
                          </span>
                        ) : null}
                      </p>
                      <p className="mt-0.5 text-xs text-muted-foreground">
                        {row.created_at ? formatRelativeTime(row.created_at) : '—'}
                      </p>
                    </div>
                    {!isCurrent ? (
                      <Link to={`/roles/${row.id}`} className="text-xs font-medium text-foreground hover:underline">
                        Open
                      </Link>
                    ) : null}
                  </li>
                );
              })}
            </ul>
          </DetailCard>
      </div>
    </div>
  );
}