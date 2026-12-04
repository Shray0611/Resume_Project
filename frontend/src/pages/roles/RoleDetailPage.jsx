import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { useJdMatches, useJob, useJobsList, usePatchJobStatus } from '../../api/hooks';
import RoleDetailHeader from '../../components/roleDetail/RoleDetailHeader';
import RoleDetailTabs from '../../components/roleDetail/RoleDetailTabs';
import RoleDetailsTab from '../../components/roleDetail/RoleDetailsTab';
import { navigateRoleTab } from '../../components/roleDetail/roleTabNavigation';
import RoleVersionPickDialog from '../../components/roleDetail/RoleVersionPickDialog';
import { isRoleOpen, roleId as roleCode, roleVersion } from '../../utils/roleHelpers';
import { Banner, ScrollPage } from '../../components/ui';

export default function RoleDetailPage() {
  const { roleId: jdId } = useParams();
  const navigate = useNavigate();
  const { data: job, isResolving, isError: jobError, error: jobErr } = useJob(jdId);
  const { data: allJds = [] } = useJobsList();
  const { data: savedMatches } = useJdMatches(jdId);
  const patchStatus = usePatchJobStatus();
  const [actionError, setActionError] = useState('');
  const [tab, setTab] = useState('details');
  const [versionPick, setVersionPick] = useState(false);
  const [statusOpen, setStatusOpen] = useState(false);
  const [jdMenuOpen, setJdMenuOpen] = useState(false);

  const error = actionError || (jobError ? jobErr?.message : '');

  useEffect(() => {
    setTab('details');
  }, [jdId]);
  const matchCount = savedMatches?.count ?? savedMatches?.matches?.length ?? null;
  const shortlistCount = savedMatches?.shortlisted_count ?? null;

  const versions = useMemo(() => {
    if (!job) return [];
    const key = roleCode(job);
    return allJds
      .filter((j) => roleCode(j) === key)
      .sort((a, b) => roleVersion(b) - roleVersion(a));
  }, [allJds, job]);

  const toggleStatus = async () => {
    if (!job) return;
    const next = isRoleOpen(job) ? 'closed' : 'open';
    setActionError('');
    try {
      await patchStatus.mutateAsync({ jdId: job.id, status: next });
    } catch (err) {
      setActionError(err.message);
    } finally {
      setStatusOpen(false);
    }
  };

  if (isResolving) {
    return (
      <ScrollPage>
        <p className="text-sm text-muted-foreground">Loading role…</p>
      </ScrollPage>
    );
  }

  if (!job) {
    return (
      <ScrollPage>
        <Link to="/roles" className="text-sm text-muted-foreground hover:text-foreground">
          ← Back to roles
        </Link>
        <Banner variant="error">{error || 'Role not found.'}</Banner>
      </ScrollPage>
    );
  }

  const v = roleVersion(job);

  return (
    <ScrollPage className="space-y-4">
      <p className="text-xs text-muted-foreground">
        <Link to="/roles" className="hover:text-foreground">
          Roles
        </Link>
        <span className="mx-1.5 text-border">›</span>
        <span className="text-foreground">{job.title}</span>
      </p>

      {error ? <Banner variant="error">{error}</Banner> : null}

      <RoleDetailHeader
        job={job}
        versions={versions}
        onNavigateJd={(id) => navigate(`/roles/${id}`)}
        statusOpen={statusOpen}
        onStatusOpenChange={setStatusOpen}
        onToggleStatus={toggleStatus}
        jdMenuOpen={jdMenuOpen}
        onJdMenuOpenChange={setJdMenuOpen}
        onRoleSetup={() => setVersionPick(true)}
        showMatchLink
      />

      <RoleDetailTabs
        active={tab}
        matchCount={matchCount}
        shortlistCount={shortlistCount}
        onChange={(next) => {
          if (next === 'details') {
            setTab('details');
            return;
          }
          navigateRoleTab(navigate, job.id, next);
        }}
      />

      {tab === 'details' && <RoleDetailsTab job={job} versions={versions} />}

      <RoleVersionPickDialog
        open={versionPick}
        version={v}
        jdId={job.id}
        onClose={() => setVersionPick(false)}
        onNavigate={(path) => navigate(path)}
      />
    </ScrollPage>
  );
}