/** Resume-facing LLM match copy — no chunk ids or “chunk” wording. */

const MAX_EXCERPT = 240;

function trimExcerpt(text) {
  const t = String(text || '').trim();
  if (!t) return '';
  return t.length > MAX_EXCERPT ? `${t.slice(0, MAX_EXCERPT - 1)}…` : t;
}

function formatSection(section) {
  const s = String(section || '').trim();
  if (!s) return null;
  const nice = s.replace(/_/g, ' ');
  return nice.charAt(0).toUpperCase() + nice.slice(1).toLowerCase();
}

function excerptFromChunk(chunk) {
  if (!chunk || typeof chunk !== 'object') return '';
  const body = String(chunk.text || '').trim();
  const evidence = String(chunk.matched_evidence || '').trim();
  let pick = body;
  if (evidence.length >= 40) pick = evidence;
  else if (body && evidence) pick = body.length >= evidence.length ? body : evidence;
  else if (evidence) pick = evidence;
  if (pick.length < 20 && body.length > pick.length) pick = body;
  return trimExcerpt(pick);
}

function collectResumeExcerpts(row) {
  const seen = new Set();
  const parts = [];
  for (const chunk of row?.cited_chunks || []) {
    const ex = excerptFromChunk(chunk);
    if (!ex || ex.length < 12) continue;
    const key = ex.slice(0, 80);
    if (seen.has(key)) continue;
    seen.add(key);
    parts.push({ text: ex, section: chunk.section });
  }
  if (parts.length) return parts;

  const best = String(row?.best_chunk_text || '').trim();
  if (best && !/no resume section/i.test(best) && best.length >= 12) {
    return [{ text: trimExcerpt(best), section: row.best_chunk_type }];
  }
  return [];
}

function stripChunkLanguage(text) {
  let t = String(text || '').trim();
  if (!t) return '';
  t = t.replace(/\bchunks?\s+[Cc]\d+(?:\s*(?:,|and)\s*[Cc]\d+)*/gi, 'the resume');
  t = t.replace(/\b[Cc]\d+\b/g, '');
  t = t.replace(/\bchunks?\b/gi, 'resume');
  t = t.replace(/\bChunk shows\b/g, 'The resume shows');
  t = t.replace(/\bchunk shows\b/g, 'the resume shows');
  t = t.replace(/\bNo chunk\b/g, 'No part of the resume');
  t = t.replace(/\bno chunk\b/g, 'no part of the resume');
  t = t.replace(/\bretrieved section\b/gi, 'resume');
  t = t.replace(/\s{2,}/g, ' ').trim();
  return t;
}

function isNoSupportCopy(text) {
  if (!text) return true;
  return (
    /^no part of the resume/i.test(text) ||
    /^no (?:chunk|evidence|resume)/i.test(text) ||
    /does not support/i.test(text) ||
    /no explicit/i.test(text) ||
    /only a skill list mentions/i.test(text) ||
    /no integration evidence/i.test(text) ||
    /no slo/i.test(text) ||
    /not mentioned/i.test(text)
  );
}

function quoteResume(parts) {
  if (parts.length === 1) {
    const section = formatSection(parts[0].section);
    const q = parts[0].text;
    return section ? `From ${section} on the resume: “${q}”` : `From the resume: “${q}”`;
  }
  const merged = parts
    .slice(0, 2)
    .map((p) => p.text)
    .join(' … ');
  return `From the resume: “${merged}”`;
}

export function llmRowNarrative(row) {
  const score = Number(row?.llm_score);
  const excerpts = collectResumeExcerpts(row);
  const rawExpl = stripChunkLanguage(row?.explanation || row?.evidence);

  if (excerpts.length > 0 && score >= 2) {
    return quoteResume(excerpts);
  }

  if (score <= 1 && excerpts.length === 0) {
    if (rawExpl && !/\bchunk\b/i.test(rawExpl) && rawExpl.length > 20) {
      return rawExpl;
    }
    return 'No part of the resume supports this.';
  }

  if (excerpts.length > 0 && score <= 1) {
    return quoteResume(excerpts);
  }

  if (rawExpl && !isNoSupportCopy(rawExpl)) {
    return rawExpl;
  }

  if (excerpts.length > 0) {
    return quoteResume(excerpts);
  }

  if (score <= 2) {
    return rawExpl || 'No part of the resume clearly supports this.';
  }

  return rawExpl || 'Resume support is limited for this requirement.';
}

export function llmFitSummaryLine(result) {
  const reqs = result?.matches || [];
  const met = reqs.filter((r) => Number(r.llm_score) >= 4).length;
  const total = result?.total_requirements || reqs.length;
  if (!total) return 'Run Score with LLM to see requirement-level fit.';

  const best = reqs
    .filter((r) => Number(r.llm_score) >= 3)
    .map((r) => llmRowNarrative(r))
    .find((line) => line && !isNoSupportCopy(line));

  const lead = best || '';
  const trimmed = lead.length > 180 ? `${lead.slice(0, 177)}…` : lead;
  return `${met}/${total} requirements at 4+${trimmed ? ` — ${trimmed}` : '.'}`;
}