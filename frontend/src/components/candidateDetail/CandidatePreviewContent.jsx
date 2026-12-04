import React, { useMemo } from 'react';
import { Link } from 'react-router-dom';
import {
  Briefcase,
  ExternalLink,
  GraduationCap,
  FolderKanban,
  Sparkles,
  User,
} from 'lucide-react';
import { DetailCard } from '../roleDetail/DetailCard';
import {
  educationDisplayLine,
  experienceCompanyLine,
  jobBulletsList,
  profileViewFromResume,
} from '../../utils/candidateDetailView';
import { yearsExperienceLabel, resumeSourceLabel, resumeVersionCode } from '../../utils/candidateHelpers';
import { periodLabel, placeLabel } from '../../utils/formatProfile';
import { cn } from '../ui';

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

function BasicsRow({ label, value }) {
  if (value == null || value === '') return null;
  return (
    <div className="grid gap-1 border-b border-border/80 py-3 last:border-b-0 sm:grid-cols-[minmax(6rem,9rem)_1fr] sm:gap-3">
      <p className="text-xs text-muted-foreground">{label}</p>
      <div className="text-sm text-foreground">{value}</div>
    </div>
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
          <p className="text-sm font-semibold leading-snug text-foreground">{experienceCompanyLine(job)}</p>
          {location ? <p className="text-xs text-muted-foreground">{location}</p> : null}
        </div>
        {range ? (
          <span className="shrink-0 rounded-lg border border-border bg-card px-2 py-1 text-[11px] font-medium tnum">
            {range}
          </span>
        ) : null}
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

function EducationCard({ edu }) {
  const range = periodLabel(edu?.period);
  return (
    <Panel className="flex flex-wrap items-center justify-between gap-2">
      <p className="min-w-0 text-sm font-medium text-foreground">{educationDisplayLine(edu)}</p>
      {range ? (
        <span className="shrink-0 rounded-lg border border-border bg-card px-2 py-1 text-[11px] tnum">
          {range}
        </span>
      ) : null}
    </Panel>
  );
}

export default function CandidatePreviewContent({ detail }) {
  const view = useMemo(() => profileViewFromResume(detail), [detail]);
  if (!view || !detail) return null;

  const linkedIn = view.contact?.linkedin
    ? String(view.contact.linkedin).replace(/^https?:\/\//i, '')
    : '';

  return (
    <div className="space-y-4 pb-4">
      <DetailCard title="Basics" icon={<User className="size-4 text-muted-foreground" />}>
        <BasicsRow label="Full name" value={view.name} />
        <BasicsRow label="Headline" value={view.headline || '—'} />
        <BasicsRow label="City" value={view.contactCity || '—'} />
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
          label="IDs"
          value={
            <span className="font-mono text-xs tnum">
              {detail.candidateId} · {detail.resumeCode || resumeVersionCode(detail)}
            </span>
          }
        />
        <BasicsRow
          label="Source"
          value={`${resumeSourceLabel(detail) || view.sourceLabel} · v${view.resumeVersion}`}
        />
        <BasicsRow label="Domain" value={view.domain || '—'} />
        <BasicsRow label="Experience" value={yearsExperienceLabel(detail)} />
      </DetailCard>

      {view.summary ? (
        <DetailCard title="Summary" icon={<User className="size-4 text-muted-foreground" />}>
          <p className="text-sm leading-relaxed text-foreground">{view.summary}</p>
        </DetailCard>
      ) : null}

      <DetailCard title="Experience" icon={<Briefcase className="size-4 text-muted-foreground" />}>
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
          <div className="space-y-3">
            {view.projects.map((p, i) => (
              <Panel key={i} className="space-y-2">
                <p className="text-sm font-semibold text-foreground">
                  {String(p?.name || p?.title || 'Project')}
                </p>
                {p?.description ? (
                  <p className="text-sm leading-relaxed text-foreground/90">{String(p.description)}</p>
                ) : null}
              </Panel>
            ))}
          </div>
        </DetailCard>
      ) : null}

      <DetailCard title="Skills" icon={<Sparkles className="size-4 text-muted-foreground" />}>
        {view.skills.length === 0 ? (
          <p className="text-sm text-muted-foreground">No skills listed.</p>
        ) : (
          <div className="flex flex-wrap gap-2">
            {view.skills.map((skill, idx) => (
              <span
                key={`${skill}-${idx}`}
                className="inline-flex rounded-lg border border-border bg-card px-2.5 py-1 text-xs font-medium"
              >
                {skill}
              </span>
            ))}
          </div>
        )}
      </DetailCard>

      <div className="sticky bottom-0 -mx-4 border-t border-border bg-card px-4 pt-3">
        <Link
          to={`/candidates/${detail.id}`}
          className="inline-flex h-9 w-full items-center justify-center gap-2 rounded-2xl bg-primary px-4 text-sm font-medium text-primary-foreground hover:opacity-95"
        >
          Open full profile
          <ExternalLink className="size-3.5" />
        </Link>
      </div>
    </div>
  );
}