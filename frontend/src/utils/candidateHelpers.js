import {
  formatExperienceDuration,
  monthsFromExperience,
  totalMonthsFromParts,
} from './experienceDuration';

export function initialsFromName(name) {
  const parts = String(name || '')
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  if (!parts.length) return '?';
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0] || ''}${parts[parts.length - 1][0] || ''}`.toUpperCase();
}

export function resumeSourceLabel(row) {
  const label = row?.sourceLabel || 'Resume';
  const ver = row?.resumeVersion ?? 1;
  return `${label} v${ver}`;
}

export function candidateKey(row) {
  return row?.candidateId || '—';
}

export function resumeVersionCode(row) {
  return row?.resumeCode || '—';
}

export function resumeVersion(row) {
  const v = row?.resumeVersion;
  return typeof v === 'number' && v > 0 ? v : 1;
}

export function targetRoleName(row) {
  if (row?.targetRoleName) return row.targetRoleName;
  const h = String(row?.headline || '').trim();
  if (h) return h.split('·')[0].trim() || h;
  return '—';
}

export function latestEmployerLine(row) {
  const fromProfile = row?.profile?.experience;
  const fromJson = row?.profile?.profile_json?.experience;
  const jobs = Array.isArray(fromProfile) ? fromProfile : Array.isArray(fromJson) ? fromJson : [];
  const company = jobs[0]?.company;
  return company ? String(company).trim() : '—';
}

function resolveWorkExperienceMonths(row) {
  if (!row) return null;
  const profile = row.profile || {};
  const profileJson =
    profile.profile_json && typeof profile.profile_json === 'object' ? profile.profile_json : {};

  const years =
    row.years_experience ??
    row.yearsExperience ??
    profile.years_experience ??
    profileJson.years_experience;

  const months =
    row.experience_months ??
    row.experienceMonths ??
    profile.experience_months ??
    profileJson.experience_months ??
    0;

  let total =
    row.experience_total_months ??
    row.experienceTotalMonths ??
    profile.experience_total_months ??
    profileJson.experience_total_months ??
    null;

  if (total == null && years != null && years !== '') {
    total = totalMonthsFromParts(Number(years), months);
  }

  if (total == null) {
    const jobs = Array.isArray(profile.experience)
      ? profile.experience
      : Array.isArray(profileJson.experience)
        ? profileJson.experience
        : [];
    total = monthsFromExperience(jobs);
  }

  return total;
}

/** e.g. "6 years, 3 months" for list and detail UI */
export function yearsExperienceLabel(row) {
  const total = resolveWorkExperienceMonths(row);
  return formatExperienceDuration({ totalMonths: total });
}

export function formatResumeCreated(iso) {
  if (!iso) return '—';
  try {
    const d = new Date(iso);
    const now = new Date();
    const sameDay =
      d.getFullYear() === now.getFullYear() &&
      d.getMonth() === now.getMonth() &&
      d.getDate() === now.getDate();
    const time = d.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' });
    if (sameDay) return `Today, ${time}`;
    return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' });
  } catch {
    return iso;
  }
}