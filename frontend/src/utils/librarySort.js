/** Numeric sort for HS-C-### and HS-### library tables. */

export function parseHsCandidateSerial(id) {
  const m = String(id || '').match(/HS-C-(\d+)/i);
  return m ? parseInt(m[1], 10) : Number.MAX_SAFE_INTEGER;
}

export function parseHsRoleSerial(id) {
  const m = String(id || '').match(/^HS-(\d+)/i);
  return m ? parseInt(m[1], 10) : Number.MAX_SAFE_INTEGER;
}

function resumeVersionNum(row) {
  if (row?.resumeVersion != null) return Number(row.resumeVersion) || 0;
  const m = String(row?.resumeCode || '').match(/-(\d+)\s*$/);
  return m ? parseInt(m[1], 10) : 0;
}

function jdVersionNum(row, roleVersionFn) {
  if (typeof roleVersionFn === 'function') return roleVersionFn(row) || 0;
  if (row?.jdVersion != null) return Number(row.jdVersion) || 0;
  return 0;
}

export function sortCandidateLibraryRows(rows) {
  return [...rows].sort((a, b) => {
    const byPerson = parseHsCandidateSerial(a.candidateId) - parseHsCandidateSerial(b.candidateId);
    if (byPerson !== 0) return byPerson;
    return resumeVersionNum(a) - resumeVersionNum(b);
  });
}

export function sortRoleLibraryRows(rows, roleVersionFn, roleIdFn) {
  return [...rows].sort((a, b) => {
    const byRole = parseHsRoleSerial(roleIdFn(a)) - parseHsRoleSerial(roleIdFn(b));
    if (byRole !== 0) return byRole;
    return jdVersionNum(a, roleVersionFn) - jdVersionNum(b, roleVersionFn);
  });
}

/** One library row per HS-### opening (pick scoring JD, else newest version). */
export function roleOpeningRepresentatives(items, roleIdFn, roleVersionFn) {
  const byRole = new Map();
  for (const row of items) {
    const rid = roleIdFn(row);
    if (!rid) continue;
    if (!byRole.has(rid)) byRole.set(rid, []);
    byRole.get(rid).push(row);
  }
  const reps = [];
  for (const versions of byRole.values()) {
    const sorted = [...versions].sort(
      (a, b) => jdVersionNum(b, roleVersionFn) - jdVersionNum(a, roleVersionFn),
    );
    const scoringId = sorted.find((v) => v.scoringJdId)?.scoringJdId;
    const pick =
      (scoringId && sorted.find((v) => String(v.id) === String(scoringId))) || sorted[0];
    reps.push(pick);
  }
  return reps;
}