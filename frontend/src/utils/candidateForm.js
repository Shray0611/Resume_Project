import { placeLabel, periodLabel } from './formatProfile';
import {
  jobDurationLabel,
  syncExperienceDurationFromJobs,
  totalMonthsFromParts,
} from './experienceDuration';

const DOMAINS = ['Technical', 'Sales', 'Marketing'];

export const EMPTY_CANDIDATE_FORM = {
  name: '',
  headline: '',
  domain: 'Technical',
  years_experience: null,
  experience_months: 0,
  experience_total_months: null,
  contact: {
    email: '',
    phone: '',
    linkedin: '',
    location: { city: '', state: '', country: '' },
  },
  professional_summary: '',
  experience: [],
  education: [],
  skills: [],
  achievements_and_awards: [],
  projects: [],
  certifications: [],
};

function normalizeSkills(skills) {
  if (Array.isArray(skills)) return skills.filter(Boolean).map(String);
  if (typeof skills === 'string' && skills.trim()) {
    return skills.split(/[,;|]/).map((s) => s.trim()).filter(Boolean);
  }
  return [];
}

export function parsedResumePayload(apiResult) {
  return apiResult?.data || apiResult?.profile || apiResult || {};
}

export function rawTextFromParseResult(apiResult, fallback = '') {
  return apiResult?.raw_text || apiResult?.data?.raw_text || fallback || '';
}

export function formFromSaved(detail) {
  if (!detail) return { ...EMPTY_CANDIDATE_FORM };
  const raw = detail.raw_parsed && typeof detail.raw_parsed === 'object' ? detail.raw_parsed : {};
  const form = formFromParsed(raw);
  return {
    ...form,
    name: detail.name || form.name,
    headline: detail.headline || form.headline,
    domain: detail.domain || form.domain,
    years_experience:
      detail.years_experience != null ? detail.years_experience : form.years_experience,
    experience_months:
      detail.experience_months != null ? detail.experience_months : form.experience_months,
    experience_total_months:
      detail.experience_total_months != null
        ? detail.experience_total_months
        : form.experience_total_months,
  };
}

export function patchExperience(form, index, patch) {
  const experience = [...(form.experience || [])];
  experience[index] = { ...(experience[index] || {}), ...patch };
  const next = { ...form, experience };
  if ('period' in patch) return syncExperienceDurationFromJobs(next);
  return next;
}

export function setJobBulletsText(form, index, text) {
  const bullets = String(text || '')
    .split('\n')
    .map((line) => line.replace(/^\s*[-•]\s*/, '').trim())
    .filter(Boolean);
  return patchExperience(form, index, { bullets });
}

export function patchEducation(form, index, patch) {
  const education = [...(form.education || [])];
  education[index] = { ...(education[index] || {}), ...patch };
  return { ...form, education };
}

export function patchProject(form, index, patch) {
  const projects = [...(form.projects || [])];
  projects[index] = { ...(projects[index] || {}), ...patch };
  return { ...form, projects };
}

export function periodInputValue(job) {
  if (!job?.period) return '';
  if (typeof job.period === 'string') return job.period;
  const start = job.period.start_date || '';
  const end = job.period.end_date || '';
  if (start && end) return `${start} – ${end}`;
  return start || end || '';
}

export function periodFromInput(value) {
  const raw = String(value || '').trim();
  if (!raw) return { start_date: null, end_date: null };
  const parts = raw.split(/–|-/).map((p) => p.trim());
  if (parts.length >= 2) {
    return { start_date: parts[0] || null, end_date: parts[1] || null };
  }
  return { start_date: raw, end_date: null };
}

export function formFromParsed(data) {
  const d = data || {};
  const contact = d.contact && typeof d.contact === 'object' ? { ...d.contact } : {};
  const location =
    contact.location && typeof contact.location === 'object'
      ? { ...contact.location }
      : { city: '', state: '', country: '' };

  const base = {
    name: d.name || '',
    headline: d.headline || '',
    domain: DOMAINS.includes(d.domain) ? d.domain : 'Technical',
    years_experience: d.years_experience ?? null,
    experience_months: d.experience_months ?? 0,
    experience_total_months: d.experience_total_months ?? null,
    contact: {
      email: contact.email || d.email || '',
      phone: contact.phone || d.phone || '',
      linkedin: contact.linkedin || '',
      location,
    },
    professional_summary: d.professional_summary || d.summary || '',
    experience: Array.isArray(d.experience) ? d.experience.map((e) => ({ ...e })) : [],
    education: Array.isArray(d.education) ? d.education.map((e) => ({ ...e })) : [],
    skills: normalizeSkills(d.skills),
    achievements_and_awards: Array.isArray(d.achievements_and_awards)
      ? [...d.achievements_and_awards]
      : [],
    projects: Array.isArray(d.projects) ? d.projects.map((p) => ({ ...p })) : [],
    certifications: Array.isArray(d.certifications) ? [...d.certifications] : [],
  };
  if (base.experience_total_months == null && base.years_experience == null) {
    return syncExperienceDurationFromJobs(base);
  }
  if (base.experience_total_months == null && base.years_experience != null) {
    return {
      ...base,
      experience_total_months: totalMonthsFromParts(
        base.years_experience,
        base.experience_months ?? 0,
      ),
    };
  }
  return base;
}

export function payloadFromForm(
  form,
  { sourceResumeText = '', sourceLabel = 'Resume', candidateId, resumeVersion } = {},
) {
  const f = form || EMPTY_CANDIDATE_FORM;
  return {
    name: f.name?.trim() || undefined,
    headline: f.headline?.trim() || undefined,
    domain: f.domain,
    years_experience: f.years_experience,
    experience_months: f.experience_months ?? 0,
    experience_total_months:
      f.experience_total_months ??
      (f.years_experience != null
        ? totalMonthsFromParts(f.years_experience, f.experience_months ?? 0)
        : undefined),
    contact: f.contact,
    professional_summary: f.professional_summary || undefined,
    summary: f.professional_summary || undefined,
    experience: f.experience || [],
    education: f.education || [],
    skills: f.skills || [],
    achievements_and_awards: f.achievements_and_awards || [],
    projects: f.projects || [],
    certifications: f.certifications || [],
    raw_text: sourceResumeText.trim() || undefined,
    source_label: sourceLabel?.trim() || undefined,
    candidateId: candidateId?.trim() || undefined,
    resumeVersion:
      resumeVersion != null && resumeVersion !== '' ? Number(resumeVersion) : undefined,
  };
}

export function resumeCodePreview(candidateId, resumeVersion) {
  const cid = (candidateId || '').trim().toUpperCase();
  const ver = Number(resumeVersion);
  if (!cid || !ver || Number.isNaN(ver)) return '—';
  return `${cid}-${String(ver).padStart(2, '0')}`;
}

export function experienceHeadline(job) {
  if (!job || typeof job !== 'object') return '—';
  const role = String(job.role || '').trim();
  const company = String(job.company || '').trim();
  if (role && company) return `${role} · ${company}`;
  return role || company || '—';
}

export function experienceSubline(job) {
  if (!job || typeof job !== 'object') return '';
  const bits = [];
  const period = periodLabel(job.period);
  if (period) bits.push(period);
  const duration = jobDurationLabel(job);
  if (duration) bits.push(duration);
  const loc = placeLabel(job.location);
  if (loc) bits.push(loc);
  return bits.join(' · ');
}

export function jobBullets(job) {
  if (!job || typeof job !== 'object') return [];
  const raw = job.bullets ?? job.highlights ?? job.responsibilities;
  if (!Array.isArray(raw)) return [];
  return raw.map((b) => String(b).trim()).filter(Boolean);
}

export function projectHeadline(project) {
  if (!project || typeof project !== 'object') return '—';
  return String(project.name || project.title || '—').trim() || '—';
}

export function projectSubline(project) {
  if (!project || typeof project !== 'object') return '';
  const tech = project.tech || project.tech_stack || project.stack;
  const desc = String(project.description || '').trim();
  const parts = [];
  if (tech) parts.push(String(tech).trim());
  if (desc) parts.push(desc.length > 120 ? `${desc.slice(0, 120)}…` : desc);
  return parts.join(' · ');
}

export function educationLine(edu) {
  if (!edu || typeof edu !== 'object') return '—';
  const degree = [edu.degree, edu.field].filter(Boolean).join(', ');
  const school = edu.institution || edu.school || '';
  if (degree && school) return `${degree} · ${school}`;
  return degree || school || '—';
}

export function contactCityLabel(form) {
  return placeLabel(form?.contact?.location) || '';
}