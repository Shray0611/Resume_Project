export const queryKeys = {
  dashboard: ['dashboard'],
  candidates: ['candidates'],
  jobs: ['jobs'],
  resume: (id) => ['resume', id],
  job: (id) => ['job', id],
  resumeJobMatches: (resumeId) => ['resumeJobMatches', resumeId],
  jdMatches: (jdId) => ['jdMatches', jdId],
};