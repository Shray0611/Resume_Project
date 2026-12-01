/** Structured JD fields from a parse API response. */
export function parsedJdPayload(result) {
  if (!result || typeof result !== 'object') return result;
  if (result.data && typeof result.data === 'object' && !Array.isArray(result.data)) {
    const inner = result.data;
    if (
      inner.title != null ||
      inner.company != null ||
      inner.embeddable_requirements != null ||
      inner.embeddableRequirements != null
    ) {
      return inner;
    }
    if (inner.data && typeof inner.data === 'object') {
      return inner.data;
    }
  }
  return result;
}

export function rawTextFromParseResult(result, fallback = '') {
  const fromApi =
    (typeof result?.raw_text === 'string' && result.raw_text) ||
    (typeof result?.extracted_text === 'string' && result.extracted_text) ||
    '';
  const fb = typeof fallback === 'string' ? fallback : '';
  return (fromApi || fb).trim();
}