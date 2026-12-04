import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { FileText, Plus } from 'lucide-react';
import {
  deleteResumeVersion,
  getResume,
  getResumeJobMatches,
  listCandidates,
  setCandidateScoringResume,
} from '../../api/client';
import CandidateDetailTabs from '../../components/candidateDetail/CandidateDetailTabs';
import CandidateProfileTab from '../../components/candidateDetail/CandidateProfileTab';
import {
  candidateKey,
  initialsFromName,
  resumeVersion,
  resumeSourceLabel,
  yearsExperienceLabel,
} from '../../utils/candidateHelpers';
import { profileViewFromResume } from '../../utils/candidateDetailView';
import { placeLabel } from '../../utils/formatProfile';
import { Banner, Button, ScrollPage } from '../../components/ui';

export default function CandidateDetailPage() {
  const { candidateId: resumeId } = useParams();
  const navigate = useNavigate();
  const [detail, setDetail] = useState(null);
  const [allVersions, setAllVersions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [versionLoading, setVersionLoading] = useState(false);
  const [error, setError] = useState('');
  const [matchCount, setMatchCount] = useState(null);
  const [shortlistCount, setShortlistCount] = useState(null);
  const [deleteBusy, setDeleteBusy] = useState(false);

  useEffect(() => {
    setLoading(true);
    setError('');
    Promise.all([getResume(resumeId), listCandidates()])
      .then(([one, list]) => {
        setDetail(one);
        setAllVersions(list.candidates || []);
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [resumeId]);

  useEffect(() => {
    if (!detail?.id) return;
    getResumeJobMatches(detail.id)
      .then((res) => {
        setMatchCount(res?.count ?? (res?.matches?.length ?? 0));
        setShortlistCount(res?.shortlisted_count ?? 0);
      })
      .catch(() => {
        setMatchCount(null);
        setShortlistCount(null);
      });
  }, [detail?.id]);

  const versions = useMemo(() => {
    if (!detail) return [];
    const key = detail.candidateId;
    return allVersions
      .filter((r) => r.candidateId === key)
      .sort((a, b) => resumeVersion(b) - resumeVersion(a));
  }, [allVersions, detail]);

  const headerView = useMemo(() => profileViewFromResume(detail), [detail]);

  const onVersionChange = (nextId) => {
    if (!nextId || nextId === detail?.id) return;
    setVersionLoading(true);
    navigate(`/candidates/${nextId}`, { replace: true });
  };

  const matchResumeId = useMemo(() => {
    if (!detail?.candidateId) return null;
    const peer = allVersions.find((r) => r.candidateId === detail.candidateId);
    if (peer?.scoringResumeId) return peer.scoringResumeId;
    const sorted = allVersions
      .filter((r) => r.candidateId === detail.candidateId)
      .sort((a, b) => resumeVersion(a) - resumeVersion(b));
    return sorted[0]?.id || null;
  }, [allVersions, detail?.candidateId]);

  const isMatchVersion = Boolean(detail?.id && matchResumeId === detail.id);

  const onSetMatchVersion = async () => {
    if (!detail?.candidateId) return;
    setError('');
    try {
      await setCandidateScoringResume(detail.candidateId, detail.id);
      const list = await listCandidates();
      setAllVersions(list.candidates || []);
    } catch (err) {
      setError(err.message);
    }
  };

  const onDeleteVersion = async () => {
    if (!detail?.id) return;
    if (!window.confirm(`Delete resume version ${detail.resumeCode || detail.id}?`)) return;
    setDeleteBusy(true);
    setError('');
    try {
      await deleteResumeVersion(detail.id);
      const list = await listCandidates();
      const left = (list.candidates || [])
        .filter((r) => r.candidateId === detail.candidateId)
        .sort((a, b) => (a.resumeVersion || 0) - (b.resumeVersion || 0));
      if (left.length > 0) {
        navigate(`/candidates/${left[0].id}`, { replace: true });
      } else {
        navigate('/candidates');
      }
    } catch (err) {
      setError(err.message);
      setDeleteBusy(false);
    }
  };

  useEffect(() => {
    setVersionLoading(false);
  }, [resumeId]);

  if (loading) {
    return (
      <ScrollPage>
        <p className="text-sm text-muted-foreground">Loading candidate…</p>
      </ScrollPage>
    );
  }

  if (error && !detail) {
    return (
      <ScrollPage>
        <Link to="/candidates" className="text-sm text-muted-foreground hover:text-foreground">
          ← Back to candidates
        </Link>
        <Banner variant="error">{error}</Banner>
      </ScrollPage>
    );
  }

  if (!detail) {
    return (
      <ScrollPage>
        <Banner variant="error">Resume version not found.</Banner>
      </ScrollPage>
    );
  }

  const location = headerView?.contactCity || '—';
  const headline =
    headerView?.headline ||
    [targetRoleFromDetail(detail), detail.domain].filter(Boolean).join(' · ');

  return (
    <ScrollPage className="max-w-[960px] space-y-5">
      <p className="text-xs text-muted-foreground">
        <Link to="/candidates" className="hover:text-foreground">
          Candidates
        </Link>
        <span className="mx-1.5 text-border">›</span>
        <span className="text-foreground">{headerView?.name || detail.name || '—'}</span>
      </p>

      {error ? <Banner variant="error">{error}</Banner> : null}

      <header className="flex flex-wrap items-start gap-4">
        <div
          className="flex size-14 shrink-0 items-center justify-center rounded-2xl border border-border bg-secondary text-lg font-semibold text-foreground"
          aria-hidden
        >
          {initialsFromName(detail.name)}
        </div>
        <div className="min-w-0 flex-1 space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="title-type text-2xl font-semibold tracking-tight text-foreground sm:text-[1.75rem]">
              {detail.name}
            </h1>
            <span className="rounded-md border border-dashed border-border px-1.5 py-0.5 font-mono text-[10px] text-muted-foreground tnum">
              {candidateKey(detail)}
            </span>
            <span className="inline-flex h-7 items-center gap-1.5 rounded-lg border border-border bg-card px-2 text-xs text-muted-foreground">
              <FileText className="size-3.5" />
              <span className="tnum">{versions.length || 1}</span> resume
              {versions.length === 1 ? '' : 's'}
            </span>
          </div>
          {headline ? (
            <p className="text-sm font-medium text-muted-foreground">{headline}</p>
          ) : null}
          <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground">
            <span>{location}</span>
            {detail.domain ? (
              <>
                <span className="text-border">·</span>
                <span className="rounded-full border border-border bg-secondary px-2 py-0.5 text-[10px] font-medium text-foreground">
                  {detail.domain}
                </span>
              </>
            ) : null}
            <span className="text-border">·</span>
            <span className="tnum">{yearsExperienceLabel(detail)}</span>
            <span className="text-border">·</span>
            <span>{resumeSourceLabel(detail)}</span>
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button
            variant="outline"
            size="sm"
            icon={<Plus className="size-3.5" />}
            onClick={() => navigate(`/candidates/${detail.id}/edit?mode=new`)}
          >
            New version
          </Button>
        </div>
      </header>

      <CandidateDetailTabs
        active="profile"
        matchCount={matchCount}
        shortlistCount={shortlistCount}
        onChange={(next) => {
          if (next === 'matches') navigate(`/candidates/${detail.id}/matches`);
          else if (next === 'shortlist') navigate(`/candidates/${detail.id}/matches?view=shortlist`);
        }}
      />

      <CandidateProfileTab
          detail={detail}
          versions={versions.length ? versions : [detail]}
          onVersionChange={onVersionChange}
          versionLoading={versionLoading}
          onEdit={() => navigate(`/candidates/${detail.id}/edit`)}
          onDeleteVersion={onDeleteVersion}
          onSetMatchVersion={onSetMatchVersion}
          isMatchVersion={isMatchVersion}
          deleteBusy={deleteBusy}
        />
    </ScrollPage>
  );
}

function targetRoleFromDetail(detail) {
  if (detail?.targetRoleName) return detail.targetRoleName;
  const h = String(detail?.headline || '').trim();
  if (h) return h.split('·')[0].trim() || h;
  return '';
}