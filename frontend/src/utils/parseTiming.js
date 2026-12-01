const MIN_PARSE_UI_MS = 3200;

export async function ensureMinParseDuration(startedAt) {
  const elapsed = Date.now() - startedAt;
  if (elapsed < MIN_PARSE_UI_MS) {
    await new Promise((resolve) => window.setTimeout(resolve, MIN_PARSE_UI_MS - elapsed));
  }
}