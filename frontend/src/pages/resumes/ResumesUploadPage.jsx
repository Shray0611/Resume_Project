import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import ResumeUploader from '../../components/ResumeUploader';
import ResumeViewer from '../../components/ResumeViewer';
import { listResumes, parseResumeFile, saveResume, getResume } from '../../api/client';
import { maskPII, profileToViewerData } from '../../utils/maskPii';
import { Banner, Button, PageHeader, ScrollPage } from '../../components/ui';

function candidateYears(item) {
  const years = item?.years_experience ?? item?.profile?.years_experience;
  return years != null ? `${years} years` : 'Years not found';
}

export default function ResumesUploadPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [items, setItems] = useState([]);
  const [loadingList, setLoadingList] = useState(true);
  const [parsing, setParsing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [fileName, setFileName] = useState('');
  const [parsed, setParsed] = useState(null);
  const [saveResult, setSaveResult] = useState(null);
  const [selected, setSelected] = useState(null);

  const refresh = async () => {
    const data = await listResumes();
    setItems(data.resumes || []);
  };

  useEffect(() => {
    refresh()
      .catch((err) => setError(err.message))
      .finally(() => setLoadingList(false));
  }, []);

  const handleUpload = async (file) => {
    setParsing(true);
    setError('');
    setNotice('');
    setSaveResult(null);
    setSelected(null);
    setFileName(file.name);
    try {
      const result = await parseResumeFile(file);
      setParsed(result.data || result.profile);
      setNotice('Parsed with the Python LLM. Review the profile, then save it.');
    } catch (err) {
      setError(err.message);
      setParsed(null);
    } finally {
      setParsing(false);
    }
  };

  const handleSave = async () => {
    if (!parsed) return;
    setSaving(true);
    setError('');
    try {
      const result = await saveResume(parsed);
      setSaveResult(result);
      setNotice(
        `Saved ${result.resume_code || 'resume'} for ${result.candidate_name}. ${result.chunks_count} chunks embedded.`,
      );
      await refresh();
      if (result.resume_id) {
        setTimeout(() => navigate('/resumes'), 800);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const openSaved = async (id) => {
    setError('');
    setParsed(null);
    setSaveResult(null);
    try {
      const data = await getResume(id);
      setSelected(data);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    const preview = searchParams.get('preview');
    if (preview) {
      openSaved(preview);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchParams]);

  const viewerData = parsed
    ? profileToViewerData(parsed)
    : selected
      ? profileToViewerData(selected.profile, selected.raw_parsed)
      : null;

  return (
    <ScrollPage>
      <Link to="/resumes" className="text-sm text-muted-foreground hover:text-foreground">
        ← Back to resume library
      </Link>
      <PageHeader
        title="Add resume"
        meta="Parse a PDF or TXT, save a new candidate version (HS-C-###-##), and embed chunks."
      />

      {error && <Banner variant="error">{error}</Banner>}
      {notice && (
        <div className="rounded-xl border border-success/35 bg-success/10 px-4 py-3 text-sm text-foreground">{notice}</div>
      )}

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <div className="space-y-4 xl:col-span-1">
          <div className="rounded-2xl border border-border bg-card p-4">
            <h2 className="mb-3 text-sm font-semibold text-foreground">Recent versions</h2>
            {loadingList ? (
              <p className="text-sm text-muted-foreground">Loading…</p>
            ) : items.length === 0 ? (
              <p className="text-sm text-muted-foreground">No resumes saved yet.</p>
            ) : (
              <div className="max-h-64 space-y-2 overflow-y-auto">
                {items.slice(0, 12).map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => openSaved(item.id)}
                    className="w-full rounded-xl border border-border px-3 py-2.5 text-left transition hover:border-gray-700 hover:bg-secondary/40"
                  >
                    <p className="text-sm font-medium text-foreground">{item.name}</p>
                    <p className="mt-0.5 font-mono text-[10px] text-muted-foreground tnum">
                      {item.resumeCode || item.id?.slice(0, 8)} · {candidateYears(item)}
                    </p>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>

        <div className="space-y-4 xl:col-span-2">
          {!parsed && !selected && (
            <ResumeUploader
              onUpload={handleUpload}
              isLoading={parsing}
              title="Drop a candidate resume"
              hint="PDF or TXT · parsed by Python Groq"
            />
          )}

          {viewerData && (
            <ResumeViewer
              data={viewerData}
              maskedData={maskPII(viewerData)}
              fileName={fileName || selected?.name || 'Saved profile'}
              onReset={() => {
                setParsed(null);
                setSelected(null);
                setSaveResult(null);
                setFileName('');
                setNotice('');
              }}
              footer={
                parsed ? (
                  <div className="flex flex-wrap items-center gap-3 pt-2">
                    <Button variant="primary" onClick={handleSave} disabled={saving}>
                      {saving ? 'Saving…' : 'Save resume version'}
                    </Button>
                    <p className="text-xs text-muted-foreground">
                      Creates or updates HS-C-### and saves resume version ## with embeddings.
                    </p>
                  </div>
                ) : selected ? (
                  <p className="space-y-1 text-xs text-muted-foreground">
                    <span className="block font-mono tnum">
                      {selected.resumeCode || selected.id} · {selected.chunks_count} chunks
                    </span>
                  </p>
                ) : null
              }
            />
          )}

          {saveResult && (
            <div className="rounded-2xl border border-border bg-card p-4 text-sm text-muted-foreground">
              {saveResult.message}
              {saveResult.resume_code ? (
                <span className="ml-2 font-mono text-foreground tnum">{saveResult.resume_code}</span>
              ) : null}
            </div>
          )}
        </div>
      </div>
    </ScrollPage>
  );
}