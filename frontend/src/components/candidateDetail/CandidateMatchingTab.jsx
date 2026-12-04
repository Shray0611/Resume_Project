import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getResumeShortlistedMatches } from '../../api/client';
import { Banner } from '../ui';

export default function CandidateMatchingTab({ resumeId, candidateName }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!resumeId) return;
    setLoading(true);
    setError('');
    getResumeShortlistedMatches(resumeId)
      .then(setData)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [resumeId]);

  if (loading) {
    return <p className="text-sm text-muted-foreground">Loading shortlisted roles…</p>;
  }

  if (error) {
    return <Banner variant="error">{error}</Banner>;
  }

  const matches = data?.matches || [];

  return (
    <div className="space-y-4">
      <p className="text-sm text-muted-foreground">
        Roles where <span className="font-medium text-foreground">{candidateName}</span> is{' '}
        <span className="font-medium text-foreground">shortlisted</span> on this resume version (saved matches only).
      </p>

      <div className="overflow-hidden rounded-2xl border border-border bg-card">
        <div className="border-b border-border px-4 py-3">
          <p className="text-sm font-semibold text-foreground">
            {matches.length} shortlisted {matches.length === 1 ? 'role' : 'roles'}
          </p>
        </div>
        {matches.length === 0 ? (
          <p className="px-4 py-8 text-center text-sm text-muted-foreground">
            Not shortlisted on any role yet. Shortlist from a role’s Matches page.
          </p>
        ) : (
          <ul className="divide-y divide-border">
            {matches.map((row) => (
              <li key={row.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3.5">
                <div className="min-w-0">
                  <p className="font-medium text-foreground">
                    <Link to={`/roles/${row.jdId}/matches`} className="hover:underline">
                      {row.jobTitle}
                    </Link>
                  </p>
                  <p className="mt-0.5 text-xs text-muted-foreground">
                    {row.company}
                    {row.jdCode ? ` · ${row.jdCode}` : ''}
                    {row.domain ? ` · ${row.domain}` : ''}
                  </p>
                </div>
                <p className="text-lg font-semibold text-foreground tnum">{row.similarityPercentage}%</p>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}