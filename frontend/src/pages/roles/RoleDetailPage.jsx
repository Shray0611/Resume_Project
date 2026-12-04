import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ChevronDown, Pencil } from 'lucide-react';
import { getJob, getJdSavedMatches, listJobs, patchJobStatus } from '../../api/client';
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
  const [job, setJob] = useState(null);
  const [allJds, setAllJds] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [tab, setTab] = useState('details');
  const [versionPick, setVersionPick] = useState(false);
  const [statusOpen, setStatusOpen] = useState(false);
  const [jdMenuOpen, setJdMenuOpen] = useState(false);
  const [matchCount, setMatchCount] = useState(null);
  const [shortlistCount, setShortlistCount] = useState(null);

  useEffect(() => {
    setLoading(true);
    setError('');
    Promise.all([getJob(jdId), listJobs()])
      .then(([detail, list]) => {
        setJob(detail);
        setAllJds(list.jds || []);
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [jdId]);

  useEffect(() => {
    if (!jdId) return;
    getJdSavedMatches(jdId)
      .then((saved) => {
        setMatchCount(saved?.count ?? (saved?.matches?.length ?? 0));
        setShortlistCount(saved?.shortlisted_count ?? 0);
      })
      .catch(() => {
        setMatchCount(null);
        setShortlistCount(null);
      });
  }, [jdId]);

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
    try {
      const updated = await patchJobStatus(job.id, next);
      setJob(updated);
    } catch (err) {
      setError(err.message);
    } finally {
      setStatusOpen(false);
    }
  };

  if (loading) {
    return (
      <ScrollPage>
        <p className="text-sm text-muted-foreground">Loading role…</p>
      </ScrollPage>
    );
  }

  if (error && !job) {
    return (
      <ScrollPage>
        <Link to="/roles" className="text-sm text-muted-foreground hover:text-foreground">
          ← Back to roles
        </Link>
        <Banner variant="error">{error}</Banner>
      </ScrollPage>
    );
  }

  if (!job) {
    return (
      <ScrollPage>
        <Banner variant="error">Role not found.</Banner>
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