export function placeLabel(place) {
  if (!place) return '';
  if (typeof place === 'string') return place;
  return [place.city, place.state, place.country].filter(Boolean).join(', ');
}

export function periodLabel(period) {
  if (!period) return '';
  if (typeof period === 'string') return period;
  const start = period.start_date || '';
  const end = period.end_date || '';
  if (start && end) return `${start} - ${end}`;
  return start || end || '';
}

export function formatRelativeTime(iso) {
  if (!iso) return '—';
  const then = new Date(iso);
  if (Number.isNaN(then.getTime())) return '—';
  const diffMs = Date.now() - then.getTime();
  const mins = Math.floor(diffMs / 60000);
  if (mins < 1) return 'just now';
  if (mins < 60) return `${mins} min ago`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours} hr ago`;
  const days = Math.floor(hours / 24);
  if (days < 14) return `${days} day${days === 1 ? '' : 's'} ago`;
  const weeks = Math.floor(days / 7);
  if (weeks < 8) return `${weeks} wk ago`;
  return then.toLocaleDateString();
}

export function yearsLabel(min, max, fallback) {
  if (min != null && max != null && Number(min) !== Number(max)) return `${min}–${max} years`;
  if (min != null && max != null) return `${min} years`;
  if (min != null) return `${min}+ years`;
  if (max != null) return `up to ${max} years`;
  return fallback || '';
}
