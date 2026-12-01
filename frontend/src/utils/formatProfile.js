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

export function yearsLabel(min, max, fallback) {
  if (min != null && max != null && Number(min) !== Number(max)) return `${min}–${max} years`;
  if (min != null && max != null) return `${min} years`;
  if (min != null) return `${min}+ years`;
  if (max != null) return `up to ${max} years`;
  return fallback || '';
}
