import { useMemo } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  deleteCandidateProfile,
  deleteResumeVersion,
  deleteRoleOpening,
  getDashboard,
  getJob,
  getJdSavedMatches,
  getResume,
  getResumeJobMatches,
  listCandidates,
  listJobs,
  patchJobStatus,
  rematchJd,
  rematchResumeJobs,
  scoreResumeJobMatch,
  scoreSavedMatch,
  setCandidateScoringResume,
  setRoleScoringJd,
} from './client';
import { toggleShortlistFromCandidateMatch, toggleShortlistFromRoleMatch } from './matchShortlist';
import { queryKeys } from './queryKeys';

export function invalidateLibraryData(queryClient) {
  queryClient.invalidateQueries({ queryKey: queryKeys.dashboard });
  queryClient.invalidateQueries({ queryKey: queryKeys.candidates });
  queryClient.invalidateQueries({ queryKey: queryKeys.jobs });
}

export function invalidateAfterMatchChange(queryClient, { resumeId, jdId } = {}) {
  queryClient.invalidateQueries({ queryKey: queryKeys.dashboard });
  if (resumeId) {
    queryClient.invalidateQueries({ queryKey: queryKeys.resumeJobMatches(resumeId) });
  }
  if (jdId) {
    queryClient.invalidateQueries({ queryKey: queryKeys.jdMatches(jdId) });
  }
  if (!resumeId) {
    queryClient.invalidateQueries({ queryKey: ['resumeJobMatches'] });
  }
  if (!jdId) {
    queryClient.invalidateQueries({ queryKey: ['jdMatches'] });
  }
}

export function useDashboard() {
  return useQuery({
    queryKey: queryKeys.dashboard,
    queryFn: getDashboard,
  });
}

export function useCandidatesList() {
  return useQuery({
    queryKey: queryKeys.candidates,
    queryFn: async () => {
      const data = await listCandidates();
      return data.candidates || [];
    },
  });
}

export function useJobsList() {
  return useQuery({
    queryKey: queryKeys.jobs,
    queryFn: async () => {
      const data = await listJobs();
      return data.jds || [];
    },
  });
}

function listRowById(items, id) {
  if (!id || !Array.isArray(items)) return undefined;
  return items.find((row) => String(row.id) === String(id));
}

export function useResume(resumeId, options = {}) {
  const enabled = Boolean(resumeId) && (options.enabled ?? true);
  const listQuery = useCandidatesList();
  const listRow = useMemo(
    () => listRowById(listQuery.data, resumeId),
    [listQuery.data, resumeId],
  );
  const detailQuery = useQuery({
    queryKey: queryKeys.resume(resumeId),
    queryFn: () => getResume(resumeId),
    enabled,
  });
  const data = detailQuery.data ?? listRow;
  const isResolving = enabled && !data && (detailQuery.isPending || listQuery.isPending);
  return {
    ...detailQuery,
    data,
    listRow,
    detail: detailQuery.data,
    isResolving,
    isError: detailQuery.isError && !listRow,
  };
}

export function useJob(jdId, options = {}) {
  const enabled = Boolean(jdId) && (options.enabled ?? true);
  const listQuery = useJobsList();
  const listRow = useMemo(
    () => listRowById(listQuery.data, jdId),
    [listQuery.data, jdId],
  );
  const detailQuery = useQuery({
    queryKey: queryKeys.job(jdId),
    queryFn: () => getJob(jdId),
    enabled,
  });
  const detail = detailQuery.data;
  const data = detail ?? listRow;
  // GET /jds list omits embeddable_requirements; detail fetch is required for role setup UI.
  const isResolving =
    enabled &&
    !detail &&
    !detailQuery.isError &&
    (detailQuery.isPending || detailQuery.isFetching || (!listRow && listQuery.isPending));
  return {
    ...detailQuery,
    data,
    listRow,
    detail,
    isResolving,
    isError: detailQuery.isError && !listRow,
  };
}

export function useResumeJobMatches(resumeId, options = {}) {
  return useQuery({
    queryKey: queryKeys.resumeJobMatches(resumeId),
    queryFn: () => getResumeJobMatches(resumeId),
    enabled: Boolean(resumeId) && (options.enabled ?? true),
  });
}

export function useJdMatches(jdId, options = {}) {
  return useQuery({
    queryKey: queryKeys.jdMatches(jdId),
    queryFn: () => getJdSavedMatches(jdId),
    enabled: Boolean(jdId) && (options.enabled ?? true),
  });
}

export function useSetCandidateScoringResume() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ candidateId, resumeId }) => setCandidateScoringResume(candidateId, resumeId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.candidates });
    },
  });
}

export function useSetRoleScoringJd() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ roleId, jdId }) => setRoleScoringJd(roleId, jdId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.jobs });
    },
  });
}

export function useDeleteCandidateProfile() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (candidateId) => deleteCandidateProfile(candidateId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.candidates });
      queryClient.invalidateQueries({ queryKey: queryKeys.dashboard });
    },
  });
}

export function useDeleteRoleOpening() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (roleId) => deleteRoleOpening(roleId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.jobs });
      queryClient.invalidateQueries({ queryKey: queryKeys.dashboard });
    },
  });
}

export function useDeleteResumeVersion() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (resumeId) => deleteResumeVersion(resumeId),
    onSuccess: (_data, resumeId) => {
      queryClient.invalidateQueries({ queryKey: queryKeys.candidates });
      queryClient.removeQueries({ queryKey: queryKeys.resume(resumeId) });
      queryClient.invalidateQueries({ queryKey: queryKeys.dashboard });
    },
  });
}

export function usePatchJobStatus() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ jdId, status }) => patchJobStatus(jdId, status),
    onSuccess: (updated, { jdId }) => {
      queryClient.setQueryData(queryKeys.job(jdId), updated);
      queryClient.invalidateQueries({ queryKey: queryKeys.jobs });
    },
  });
}

export function useRematchResumeJobs(resumeId) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (minSimilarityPct) => rematchResumeJobs(resumeId, minSimilarityPct),
    onSuccess: (saved) => {
      queryClient.setQueryData(queryKeys.resumeJobMatches(resumeId), saved);
      invalidateAfterMatchChange(queryClient, { resumeId });
    },
  });
}

export function useRematchJd(jdId) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (minSimilarityPct) => rematchJd(jdId, minSimilarityPct),
    onSuccess: (saved) => {
      queryClient.setQueryData(queryKeys.jdMatches(jdId), saved);
      invalidateAfterMatchChange(queryClient, { jdId });
    },
  });
}

export function useToggleCandidateMatchShortlist(resumeId) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (match) => toggleShortlistFromCandidateMatch(match),
    onMutate: async (match) => {
      await queryClient.cancelQueries({ queryKey: queryKeys.resumeJobMatches(resumeId) });
      const previous = queryClient.getQueryData(queryKeys.resumeJobMatches(resumeId));
      const nextShortlisted = !match.shortlisted;
      if (previous?.matches) {
        queryClient.setQueryData(queryKeys.resumeJobMatches(resumeId), {
          ...previous,
          matches: previous.matches.map((row) =>
            row.id === match.id && row.origin !== 'role'
              ? { ...row, shortlisted: nextShortlisted }
              : row.id === match.id
                ? { ...row, shortlisted: nextShortlisted }
                : row,
          ),
        });
      }
      return { previous };
    },
    onError: (_err, _match, context) => {
      if (context?.previous) {
        queryClient.setQueryData(queryKeys.resumeJobMatches(resumeId), context.previous);
      }
    },
    onSettled: () => {
      invalidateAfterMatchChange(queryClient, { resumeId });
    },
  });
}

export function useToggleRoleMatchShortlist(jdId) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (match) => toggleShortlistFromRoleMatch(match),
    onMutate: async (match) => {
      await queryClient.cancelQueries({ queryKey: queryKeys.jdMatches(jdId) });
      const previous = queryClient.getQueryData(queryKeys.jdMatches(jdId));
      const nextShortlisted = !match.shortlisted;
      if (previous?.matches) {
        queryClient.setQueryData(queryKeys.jdMatches(jdId), {
          ...previous,
          matches: previous.matches.map((row) =>
            row.id === match.id ? { ...row, shortlisted: nextShortlisted } : row,
          ),
        });
      }
      return { previous };
    },
    onError: (_err, _match, context) => {
      if (context?.previous) {
        queryClient.setQueryData(queryKeys.jdMatches(jdId), context.previous);
      }
    },
    onSettled: () => {
      invalidateAfterMatchChange(queryClient, { jdId });
    },
  });
}

export function useScoreResumeJobMatch(resumeId) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (matchId) => scoreResumeJobMatch(matchId),
    onSuccess: (saved, matchId) => {
      queryClient.setQueryData(queryKeys.resumeJobMatches(resumeId), (prev) => {
        if (!prev?.matches) return prev;
        return {
          ...prev,
          matches: prev.matches.map((row) =>
            row.id === matchId
              ? {
                  ...row,
                  llmScore: saved.llmScore,
                  llmBreakdown: saved.llmBreakdown,
                  llmScoredAt: saved.llmScoredAt,
                }
              : row,
          ),
        };
      });
    },
  });
}

export function useScoreJdResumeMatch(jdId) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (matchId) => scoreSavedMatch(matchId),
    onSuccess: (saved, matchId) => {
      queryClient.setQueryData(queryKeys.jdMatches(jdId), (prev) => {
        if (!prev?.matches) return prev;
        return {
          ...prev,
          matches: prev.matches.map((row) =>
            row.id === matchId
              ? {
                  ...row,
                  llmScore: saved.llmScore,
                  llmBreakdown: saved.llmBreakdown,
                  llmScoredAt: saved.llmScoredAt,
                }
              : row,
          ),
        };
      });
    },
  });
}