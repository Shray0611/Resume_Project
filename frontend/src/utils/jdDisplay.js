/** Readable JD body for the role details panel. */
export function composeJdDisplayText(job) {
  if (!job) return '';
  const raw = job.raw_payload && typeof job.raw_payload === 'object' ? job.raw_payload : {};
  if (typeof raw.sourceJdText === 'string' && raw.sourceJdText.trim()) {
    return raw.sourceJdText.trim();
  }
  if (typeof job.requirements === 'string' && job.requirements.trim()) {
    return job.requirements.trim();
  }
  const parts = [];
  if (job.company && job.title) {
    parts.push(`${job.company} is hiring a ${job.title}.`);
  }
  const req = job.embeddable_requirements || [];
  if (req.length) {
    parts.push('\nRequirements');
    req.forEach((line) => parts.push(`• ${line}`));
  }
  const green = job.suggested_flags?.green || [];
  if (green.length) {
    parts.push('\nNice to have');
    green.forEach((line) => parts.push(`• ${line}`));
  }
  return parts.join('\n').trim();
}

export function whatGoodLooksLikeText(job) {
  const raw = job.raw_payload && typeof job.raw_payload === 'object' ? job.raw_payload : {};
  const fromRaw = raw.whatGoodLooksLike || raw.pastHiresNotes;
  if (typeof fromRaw === 'string' && fromRaw.trim()) return fromRaw.trim();
  if (typeof job.responsibilities === 'string' && job.responsibilities.trim()) {
    return job.responsibilities.trim();
  }
  return '';
}