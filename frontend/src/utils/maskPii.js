export function maskPII(data) {
  const maskedData = JSON.parse(JSON.stringify(data || {}));

  if (maskedData.name && maskedData.name.length > 2) {
    maskedData.name = maskedData.name.split(' ').map((part) => {
      if (part.length > 2) return part[0] + '*'.repeat(part.length - 2) + part.slice(-1);
      return part;
    }).join(' ');
  }

  const contact = maskedData.contact || {};
  if (contact.email && contact.email.includes('@')) {
    const [local, domain] = contact.email.split('@');
    if (local && local.length > 2) {
      contact.email = `${local[0]}${'*'.repeat(local.length - 2)}${local.slice(-1)}@${domain}`;
    } else if (local) {
      contact.email = `***@${domain}`;
    }
  }
  if (contact.phone) {
    const text = String(contact.phone).trim();
    const coded = text.match(/^(\+\d+)\s*(.*)$/);
    if (coded) {
      const national = coded[2].replace(/\D/g, '');
      const tail = national.slice(-4);
      const hidden = '*'.repeat(Math.max(national.length - 4, 0));
      contact.phone = `${coded[1]} ${hidden}${tail}`.trim();
    } else {
      const digits = text.replace(/\D/g, '');
      if (digits.length > 4) {
        contact.phone = `${'*'.repeat(Math.min(digits.length - 4, 6))}${digits.slice(-4)}`;
      } else if (digits) {
        contact.phone = '***-***-****';
      }
    }
  }
  maskedData.contact = contact;

  if (maskedData.email) maskedData.email = contact.email || maskedData.email;
  if (maskedData.phone) maskedData.phone = contact.phone || maskedData.phone;
  if (maskedData.full_name) maskedData.full_name = maskedData.name;

  return maskedData;
}

function asItemList(value) {
  if (!value) return [];
  if (Array.isArray(value)) return value.filter((item) => item != null && item !== '');
  if (typeof value === 'string' && value.trim()) return [value.trim()];
  if (typeof value === 'object') {
    if (Array.isArray(value.items)) return value.items;
    if (value.name || value.title) return [value];
  }
  return [];
}

function firstNonEmptyList(...values) {
  for (const value of values) {
    const list = asItemList(value);
    if (list.length) return list;
  }
  return [];
}

export function profileToViewerData(profileOrParsed, fallback) {
  if (!profileOrParsed && !fallback) return null;
  const primary = profileOrParsed || {};
  const extra = fallback || {};
  const nested = primary.profile_json && typeof primary.profile_json === 'object'
    ? primary.profile_json
    : {};
  const extraNested = extra.profile_json && typeof extra.profile_json === 'object'
    ? extra.profile_json
    : extra;
  const src = { ...nested, ...extraNested, ...extra, ...primary };
  return {
    name: src.name || src.full_name || primary.full_name || nested.name || 'Candidate',
    contact: src.contact || nested.contact || extra.contact || {
      phone: src.phone || primary.phone || extra.phone || '',
      email: src.email || primary.email || extra.email || '',
      location: src.location || primary.location || extra.location || '',
    },
    summary: src.professional_summary || src.summary || nested.professional_summary || '',
    professional_summary: src.professional_summary || src.summary || nested.professional_summary || '',
    education: src.education || nested.education || extra.education || [],
    skills: src.skills || nested.skills || extra.skills || [],
    experience: src.experience || nested.experience || extra.experience || [],
    years_experience: src.years_experience ?? primary.years_experience ?? extra.years_experience ?? null,
    domain: src.domain || primary.domain || extra.domain || '',
    projects: firstNonEmptyList(src.projects, nested.projects, extra.projects, extraNested.projects),
    certifications: firstNonEmptyList(
      primary.certifications,
      nested.certifications,
      extra.certifications,
      extraNested.certifications,
      primary.certificates,
      extra.certificates,
      primary.licenses,
      extra.licenses,
    ),
    achievements_and_awards: firstNonEmptyList(
      src.achievements_and_awards,
      nested.achievements_and_awards,
      extra.achievements_and_awards,
      extra.awards,
    ),
    awards: firstNonEmptyList(src.awards, extra.awards),
  };
}
