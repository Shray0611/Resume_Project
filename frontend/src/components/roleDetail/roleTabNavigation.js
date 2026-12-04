/** Shared Matches / Shortlist / Details tab routing for a JD version. */
export function navigateRoleTab(navigate, jdId, tab, { replace = false } = {}) {
  if (tab === 'matches') {
    navigate(`/roles/${jdId}/matches`, { replace });
    return;
  }
  if (tab === 'shortlist') {
    navigate(`/roles/${jdId}/matches?view=shortlist`, { replace });
    return;
  }
  navigate(`/roles/${jdId}`, { replace });
}