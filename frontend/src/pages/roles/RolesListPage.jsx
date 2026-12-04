import React, { useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Briefcase, CircleCheck, Lock, Plus, Search } from 'lucide-react';
import { useDeleteRoleOpening, useJobsList, useSetRoleScoringJd } from '../../api/hooks';
import { isRoleOpen, jdCode, roleId, roleStatusLabel, roleVersion } from '../../utils/roleHelpers';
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
import { roleOpeningRepresentatives, sortRoleLibraryRows } from '../../utils/librarySort';
import { Banner, Button, PageHeader, ScrollPage, cn } from '../../components/ui';

const TABS = ['Open', 'Closed', 'All'];

function formatUpdated(createdAt) {
  if (!createdAt) return '—';
  try {
    return new Date(createdAt).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' });
  } catch {
    return '—';
  }
}

export default function RolesListPage() {
  const navigate = useNavigate();
  const { data: items = [], isPending, isError, error: queryError } = useJobsList();
  const setScoring = useSetRoleScoringJd();
  const deleteRole = useDeleteRoleOpening();
  const [actionError, setActionError] = useState('');
  const [tab, setTab] = useState('Open');
  const [q, setQ] = useState('');
  const [busyKey, setBusyKey] = useState('');
  const error = actionError || (isError ? queryError?.message : '');
  const loading = isPending && items.length === 0;

  const versionsByRole = useMemo(() => {
    const map = new Map();
    for (const row of items) {
      const rid = roleId(row);
      if (!rid) continue;
      if (!map.has(rid)) map.set(rid, []);
      map.get(rid).push(row);
    }
    for (const list of map.values()) {
      list.sort((a, b) => roleVersion(a) - roleVersion(b));
    }
    return map;
  }, [items]);

  const roleSearchText = (r) =>
    `${r.title} ${r.company} ${r.domain || ''} ${roleId(r)} ${jdCode(r)}`.toLowerCase();

  const rows = useMemo(() => {
    const needle = q.trim().toLowerCase();
    const reps = roleOpeningRepresentatives(items, roleId, roleVersion);
    const filtered = reps
      .filter((r) => {
        if (tab === 'All') return true;
        return tab === 'Open' ? isRoleOpen(r) : !isRoleOpen(r);
      })
      .filter((r) => {
        if (!needle) return true;
        const rid = roleId(r);
        const versions = versionsByRole.get(rid) || [r];
        return versions.some((v) => roleSearchText(v).includes(needle));
      });
    return sortRoleLibraryRows(filtered, roleVersion, roleId);
  }, [items, tab, q, versionsByRole]);

  const openCount = useMemo(
    () => roleOpeningRepresentatives(items, roleId, roleVersion).filter((r) => isRoleOpen(r)).length,
    [items],
  );
  const colCount = 9;

  const onScoringChange = async (rid, jdId) => {
    setBusyKey(`score-${rid}`);
    setActionError('');
    try {
      await setScoring.mutateAsync({ roleId: rid, jdId });
    } catch (err) {
      setActionError(err.message);
    } finally {
      setBusyKey('');
    }
  };

  const onDeleteRole = async (e, job) => {
    e?.stopPropagation?.();
    const rid = roleId(job);
    if (!rid) return;
    if (!window.confirm(`Delete role ${rid} and every JD version?`)) return;
    setBusyKey(`del-r-${rid}`);
    setActionError('');
    try {
      await deleteRole.mutateAsync(rid);
    } catch (err) {
      setActionError(err.message);
    } finally {
      setBusyKey('');
    }
  };

  return (
    <ScrollPage>
      <PageHeader
        title="Roles"
        meta={`${openCount} open role${openCount === 1 ? '' : 's'}`}
        actions={
          <Button variant="primary" icon={<Plus className="size-4" />} onClick={() => navigate('/roles/new')}>
            New role
          </Button>
        }
      />

      {error && <Banner variant="error">{error}</Banner>}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex items-center gap-1 rounded-xl border border-border bg-gray-200 p-1">
          {TABS.map((t) => {
            const active = tab === t;
            const Icon = t === 'Open' ? CircleCheck : t === 'Closed' ? Lock : Briefcase;
            return (
              <button
                key={t}
                type="button"
                onClick={() => setTab(t)}
                className={cn(
                  'inline-flex h-8 items-center gap-1.5 rounded-lg px-3 text-xs transition-colors',
                  active ? 'bg-gray-300 text-foreground' : 'text-muted-foreground hover:text-foreground',
                )}
              >
                <Icon className="size-3.5" />
                {t}
              </button>
            );
          })}
        </div>
        <div className="relative w-full max-w-xs">
          <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search roles…"
            className="h-9 w-full rounded-xl border border-border bg-gray-200 pl-9 pr-3 text-sm focus-ring"
          />
        </div>
      </div>

      <LibraryTableSection>
        <LibraryTable>
          <LibraryThead>
            <th className="w-11" aria-label="Delete role" />
            <th>Role ID</th>
            <th className="min-w-[160px]">Title</th>
            <th className="min-w-[120px]">Company</th>
            <th>Domain</th>
            <th className="min-w-[8.5rem]">Match version</th>
            <th>Status</th>
            <th className="min-w-[6rem]">Updated</th>
            <th className="w-16 text-right">Open</th>
          </LibraryThead>
          <tbody>
            {loading ? (
              <tr>
                <td colSpan={colCount} className="px-5 py-10 text-center text-muted-foreground">
                  Loading…
                </td>
              </tr>
            ) : rows.length === 0 ? (
              <tr>
                <td colSpan={colCount} className="px-5 py-14 text-center">
                  <p className="text-muted-foreground">No roles match.</p>
                  <Link to="/roles/new" className="mt-2 inline-block text-sm underline-offset-2 hover:underline">
                    New role
                  </Link>
                </td>
              </tr>
            ) : (
              rows.map((job) => {
                const open = isRoleOpen(job);
                const rid = roleId(job);
                const versions = versionsByRole.get(rid) || [];
                const scoringId = job.scoringJdId || versions[0]?.id;
                const openJdId = scoringId || job.id;
                const versionCount = versions.length;
                return (
                  <LibraryRow
                    key={rid || job.id}
                    scoring={job.isScoringVersion}
                    onClick={() => navigate(`/roles/${openJdId}`)}
                  >
                    <RowDeleteCell
                      label={`Delete role ${rid}`}
                      disabled={busyKey === `del-r-${rid}`}
                      onDelete={(e) => onDeleteRole(e, job)}
                    />
                    <IdCol>{rid || '—'}</IdCol>
                    <TextCol>
                      <p className="truncate font-medium">{job.title}</p>
                      {versionCount > 1 ? (
                        <p className="mt-0.5 text-xs text-muted-foreground tnum">{versionCount} JD versions</p>
                      ) : null}
                    </TextCol>
                    <TextCol>{job.company}</TextCol>
                    <TextCol>{job.domain || '—'}</TextCol>
                    <TextCol onClick={(e) => e.stopPropagation()}>
                      {rid && versions.length > 0 ? (
                        <ScoringSelect
                          value={scoringId}
                          disabled={busyKey === `score-${rid}`}
                          ariaLabel={`Match version for ${rid}`}
                          onChange={(id) => onScoringChange(rid, id)}
                        >
                          {versions.map((v) => (
                            <option key={v.id} value={v.id}>
                              {v.jdCode || jdCode(v)}
                            </option>
                          ))}
                        </ScoringSelect>
                      ) : (
                        '—'
                      )}
                    </TextCol>
                    <TextCol>
                      <span
                        className={cn(
                          'text-xs font-medium',
                          open ? 'text-success' : 'text-muted-foreground',
                        )}
                      >
                        {roleStatusLabel(job)}
                      </span>
                    </TextCol>
                    <TextCol muted>
                      <span className="text-xs tnum">{formatUpdated(job.created_at)}</span>
                    </TextCol>
                    <OpenActionCell onOpen={() => navigate(`/roles/${openJdId}`)} />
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