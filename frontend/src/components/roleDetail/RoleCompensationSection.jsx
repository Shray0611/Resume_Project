import React from 'react';
import { MapPin, Wallet } from 'lucide-react';
import { locationInputValue } from '../../utils/jobForm';
import { DetailCard, DetailField } from './DetailCard';

function formatMoney(min, max, currency) {
  const cur = currency || 'USD';
  if (min == null && max == null) return null;
  const fmt = (n) => {
    const num = Number(n);
    if (Number.isNaN(num)) return String(n);
    return num.toLocaleString(undefined, { maximumFractionDigits: 0 });
  };
  if (min != null && max != null) return `${cur} ${fmt(min)} – ${fmt(max)}`;
  if (min != null) return `${cur} ${fmt(min)}+`;
  return `Up to ${cur} ${fmt(max)}`;
}

function formatEquity(min, max) {
  if (min == null && max == null) return null;
  const pct = (n) => `${Number(n)}%`;
  if (min != null && max != null) return `${pct(min)} – ${pct(max)}`;
  if (min != null) return `${pct(min)}+`;
  return `Up to ${pct(max)}`;
}

function formatExperienceBand(job) {
  const parts = [];
  if (job.yoe?.trim()) parts.push(job.yoe.trim());
  const minY = job.minExperience;
  const maxY = job.maxExperience;
  const minM = job.minExperienceMonths;
  const maxM = job.maxExperienceMonths;
  const band = (y, m) => {
    if (y == null && !m) return null;
    const yrs = y != null ? `${y} yr` : '';
    const mos = m ? `${m} mo` : '';
    return [yrs, mos].filter(Boolean).join(' ');
  };
  const lo = band(minY, minM);
  const hi = band(maxY, maxM);
  if (lo || hi) {
    if (lo && hi && lo !== hi) parts.push(`${lo} – ${hi}`);
    else parts.push(lo || hi);
  }
  return parts.length ? parts.join(' · ') : null;
}

function display(value) {
  if (value == null) return '—';
  const s = typeof value === 'string' ? value.trim() : String(value);
  return s || '—';
}

export default function RoleCompensationSection({ job, form }) {
  const location = locationInputValue(form);
  const salary = formatMoney(job.salaryMin, job.salaryMax, job.currency);
  const equity = formatEquity(job.equityMin, job.equityMax);
  const experience = formatExperienceBand(job);

  return (
    <DetailCard
      title="Location, compensation & benefits"
      icon={<Wallet className="size-4 text-muted-foreground" />}
    >
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <DetailField label="Work mode">{display(job.workLocation)}</DetailField>
        <DetailField label="Location" className="sm:col-span-2">
          <span className="inline-flex items-start gap-1.5">
            <MapPin className="mt-0.5 size-3.5 shrink-0 text-muted-foreground" />
            {display(location)}
          </span>
        </DetailField>
        <DetailField label="Domain">{display(job.domain || job.jobCategory)}</DetailField>
        <DetailField label="Employment type">{display(job.employmentType)}</DetailField>
        <DetailField label="Open positions">{display(job.positions)}</DetailField>
        <DetailField label="Experience (YOE)">{display(experience)}</DetailField>
        <DetailField label="Base salary">{salary || '—'}</DetailField>
        <DetailField label="Equity">{equity || '—'}</DetailField>
        <DetailField label="H-1B sponsorship">
          {job.h1bSponsorship === true ? 'Yes' : job.h1bSponsorship === false ? 'No' : '—'}
        </DetailField>
        <DetailField label="Funding stage">{display(job.fundingStage)}</DetailField>
        <DetailField label="Company size">{display(job.companySize)}</DetailField>
      </div>
      {job.benefits?.trim() ? (
        <div className="mt-4 border-t border-border pt-4">
          <p className="eyebrow mb-2 text-[10px] text-muted-foreground">Benefits</p>
          <p className="whitespace-pre-wrap text-sm leading-relaxed text-foreground">{job.benefits.trim()}</p>
        </div>
      ) : null}
    </DetailCard>
  );
}