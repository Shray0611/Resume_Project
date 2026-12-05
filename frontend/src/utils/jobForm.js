const emptyFlags = { green: [], red: [] };

export function listToText(value) {
  if (Array.isArray(value)) return value.join('\n');
  return value || '';
}

export function textToList(value) {
  return String(value || '')
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean);
}

function asStringList(value) {
  if (Array.isArray(value)) return value.map((x) => String(x).trim()).filter(Boolean);
  return textToList(value);
}

function sanitizeParsedTitle(title, company) {
  const t = String(title || '').trim();
  if (!t) return '';
  if (/^company\s*:/i.test(t)) return '';
  if (/contact\s*:/i.test(t) && t.length > 40) return '';
  if (/\bclient\b.*\bcontact\b/i.test(t)) return '';
  const c = String(company || '').trim();
  if (c && t.toLowerCase() === c.toLowerCase()) return '';
  if (c && t.toLowerCase().startsWith(`${c.toLowerCase()} —`)) {
    return t.slice(c.length + 3).trim();
  }
  return t;
}

export const EMPTY_ROLE_FORM = {
  title: '',
  company: '',
  contactName: '',
  contactEmail: '',
  industry: '',
  embeddable_requirements: [],
  green_flags: [],
  red_flags: [],
  roleSummary: '',
  companySummary: '',
};

export function formFromParsed(data) {
  const root = data?.data && typeof data.data === 'object' ? data.data : data;
  const flags = root.suggested_flags || root.suggestedFlags || emptyFlags;
  const company = String(root.company || '').trim();
  return {
    ...EMPTY_ROLE_FORM,
    ...root,
    company,
    title: sanitizeParsedTitle(root.title, company),
    companyType: 'Client',
    contactName: root.contactName || '',
    contactEmail: root.contactEmail || '',
    embeddable_requirements: [...asStringList(root.embeddable_requirements || root.embeddableRequirements)],
    green_flags: [...asStringList(flags.green)],
    red_flags: [...asStringList(flags.red)],
    roleSummary: root.roleSummary || '',
    companySummary: root.companySummary || '',
  };
}

export function formFromSaved(job) {
  const flags = job.suggested_flags || emptyFlags;
  const raw = job.raw_payload && typeof job.raw_payload === 'object' ? job.raw_payload : {};
  const hc = job.hiringContact && typeof job.hiringContact === 'object' ? job.hiringContact : {};
  return {
    ...job,
    companyType: job.companyType || raw.companyType || 'Client',
    contactName: job.contactName || raw.contactName || hc.name || '',
    contactEmail: job.contactEmail || raw.contactEmail || hc.email || '',
    embeddable_requirements: [...asStringList(job.embeddable_requirements)],
    green_flags: [...asStringList(flags.green)],
    red_flags: [...asStringList(flags.red)],
    roleSummary: job.roleSummary || raw.roleSummary || '',
    companySummary: job.companySummary || raw.companySummary || '',
    minExperienceMonths: job.minExperienceMonths ?? raw.minExperienceMonths ?? 0,
    maxExperienceMonths: job.maxExperienceMonths ?? raw.maxExperienceMonths ?? 0,
    minYears: job.minExperience ?? raw.minExperience ?? job.minYears,
    maxYears: job.maxExperience ?? raw.maxExperience ?? job.maxYears,
  };
}

export function payloadFromForm(form, extras = {}) {
  const sourceJdText =
    typeof extras.sourceJdText === 'string'
      ? extras.sourceJdText
      : typeof form.sourceJdText === 'string'
        ? form.sourceJdText
        : '';
  const payload = {
    ...form,
    companyType: 'Client',
    requirements: sourceJdText.trim() || form.requirements || '',
    sourceJdText: sourceJdText.trim() || undefined,
    embeddable_requirements: asStringList(form.embeddable_requirements),
    suggested_flags: {
      green: asStringList(form.green_flags),
      red: asStringList(form.red_flags),
    },
    status: extras.status ?? form.status ?? 'open',
    ...extras,
  };
  delete payload.green_flags;
  delete payload.red_flags;
  delete payload.requirements_count;
  delete payload.embeddings_count;
  delete payload.created_at;
  delete payload.id;
  delete payload.roleKey;
  delete payload.jdCode;
  delete payload.jdVersion;
  delete payload.roleStatus;
  if (!extras.roleId) {
    delete payload.roleId;
  }
  return payload;
}

export function locationInputValue(form) {
  const loc = form?.location;
  if (!loc) return '';
  if (typeof loc === 'string') return loc;
  if (typeof loc === 'object') {
    return [loc.city, loc.state, loc.country].filter(Boolean).join(', ');
  }
  return '';
}