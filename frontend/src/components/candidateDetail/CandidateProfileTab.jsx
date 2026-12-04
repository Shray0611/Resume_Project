import React, { useMemo } from 'react';
import {
  Briefcase,
  ChevronDown,
  GraduationCap,
  FolderKanban,
  Pencil,
  Sparkles,
  User,
} from 'lucide-react';
import { DetailCard, DetailField } from '../roleDetail/DetailCard';
import { SourceBadge } from './SourceBadge';
import {
  educationDisplayLine,
  experienceCompanyLine,
  jobBulletsList,
  profileViewFromResume,
} from '../../utils/candidateDetailView';
import { yearsExperienceLabel, resumeSourceLabel, resumeVersionCode } from '../../utils/candidateHelpers';
import { periodLabel, placeLabel } from '../../utils/formatProfile';
import { Button, cn } from '../ui';

function BasicsRow({ label, value, badge = true }) {
  if (value == null || value === '') return null;
  return (
    <div className="grid gap-1 border-b border-border/80 py-3 last:border-b-0 sm:grid-cols-[minmax(7rem,11rem)_1fr] sm:gap-4">
      <p className="text-sm text-muted-foreground">{label}</p>
      <p className="text-sm text-foreground">
        {value}
        {badge ? <SourceBadge /> : null}
      </p>
    </div>
  );
}

function Panel({ children, className }) {
  return (
    <div
      className={cn(
        'rounded-xl border border-border bg-secondary/20 p-4 shadow-sm shadow-black/[0.02]',
        className,
      )}
    >
      {children}
    </div>
  );
}

function SectionLabel({ children }) {
  return <p className="eyebrow mb-3 text-[9px] text-gray-1000">{children}</p>;
}

function RangeBadge({ label }) {
  if (!label) return null;
  return (
    <span className="shrink-0 rounded-lg border border-border bg-card px-2 py-1 text-[11px] font-medium text-foreground tnum">
      {label}
    </span>
  );
}

function JobCard({ job }) {
  const bullets = jobBulletsList(job);
  const range = periodLabel(job?.period);
  const location = placeLabel(job?.location);

  return (
    <Panel className="space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0 space-y-1">
          <p className="text-sm font-semibold leading-snug text-foreground">
            {experienceCompanyLine(job)}
          </p>
          {location ? <p className="text-xs text-muted-foreground">{location}</p> : null}
        </div>
        <RangeBadge label={range} />
      </div>
      {bullets.length > 0 ? (
        <ul className="space-y-2 border-t border-border/60 pt-3">
          {bullets.map((b, j) => (
            <li key={j} className="flex gap-2 text-sm leading-relaxed text-foreground">
              <span className="mt-2 size-1 shrink-0 rounded-full bg-muted-foreground/60" aria-hidden />
              <span>{b}</span>
            </li>
          ))}
        </ul>
      ) : null}
    </Panel>
  );
}

function ProjectCard({ project }) {
  const title = String(project?.name || project?.title || 'Project');
  const desc = project?.description != null ? String(project.description) : '';
  const tech = project?.tech_stack || project?.tech || project?.stack;

  return (
    <Panel className="space-y-2">
      <p className="text-sm font-semibold text-foreground">{title}</p>
      {tech ? (
        <p className="text-xs font-medium text-muted-foreground">{String(tech)}</p>
      ) : null}
      {desc ? <p className="text-sm leading-relaxed text-foreground/90">{desc}</p> : null}
    </Panel>
  );
}

function EducationCard({ edu }) {
  const range = periodLabel(edu?.period);
  return (
    <Panel className="flex flex-wrap items-center justify-between gap-2">
      <p className="min-w-0 text-sm font-medium text-foreground">{educationDisplayLine(edu)}</p>
      <RangeBadge label={range} />
    </Panel>
  );
}

export default function CandidateProfileTab({
  detail,
  versions = [],
  onVersionChange,
  onEdit,
  onDeleteVersion,
  onSetMatchVersion,
  isMatchVersion = false,
  versionLoading = false,
  deleteBusy = false,
}) {
  const view = useMemo(() => profileViewFromResume(detail), [detail]);
  if (!view) return null;

  const linkedIn = view.contact?.linkedin
    ? String(view.contact.linkedin).replace(/^https?:\/\//i, '')
    : '';

  return (
    <div className="space-y-4">
      <Panel className="flex flex-wrap items-end justify-between gap-3 bg-card">
        <label className="block min-w-[12rem] flex-1 space-y-1.5">
          <span className="eyebrow text-[10px] text-gray-1000">Resume version</span>
          <div className="relative">
            <select
              className="h-9 w-full max-w-md appearance-none rounded-lg border border-input bg-background py-0 pl-3 pr-9 text-sm text-foreground focus-ring tnum"
              value={detail.id}
              disabled={versionLoading}
              onChange={(e) => onVersionChange(e.target.value)}
            >
              {versions.map((row) => (
                <option key={row.id} value={row.id}>
                  {resumeSourceLabel(row)} · {resumeVersionCode(row)}
                </option>
              ))}
            </select>
            <ChevronDown className="pointer-events-none absolute right-2.5 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
          </div>
        </label>
        <div className="flex flex-wrap items-center gap-2">
          {onSetMatchVersion && !isMatchVersion ? (
            <Button variant="outline" size="sm" onClick={onSetMatchVersion}>
              Use for matching
            </Button>
          ) : isMatchVersion ? (
            <span className="text-xs font-medium text-success">Match version</span>
          ) : null}
          <Button variant="outline" size="sm" icon={<Pencil className="size-3.5" />} onClick={onEdit}>
            Edit
          </Button>
          {onDeleteVersion ? (
            <Button variant="destructive" size="sm" disabled={deleteBusy} onClick={onDeleteVersion}>
              Delete version
            </Button>
          ) : null}
        </div>
      </Panel>

      <div className="grid gap-4 lg:grid-cols-2 lg:items-start">
        <DetailCard title="Basics" icon={<User className="size-4 text-muted-foreground" />}>
          <BasicsRow label="Full name" value={view.name} />
          <BasicsRow label="Headline" value={view.headline || '—'} />
          <BasicsRow label="Current city" value={view.contactCity || '—'} />
          <BasicsRow
            label="Email"
            value={
              view.contact?.email ? (
                <a href={`mailto:${view.contact.email}`} className="hover:underline">
                  {view.contact.email}
                </a>
              ) : (
                '—'
              )
            }
          />
          <BasicsRow label="Phone" value={view.contact?.phone || '—'} />
          <BasicsRow
            label="LinkedIn"
            value={
              linkedIn ? (
                <a
                  href={
                    String(view.contact.linkedin).startsWith('http')
                      ? view.contact.linkedin
                      : `https://${linkedIn}`
                  }
                  target="_blank"
                  rel="noreferrer"
                  className="hover:underline"
                >
                  {linkedIn}
                </a>
              ) : (
                '—'
              )
            }
          />
          <BasicsRow
            label="Source"
            value={`${view.sourceLabel} · v${view.resumeVersion}`}
            badge={false}
          />
          <BasicsRow label="Domain" value={view.domain || '—'} />
        </DetailCard>

        {view.summary ? (
          <DetailCard title="Summary" icon={<User className="size-4 text-muted-foreground" />}>
            <p className="text-sm leading-relaxed text-foreground">{view.summary}</p>
          </DetailCard>
        ) : (
          <Panel className="flex min-h-[8rem] items-center justify-center bg-card text-sm text-muted-foreground lg:min-h-0">
            No professional summary on this version.
          </Panel>
        )}
      </div>

      <DetailCard title="Experience" icon={<Briefcase className="size-4 text-muted-foreground" />}>
        <Panel className="mb-5 flex flex-wrap items-center justify-between gap-3 border-primary/15 bg-primary/[0.04]">
          <DetailField label="Total experience" className="mb-0">
            <span className="text-base font-semibold text-foreground tnum">
              {yearsExperienceLabel(detail)}
            </span>
          </DetailField>
          <SourceBadge />
        </Panel>

        <SectionLabel>Companies</SectionLabel>
        {view.experience.length === 0 ? (
          <p className="text-sm text-muted-foreground">No roles on this resume.</p>
        ) : (
          <div className="space-y-3">
            {view.experience.map((job, i) => (
              <JobCard key={i} job={job} />
            ))}
          </div>
        )}
      </DetailCard>

      {view.education.length > 0 ? (
        <DetailCard title="Education" icon={<GraduationCap className="size-4 text-muted-foreground" />}>
          <div className="space-y-3">
            {view.education.map((edu, i) => (
              <EducationCard key={i} edu={edu} />
            ))}
          </div>
        </DetailCard>
      ) : null}

      {view.projects.length > 0 ? (
        <DetailCard title="Projects" icon={<FolderKanban className="size-4 text-muted-foreground" />}>
          <div className="grid gap-3 sm:grid-cols-2">
            {view.projects.map((p, i) => (
              <ProjectCard key={i} project={p} />
            ))}
          </div>
        </DetailCard>
      ) : null}

      <DetailCard title="Skills" icon={<Sparkles className="size-4 text-muted-foreground" />}>
        {view.skills.length === 0 ? (
          <p className="text-sm text-muted-foreground">No skills listed on this resume.</p>
        ) : (
          <Panel>
            <SectionLabel>From this resume</SectionLabel>
            <div className="flex flex-wrap gap-2">
              {view.skills.map((skill, idx) => (
                <span
                  key={`${skill}-${idx}`}
                  className="inline-flex items-center rounded-lg border border-border bg-card px-3 py-1.5 text-xs font-medium text-foreground shadow-sm"
                >
                  {skill}
                </span>
              ))}
            </div>
          </Panel>
        )}
      </DetailCard>
    </div>
  );
}