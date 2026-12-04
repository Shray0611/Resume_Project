import { patchJdResumeMatch, patchResumeJdMatch } from './client';

/** Shortlist toggle from candidate → roles matches page. */
export async function toggleShortlistFromCandidateMatch(match) {
  if (match.shortlistOrigin === 'role' && match.crossMatchId) {
    await patchJdResumeMatch(match.crossMatchId, { shortlisted: false });
    return;
  }
  if (match.shortlistOrigin === 'both' && match.crossMatchId) {
    await Promise.all([
      patchResumeJdMatch(match.id, { shortlisted: false }),
      patchJdResumeMatch(match.crossMatchId, { shortlisted: false }),
    ]);
    return;
  }
  if (match.origin === 'role') {
    await patchJdResumeMatch(match.id, { shortlisted: !match.shortlisted });
    return;
  }
  await patchResumeJdMatch(match.id, { shortlisted: !match.shortlisted });
}

/** Shortlist toggle from role → candidates matches page. */
export async function toggleShortlistFromRoleMatch(match) {
  if (match.shortlistOrigin === 'candidate' && match.crossMatchId) {
    await patchResumeJdMatch(match.crossMatchId, { shortlisted: false });
    return;
  }
  if (match.shortlistOrigin === 'both' && match.crossMatchId) {
    await Promise.all([
      patchJdResumeMatch(match.id, { shortlisted: false }),
      patchResumeJdMatch(match.crossMatchId, { shortlisted: false }),
    ]);
    return;
  }
  if (match.origin === 'candidate') {
    await patchResumeJdMatch(match.id, { shortlisted: !match.shortlisted });
    return;
  }
  await patchJdResumeMatch(match.id, { shortlisted: !match.shortlisted });
}