const YEAR_RE = /(19|20)\d{2}/g;
const YM_RE = /(?:19|20)\d{2}(?:[-/.](\d{1,2}))?/g;
const PRESENT_RE = /present|current|now|ongoing/i;

function periodText(job) {
  if (!job || typeof job !== 'object') return '';
  const period = job.period;
  if (period && typeof period === 'object') {
    return [period.start_date, period.end_date].filter(Boolean).join(' ');
  }
  if (typeof period === 'string') return period;
  return [
    job.period,
    job.dates,
    job.startDate,
    job.endDate,
    job.start_date,
    job.end_date,
  ]
    .filter(Boolean)
    .join(' ');
}

function parseYearMonth(fragment, defaultMonth = 1) {
  const text = String(fragment || '').trim();
  if (!text || PRESENT_RE.test(text)) return null;
  const match = text.match(/^(?:19|20)\d{2}(?:[-/.](\d{1,2}))?/);
  if (!match) return null;
  const year = parseInt(match[0].slice(0, 4), 10);
  const month = match[1]
    ? Math.max(1, Math.min(12, parseInt(match[1], 10)))
    : defaultMonth;
  return [year, month];
}

function jobSpanMonths(job, today = new Date()) {
  const period = job?.period;
  let start = null;
  let end = null;
  if (period && typeof period === 'object') {
    if (period.start_date || period.start) {
      start = parseYearMonth(period.start_date || period.start);
    }
    const endRaw = period.end_date || period.end;
    if (endRaw) {
      end = PRESENT_RE.test(String(endRaw)) ? [today.getFullYear(), today.getMonth() + 1] : parseYearMonth(endRaw);
    }
  }
  if (start && end) {
    let months = (end[0] - start[0]) * 12 + (end[1] - start[1]);
    if (months < 0) return null;
    if (months === 0) months = 1;
    return Math.min(months, 40 * 12);
  }
  return spanMonths(periodText(job), today);
}

function spanMonths(period, today = new Date()) {
  const text = String(period || '');
  const present = PRESENT_RE.test(text);
  const starts = [];
  const ends = [];
  let match;
  const re = new RegExp(YM_RE.source, 'g');
  while ((match = re.exec(text)) !== null) {
    const year = parseInt(match[0].slice(0, 4), 10);
    const month = match[1] ? Math.max(1, Math.min(12, parseInt(match[1], 10))) : 1;
    const token = [year, month];
    if (!starts.length) starts.push(token);
    else ends.push(token);
  }
  if (!starts.length && !present) return null;

  const endYm = [today.getFullYear(), today.getMonth() + 1];
  let start;
  let end;
  if (present && !ends.length) {
    [start] = starts;
    end = endYm;
  } else if (starts.length === 1 && ends.length === 1) {
    [start] = starts;
    [end] = ends;
  } else if (starts.length >= 1 && !ends.length && !present) {
    if (starts.length === 1) return 12;
    start = starts.reduce((a, b) => (a[0] < b[0] || (a[0] === b[0] && a[1] < b[1]) ? a : b));
    end = starts.reduce((a, b) => (a[0] > b[0] || (a[0] === b[0] && a[1] > b[1]) ? a : b));
  } else {
    const all = [...starts, ...ends];
    start = all.reduce((a, b) => (a[0] < b[0] || (a[0] === b[0] && a[1] < b[1]) ? a : b));
    end = all.reduce((a, b) => (a[0] > b[0] || (a[0] === b[0] && a[1] > b[1]) ? a : b));
    if (present) {
      end =
        end[0] > endYm[0] || (end[0] === endYm[0] && end[1] > endYm[1]) ? end : endYm;
    }
  }
  let months = (end[0] - start[0]) * 12 + (end[1] - start[1]);
  if (months < 0) return null;
  if (months === 0 && (start[0] !== end[0] || start[1] !== end[1] || present)) months = 1;
  return Math.min(months, 40 * 12);
}

export function monthsFromExperience(experience) {
  if (!Array.isArray(experience) || !experience.length) return null;
  let total = 0;
  let found = false;
  for (const job of experience) {
    const span = jobSpanMonths(job);
    if (span == null) continue;
    found = true;
    total += span;
  }
  return found ? total : null;
}

export function partsFromTotalMonths(total) {
  const t = Math.max(0, Number(total) || 0);
  return { years: Math.floor(t / 12), months: t % 12, totalMonths: t };
}

export function totalMonthsFromParts(years, months = 0) {
  const y = Math.max(0, Number(years) || 0);
  const m = Math.max(0, Math.min(11, Number(months) || 0));
  return y * 12 + m;
}

export function formatExperienceDuration({
  years,
  months,
  totalMonths,
  experienceMonths,
  yearsExperience,
} = {}) {
  let total = totalMonths ?? null;
  if (total == null && yearsExperience != null) {
    total = totalMonthsFromParts(yearsExperience, experienceMonths ?? months ?? 0);
  }
  if (total == null && years != null) {
    total = totalMonthsFromParts(years, months ?? 0);
  }
  if (total == null) return '—';
  const { years: y, months: m } = partsFromTotalMonths(total);
  if (y === 0 && m === 0) return '0 months';
  const bits = [];
  if (y) bits.push(`${y} ${y === 1 ? 'year' : 'years'}`);
  if (m) bits.push(`${m} ${m === 1 ? 'month' : 'months'}`);
  return bits.join(', ');
}

export function syncExperienceDurationFromJobs(form) {
  const total = monthsFromExperience(form?.experience);
  if (total == null) return form;
  const { years, months } = partsFromTotalMonths(total);
  return {
    ...form,
    years_experience: years,
    experience_months: months,
    experience_total_months: total,
  };
}

export function jobDurationLabel(job) {
  const span = jobSpanMonths(job);
  if (span == null) return '';
  return formatExperienceDuration({ totalMonths: span });
}

/** Whole years only, for compact badges. Under a year stays "< 1 yr". */
export function jobYearsLabel(job) {
  const span = jobSpanMonths(job);
  if (span == null) return '';
  const years = Math.floor(span / 12);
  if (years < 1) return '< 1 yr';
  return years === 1 ? '1 yr' : `${years} yrs`;
}