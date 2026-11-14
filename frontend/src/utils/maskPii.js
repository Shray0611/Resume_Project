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
    const digits = String(contact.phone).replace(/\D/g, '');
    if (digits.length > 4) {
      contact.phone = `${'*'.repeat(Math.min(digits.length - 4, 6))}${digits.slice(-4)}`;
    } else if (digits) {
      contact.phone = '***-***-****';
    }
  }
  maskedData.contact = contact;

  if (maskedData.email) maskedData.email = contact.email || maskedData.email;
  if (maskedData.phone) maskedData.phone = contact.phone || maskedData.phone;
  if (maskedData.full_name) maskedData.full_name = maskedData.name;

  return maskedData;
}

export function profileToViewerData(profileOrParsed) {
  if (!profileOrParsed) return null;
  const src = profileOrParsed.profile_json || profileOrParsed;
  return {
    name: src.name || src.full_name || profileOrParsed.full_name || 'Candidate',
    contact: src.contact || {
      phone: src.phone || profileOrParsed.phone || '',
      email: src.email || profileOrParsed.email || '',
      location: src.location || profileOrParsed.location || '',
    },
    summary: src.professional_summary || src.summary || '',
    professional_summary: src.professional_summary || src.summary || '',
    education: src.education || [],
    skills: src.skills || [],
    experience: src.experience || [],
    projects: src.projects || [],
    certifications: src.certifications || [],
    achievements_and_awards: src.achievements_and_awards || src.awards || [],
    awards: src.awards || [],
  };
}
