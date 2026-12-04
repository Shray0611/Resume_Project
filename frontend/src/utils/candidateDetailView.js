import { placeLabel, periodLabel } from './formatProfile';

function asText(value) {
  if (value == null) return '';
  if (typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean') {
    return String(value).trim();
  }
  if (typeof value === 'object') {
    const fromPlace = placeLabel(value);
    if (fromPlace) return fromPlace;
  }
  return String(value).trim();
}

function normalizeSkills(skillsRaw) {
  if (Array.isArray(skillsRaw)) {
    return skillsRaw
      .map((item) => {
        if (item == null) return '';
        if (typeof item === 'string' || typeof item === 'number') return String(item).trim();
        if (typeof item === 'object') {
          return asText(item.name || item.skill || item.label || item.title);
        }
        return String(item).trim();
      })
      .filter(Boolean);
  }
  if (typeof skillsRaw === 'string' && skillsRaw.trim()) {
    return skillsRaw.split(/[,;|]/).map((s) => s.trim()).filter(Boolean);
  }
  if (skillsRaw && typeof skillsRaw === 'object') {
    const merged = [];
    for (const val of Object.values(skillsRaw)) {
      merged.push(...normalizeSkills(val));
    }
    return [...new Set(merged)];
  }
  return [];
}

/** Merged read-only fields for one resume version (profile + raw_parsed). */
export function profileViewFromResume(detail) {
  if (!detail) return null;
  const profile = detail.profile || {};
  const raw = detail.raw_parsed && typeof detail.raw_parsed === 'object' ? detail.raw_parsed : {};
  const pj = profile.profile_json && typeof profile.profile_json === 'object' ? profile.profile_json : {};
  const contact = {
    ...(pj.contact || {}),
    ...(raw.contact || {}),
    email: profile.email || pj.contact?.email || raw.contact?.email || raw.email || '',
    phone: profile.phone || pj.contact?.phone || raw.contact?.phone || raw.phone || '',
    linkedin: profile.linkedin || pj.contact?.linkedin || raw.contact?.linkedin || '',
    location:
      pj.contact?.location ||
      raw.contact?.location ||
      (typeof profile.location === 'object' ? profile.location : null) ||
      null,
  };

  const experience =
    (Array.isArray(profile.experience) && profile.experience.length
      ? profile.experience
      : null) ||
    (Array.isArray(pj.experience) && pj.experience.length ? pj.experience : null) ||
    (Array.isArray(raw.experience) ? raw.experience : []);

  const education =
    (Array.isArray(profile.education) && profile.education.length
      ? profile.education
      : null) ||
    (Array.isArray(pj.education) && pj.education.length ? pj.education : null) ||
    (Array.isArray(raw.education) ? raw.education : []);

  const projects =
    (Array.isArray(profile.projects) && profile.projects.length ? profile.projects : null) ||
    (Array.isArray(pj.projects) && pj.projects.length ? pj.projects : null) ||
    (Array.isArray(raw.projects) ? raw.projects : []);

  const skillsRaw = profile.skills?.length
    ? profile.skills
    : pj.skills?.length
      ? pj.skills
      : raw.skills;

  const skills = normalizeSkills(skillsRaw);

  const summary = asText(
    profile.professional_summary ||
      pj.professional_summary ||
      raw.professional_summary ||
      raw.summary ||
      '',
  );

  const contactCity =
    placeLabel(contact.location) ||
    (typeof profile.location === 'string' ? profile.location.trim() : placeLabel(profile.location)) ||
    '';

  return {
    name: asText(detail.name || profile.full_name || raw.name) || '—',
    headline: asText(detail.headline || raw.headline || pj.headline),
    domain: asText(detail.domain || profile.domain || pj.domain || raw.domain),
    sourceLabel: asText(detail.sourceLabel) || 'Resume',
    resumeVersion: detail.resumeVersion ?? 1,
    resumeCode: asText(detail.resumeCode),
    contact: {
      ...contact,
      email: asText(contact.email),
      phone: asText(contact.phone),
      linkedin: asText(contact.linkedin),
    },
    contactCity,
    summary,
    experience,
    education,
    projects,
    skills,
  };
}

export function jobBulletsList(job) {
  const raw = job?.bullets ?? job?.highlights ?? job?.responsibilities;
  if (!Array.isArray(raw)) return [];
  return raw.map((b) => String(b).trim()).filter(Boolean);
}

export function experienceCompanyLine(job) {
  const role = String(job?.role || '').trim();
  const company = String(job?.company || '').trim();
  if (role && company) return `${role} · ${company}`;
  return role || company || '—';
}

export function experienceMetaLine(job) {
  const period = periodLabel(job?.period);
  const loc = placeLabel(job?.location);
  return [period, loc].filter(Boolean).join(' · ');
}

export function educationDisplayLine(edu) {
  if (!edu || typeof edu !== 'object') return '—';
  const degree = [edu.degree, edu.field].filter(Boolean).map(asText).filter(Boolean).join(', ');
  const school = asText(edu.institution || edu.school);
  if (degree && school) return `${degree} · ${school}`;
  return degree || school || '—';
}