import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Plus, Search } from 'lucide-react';
import {
  deleteCandidateProfile,
  listCandidates,
  setCandidateScoringResume,
} from '../../api/client';
import {
  formatResumeCreated,
  resumeSourceLabel,
  targetRoleName,
  yearsExperienceLabel,
} from '../../utils/candidateHelpers';
import {
  IdCol,
  LibraryRow,
  LibraryTable,
  LibraryTableSection,
  LibraryThead,
  OpenActionCell,
  RowDeleteCell,
  ScoringSelect,
  TextCol,
} from '../../components/library/LibraryListTable';
import { sortCandidateLibraryRows } from '../../utils/librarySort';
import { Banner, Button, PageHeader, ScrollPage } from '../../components/ui';

export default function CandidatesListPage() {
  const navigate = useNavigate();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [q, setQ] = useState('');
  const [busyKey, setBusyKey] = useState('');

  const refresh = useCallback(async () => {
    const data = await listCandidates();
    setItems(data.candidates || []);
  }, []);

  useEffect(() => {
    refresh()
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [refresh]);

  const peopleCount = useMemo(() => new Set(items.map((r) => r.candidateId).filter(Boolean)).size, [items]);

  const versionsByCandidate = useMemo(() => {
    const map = new Map();
    for (const row of items) {
      const cid = row.candidateId;
      if (!cid) continue;
      if (!map.has(cid)) map.set(cid, []);
      map.get(cid).push(row);
    }
    for (const list of map.values()) {
      list.sort((a, b) => (a.resumeVersion || 0) - (b.resumeVersion || 0));
    }
    return map;
  }, [items]);

  const rows = useMemo(() => {
    const needle = q.trim().toLowerCase();
    const filtered = !needle
      ? items
      : items.filter((row) => {
          const blob = [
            row.name,
            row.targetRoleName,
            row.resumeCode,
            row.candidateId,
            row.domain,
            yearsExperienceLabel(row),
          ]
            .filter(Boolean)
            .join(' ')
            .toLowerCase();
          return blob.includes(needle);
        });
    return sortCandidateLibraryRows(filtered);
  }, [items, q]);

  const onScoringChange = async (candidateId, resumeId) => {
    setBusyKey(`score-${candidateId}`);
    setError('');
    try {
      await setCandidateScoringResume(candidateId, resumeId);
      await refresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyKey('');
    }
  };

  const onDeleteCandidate = async (e, row) => {
    e?.stopPropagation?.();
    const cid = row.candidateId;
    if (!cid) return;
    if (!window.confirm(`Delete candidate ${cid} and every resume version?`)) return;
    setBusyKey(`del-c-${cid}`);
    setError('');
    try {
      await deleteCandidateProfile(cid);
      await refresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyKey('');
    }
  };

  const colCount = 9;

  return (
    <ScrollPage className="max-w-[1440px]">
      <PageHeader
        title="Candidates"
        meta={`${peopleCount} candidates`}
        actions={
          <Button variant="primary" icon={<Plus className="size-4" />} onClick={() => navigate('/candidates/new')}>
            New candidate
          </Button>
        }
      />

      {error && <Banner variant="error">{error}</Banner>}

      <div className="flex flex-wrap items-center justify-end gap-3">
        <div className="relative w-full max-w-xs">
          <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search candidates…"
            className="h-9 w-full rounded-xl border border-border bg-gray-200 pl-9 pr-3 text-sm focus-ring"
          />
        </div>
      </div>

      <LibraryTableSection>
        <LibraryTable>
          <LibraryThead>
            <th className="w-11" aria-label="Delete profile" />
            <th>Candidate ID</th>
            <th className="min-w-[160px]">Name</th>
            <th>Experience</th>
            <th className="min-w-[140px]">Target role</th>
            <th>Domain</th>
            <th className="min-w-[8.5rem]">Match version</th>
            <th className="min-w-[6rem]">Updated</th>
            <th className="w-16 text-right">Open</th>
          </LibraryThead>
          <tbody>
            {loading ? (
              <tr>
                <td colSpan={colCount} className="px-5 py-12 text-center text-muted-foreground">
                  Loading…
                </td>
              </tr>
            ) : rows.length === 0 ? (
              <tr>
                <td colSpan={colCount} className="px-5 py-14 text-center">
                  <p className="text-sm text-muted-foreground">No candidates match.</p>
                  <Button className="mt-4" variant="primary" onClick={() => navigate('/candidates/new')}>
                    New candidate
                  </Button>
                </td>
              </tr>
            ) : (
              rows.map((row) => {
                const cid = row.candidateId;
                const versions = versionsByCandidate.get(cid) || [];
                const scoringId = row.scoringResumeId || versions[0]?.id;
                return (
                  <LibraryRow
                    key={row.id}
                    scoring={row.isScoringVersion}
                    onClick={() => navigate(`/candidates/${row.id}`)}
                  >
                    <RowDeleteCell
                      label={`Delete candidate ${cid}`}
                      disabled={busyKey === `del-c-${cid}`}
                      onDelete={(e) => onDeleteCandidate(e, row)}
                    />
                    <IdCol>{cid || '—'}</IdCol>
                    <TextCol>
                      <p className="truncate font-medium">{row.name || '—'}</p>
                      <p className="mt-0.5 truncate text-xs text-muted-foreground">{resumeSourceLabel(row)}</p>
                    </TextCol>
                    <TextCol>
                      <span className="tnum">{yearsExperienceLabel(row)}</span>
                    </TextCol>
                    <TextCol>
                      <p className="max-w-[180px] truncate">{targetRoleName(row)}</p>
                    </TextCol>
                    <TextCol>{row.domain || '—'}</TextCol>
                    <TextCol onClick={(e) => e.stopPropagation()}>
                      {cid && versions.length > 0 ? (
                        <ScoringSelect
                          value={scoringId}
                          disabled={busyKey === `score-${cid}`}
                          ariaLabel={`Match version for ${cid}`}
                          onChange={(id) => onScoringChange(cid, id)}
                        >
                          {versions.map((v) => (
                            <option key={v.id} value={v.id}>
                              {v.resumeCode || `v${v.resumeVersion}`}
                            </option>
                          ))}
                        </ScoringSelect>
                      ) : (
                        '—'
                      )}
                    </TextCol>
                    <TextCol muted>
                      <span className="text-xs tnum">{formatResumeCreated(row.created_at)}</span>
                    </TextCol>
                    <OpenActionCell onOpen={() => navigate(`/candidates/${row.id}`)} />
                  </LibraryRow>
                );
              })
            )}
          </tbody>
        </LibraryTable>
      </LibraryTableSection>
    </ScrollPage>
  );
}