import { placeLabel, yearsLabel } from './formatProfile';

/** Open unless the role (or JD) status is explicitly closed. */
export function isRoleOpen(job) {
  const s = String(job?.roleStatus || job?.status || 'open').toLowerCase();
  return s !== 'closed';
}

export function roleStatusLabel(job) {
  return isRoleOpen(job) ? 'Open' : 'Closed';
}

export function roleVersion(job) {
  const v = job?.jdVersion;
  return typeof v === 'number' && v > 0 ? v : 1;
}

export function roleId(job) {
  return job?.roleId || job?.roleKey || '—';
}

export function jdCode(job) {
  return job?.jdCode || '—';
}

export function roleSummaryLine(job) {
  const yrs = yearsLabel(job.minExperience, job.maxExperience, job.yoe);
  const loc = placeLabel(job.location) || job.workLocation || '';
  const parts = [yrs, loc, job.domain].filter(Boolean);
  return parts.join(' · ') || '—';
}