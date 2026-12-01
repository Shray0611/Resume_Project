const emptyFlags = { green: [], red: [], confirm: [] };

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

export function formFromParsed(data) {
  const flags = data.suggested_flags || emptyFlags;
  return {
    ...data,
    embeddable_requirements_text: listToText(data.embeddable_requirements),
    green_text: listToText(flags.green),
    red_text: listToText(flags.red),
    confirm_text: listToText(flags.confirm),
  };
}

export function formFromSaved(job) {
  const flags = job.suggested_flags || emptyFlags;
  return {
    ...job,
    embeddable_requirements_text: listToText(job.embeddable_requirements),
    green_text: listToText(flags.green),
    red_text: listToText(flags.red),
    confirm_text: listToText(flags.confirm?.length ? flags.confirm : []),
  };
}

export function payloadFromForm(form, extras = {}) {
  const payload = {
    ...form,
    embeddable_requirements: textToList(form.embeddable_requirements_text),
    suggested_flags: {
      green: textToList(form.green_text),
      red: textToList(form.red_text),
      confirm: textToList(form.confirm_text),
    },
    status: extras.status ?? form.status ?? 'open',
    ...extras,
  };
  delete payload.embeddable_requirements_text;
  delete payload.green_text;
  delete payload.red_text;
  delete payload.confirm_text;
  delete payload.requirements_count;
  delete payload.embeddings_count;
  delete payload.created_at;
  delete payload.id;
  return payload;
}