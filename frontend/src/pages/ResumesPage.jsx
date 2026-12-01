import React, { useEffect, useState } from 'react';
import ResumeUploader from '../components/ResumeUploader';
import ResumeViewer from '../components/ResumeViewer';
import { listResumes, parseResumeFile, saveResume, getResume } from '../api/client';
import { maskPII, profileToViewerData } from '../utils/maskPii';

function candidateYears(item) {
  const years = item?.years_experience ?? item?.profile?.years_experience;
  return years != null ? `${years} years` : 'Years not found';
}

export default function ResumesPage() {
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
        `Saved current approved profile for ${result.candidate_name}. ${result.chunks_count} chunks, ${result.embeddings_generated} embeddings.`
      );
      await refresh();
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

  const viewerData = parsed
    ? profileToViewerData(parsed)
    : selected
      ? profileToViewerData(selected.profile, selected.raw_parsed)
      : null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-800">Resumes & candidate profiles</h1>
        <p className="text-slate-500 mt-1">
          Parse with Python, save one current approved profile per candidate, then embed chunks from the JSON.
        </p>
      </div>

      {error && <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm">{error}</div>}
      {notice && <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm">{notice}</div>}

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <div className="xl:col-span-1 space-y-4">
          <div className="bg-white border border-slate-200 rounded-2xl p-4">
            <h2 className="font-semibold text-slate-800 mb-3">Saved candidates</h2>
            {loadingList ? (
              <p className="text-sm text-slate-400">Loading…</p>
            ) : items.length === 0 ? (
              <p className="text-sm text-slate-400">No resumes saved yet.</p>
            ) : (
              <div className="space-y-2">
                {items.map((item) => (
                  <button
                    key={item.id}
                    onClick={() => openSaved(item.id)}
                    className={`w-full text-left rounded-xl border px-3 py-3 transition ${
                      selected?.id === item.id
                        ? 'border-indigo-400 bg-indigo-50'
                        : 'border-slate-200 hover:border-indigo-200'
                    }`}
                  >
                    <p className="font-medium text-slate-800 text-sm">{item.name}</p>
                    <p className="text-xs text-slate-500 mt-1">
                      {candidateYears(item)}
                      {' · '}
                      {item.profile?.email || 'No email'} · {item.chunks_count} chunks · {item.embeddings_count} embeddings
                    </p>
                    {item.profile?.is_current && (
                      <span className="inline-block mt-2 text-[10px] uppercase tracking-wide bg-emerald-100 text-emerald-700 px-2 py-0.5 rounded-full">
                        Current profile
                      </span>
                    )}
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>

        <div className="xl:col-span-2 space-y-4">
          {!parsed && !selected && (
            <ResumeUploader
              onUpload={handleUpload}
              isLoading={parsing}
              title="Drop a candidate resume"
              hint="PDF or TXT · parsed by Python Groq, not the browser"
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
                  <div className="pt-2 flex flex-wrap items-center gap-3">
                    <button
                      onClick={handleSave}
                      disabled={saving}
                      className="px-5 py-2.5 bg-indigo-600 text-white rounded-xl font-medium hover:bg-indigo-700 disabled:opacity-50"
                    >
                      {saving ? 'Saving profile…' : 'Save candidate profile'}
                    </button>
                    <p className="text-xs text-slate-500">
                      Saves the resume JSON, the current approved CANDIDATE_PROFILES row, chunks, and 768-d embeddings.
                    </p>
                  </div>
                ) : selected ? (
                  <div className="text-xs text-slate-500 space-y-1">
                    <p>Resume ID: {selected.id}</p>
                    <p>Chunks: {selected.chunks_count} · Embeddings: {selected.embeddings_count}</p>
                    {selected.profile && <p>Profile status: {selected.profile.status} · current: {String(selected.profile.is_current)}</p>}
                  </div>
                ) : null
              }
            />
          )}

          {saveResult && (
            <div className="bg-white border border-slate-200 rounded-2xl p-4 text-sm">
              <p className="font-semibold text-slate-800">Save result</p>
              <p className="text-slate-600 mt-1">{saveResult.message}</p>
              <p className="text-slate-500 mt-2">
                Profile {saveResult.profile_id} · {saveResult.chunks_count} chunks embedded
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
