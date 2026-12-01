import React, { useEffect, useState } from 'react';
import ResumeUploader from '../components/ResumeUploader';
import { getJob, listJobs, parseJobFile, parseJobText, saveJob } from '../api/client';
import { placeLabel, yearsLabel } from '../utils/formatProfile';

const emptyFlags = { green: [], red: [], confirm: [] };

function listToText(value) {
  if (Array.isArray(value)) return value.join('\n');
  return value || '';
}

function textToList(value) {
  return String(value || '')
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean);
}

export default function JobsPage() {
  const [items, setItems] = useState([]);
  const [loadingList, setLoadingList] = useState(true);
  const [parsing, setParsing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [rawText, setRawText] = useState('');
  const [form, setForm] = useState(null);
  const [selected, setSelected] = useState(null);
  const [saveResult, setSaveResult] = useState(null);

  const refresh = async () => {
    const data = await listJobs();
    setItems(data.jds || []);
  };

  useEffect(() => {
    refresh()
      .catch((err) => setError(err.message))
      .finally(() => setLoadingList(false));
  }, []);

  const applyParsed = (data) => {
    const flags = data.suggested_flags || emptyFlags;
    setForm({
      ...data,
      embeddable_requirements_text: listToText(data.embeddable_requirements),
      green_text: listToText(flags.green),
      red_text: listToText(flags.red),
      confirm_text: listToText(flags.confirm),
    });
    setSelected(null);
    setSaveResult(null);
  };

  const handleFile = async (file) => {
    setParsing(true);
    setError('');
    setNotice('');
    try {
      const result = await parseJobFile(file);
      applyParsed(result.data || result);
      setNotice('JD parsed with the Python LLM. Review the fields, then save.');
    } catch (err) {
      setError(err.message);
    } finally {
      setParsing(false);
    }
  };

  const handleParseText = async () => {
    if (!rawText.trim()) return;
    setParsing(true);
    setError('');
    setNotice('');
    try {
      const result = await parseJobText(rawText);
      applyParsed(result.data || result);
      setNotice('JD parsed with the Python LLM. Review the fields, then save.');
    } catch (err) {
      setError(err.message);
    } finally {
      setParsing(false);
    }
  };

  const handleSave = async () => {
    if (!form) return;
    setSaving(true);
    setError('');
    try {
      const payload = {
        ...form,
        embeddable_requirements: textToList(form.embeddable_requirements_text),
        suggested_flags: {
          green: textToList(form.green_text),
          red: textToList(form.red_text),
          confirm: textToList(form.confirm_text),
        },
      };
      delete payload.embeddable_requirements_text;
      delete payload.green_text;
      delete payload.red_text;
      delete payload.confirm_text;
      const result = await saveJob(payload);
      setSaveResult(result);
      setNotice(
        `Saved ${result.data?.title || 'job'}. ${result.vectors_generated} requirement embeddings generated.`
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
    setForm(null);
    setSaveResult(null);
    try {
      setSelected(await getJob(id));
    } catch (err) {
      setError(err.message);
    }
  };

  const setField = (key, value) => setForm((prev) => ({ ...prev, [key]: value }));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-800">Job descriptions</h1>
        <p className="text-slate-500 mt-1">
          Upload or paste a JD, parse it with Python, then save metadata and requirement embeddings.
        </p>
      </div>

      {error && <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm">{error}</div>}
      {notice && <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm">{notice}</div>}

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <div className="space-y-4">
          <div className="bg-white border border-slate-200 rounded-2xl p-4">
            <h2 className="font-semibold text-slate-800 mb-3">Saved jobs</h2>
            {loadingList ? (
              <p className="text-sm text-slate-400">Loading…</p>
            ) : items.length === 0 ? (
              <p className="text-sm text-slate-400">No job descriptions saved yet.</p>
            ) : (
              <div className="space-y-2">
                {items.map((job) => (
                  <button
                    key={job.id}
                    onClick={() => openSaved(job.id)}
                    className={`w-full text-left rounded-xl border px-3 py-3 transition ${
                      selected?.id === job.id
                        ? 'border-indigo-400 bg-indigo-50'
                        : 'border-slate-200 hover:border-indigo-200'
                    }`}
                  >
                    <p className="font-medium text-slate-800 text-sm">{job.title}</p>
                    <p className="text-xs text-slate-500 mt-1">
                      {job.company} · {job.workLocation || placeLabel(job.location) || 'Location n/a'}
                    </p>
                    <p className="text-xs text-slate-400 mt-1">
                      {job.requirements_count || 0} requirements · {job.embeddings_count || 0} embeddings
                    </p>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>

        <div className="xl:col-span-2 space-y-4">
          {!form && !selected && (
            <>
              <ResumeUploader
                onUpload={handleFile}
                isLoading={parsing}
                title="Drop a job description"
                hint="PDF or TXT · or paste text below"
              />
              <div className="bg-white border border-slate-200 rounded-2xl p-4">
                <label className="text-sm font-medium text-slate-700">Paste JD text</label>
                <textarea
                  value={rawText}
                  onChange={(e) => setRawText(e.target.value)}
                  rows={8}
                  className="mt-2 w-full rounded-xl border border-slate-200 p-3 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  placeholder="Paste the full job description here…"
                />
                <button
                  onClick={handleParseText}
                  disabled={parsing || !rawText.trim()}
                  className="mt-3 px-5 py-2.5 bg-indigo-600 text-white rounded-xl font-medium hover:bg-indigo-700 disabled:opacity-50"
                >
                  {parsing ? 'Parsing…' : 'Parse with Python LLM'}
                </button>
              </div>
            </>
          )}

          {form && (
            <div className="bg-white border border-slate-200 rounded-2xl p-5 space-y-4">
              <div className="flex justify-between gap-3">
                <h2 className="font-semibold text-slate-800">Review before saving</h2>
                <button
                  className="text-sm text-slate-500"
                  onClick={() => {
                    setForm(null);
                    setNotice('');
                  }}
                >
                  Start over
                </button>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {[
                  ['title', 'Title'],
                  ['company', 'Company'],
                  ['location', 'Location'],
                  ['workLocation', 'Work location'],
                  ['jobCategory', 'Category'],
                  ['domain', 'Domain'],
                  ['employmentType', 'Employment type'],
                  ['yoe', 'Years of experience'],
                ].map(([key, label]) => (
                  <label key={key} className="text-xs text-slate-500">
                    {label}
                    <input
                      value={key === 'location' ? placeLabel(form[key]) : (form[key] || '')}
                      onChange={(e) => setField(key, e.target.value)}
                      className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-800"
                    />
                  </label>
                ))}
              </div>
              {['benefits'].map((key) => (
                <label key={key} className="block text-xs text-slate-500">
                  {key}
                  <textarea
                    rows={4}
                    value={form[key] || ''}
                    onChange={(e) => setField(key, e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-800"
                  />
                </label>
              ))}
              <label className="block text-xs text-slate-500">
                Requirements (one per line)
                <textarea
                  rows={6}
                  value={form.embeddable_requirements_text || ''}
                  onChange={(e) => setField('embeddable_requirements_text', e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-800"
                />
              </label>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <label className="text-xs text-slate-500">
                  Green flags
                  <textarea
                    rows={4}
                    value={form.green_text || ''}
                    onChange={(e) => setField('green_text', e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
                  />
                </label>
                <label className="text-xs text-slate-500">
                  Confirm with the candidate
                  <textarea
                    rows={4}
                    value={form.confirm_text || ''}
                    onChange={(e) => setField('confirm_text', e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
                  />
                </label>
                <label className="text-xs text-slate-500">
                  Red flags
                  <textarea
                    rows={4}
                    value={form.red_text || ''}
                    onChange={(e) => setField('red_text', e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
                  />
                </label>
              </div>
              <button
                onClick={handleSave}
                disabled={saving}
                className="px-5 py-2.5 bg-indigo-600 text-white rounded-xl font-medium hover:bg-indigo-700 disabled:opacity-50"
              >
                {saving ? 'Saving JD…' : 'Save job description'}
              </button>
            </div>
          )}

          {selected && (
            <div className="bg-white border border-slate-200 rounded-2xl p-5 space-y-4">
              <div className="flex justify-between gap-3">
                <div>
                  <h2 className="text-xl font-bold text-slate-800">{selected.title}</h2>
                  <p className="text-slate-500">{selected.company}</p>
                </div>
                <button className="text-sm text-slate-500" onClick={() => setSelected(null)}>
                  Close
                </button>
              </div>
              <div className="flex flex-wrap gap-2 text-xs">
                <span className="bg-slate-100 px-2 py-1 rounded-lg">{selected.workLocation || 'n/a'}</span>
                <span className="bg-slate-100 px-2 py-1 rounded-lg">{placeLabel(selected.location) || 'n/a'}</span>
                <span className="bg-slate-100 px-2 py-1 rounded-lg">
                  {yearsLabel(selected.minExperience, selected.maxExperience, selected.yoe) || 'YOE n/a'}
                </span>
                <span className="bg-slate-100 px-2 py-1 rounded-lg">{selected.domain || 'Domain n/a'}</span>
                <span className="bg-indigo-50 text-indigo-700 px-2 py-1 rounded-lg">
                  {selected.embeddings_count || 0} embeddings
                </span>
              </div>
              {selected.embeddable_requirements?.length > 0 && (
                <section>
                  <h3 className="font-semibold text-slate-800 mb-1">Requirements</h3>
                  <ul className="list-disc list-inside text-sm text-slate-600 space-y-1">
                    {selected.embeddable_requirements.map((req, idx) => (
                      <li key={idx}>{req}</li>
                    ))}
                  </ul>
                </section>
              )}
              {selected.suggested_flags && (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
                  <div>
                    <h3 className="font-semibold text-emerald-700 mb-1">Green flags</h3>
                    <ul className="list-disc list-inside text-slate-600 space-y-1">
                      {(selected.suggested_flags.green || []).map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>
                  <div>
                    <h3 className="font-semibold text-red-700 mb-1">Red flags</h3>
                    <ul className="list-disc list-inside text-slate-600 space-y-1">
                      {(selected.suggested_flags.red || []).map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>
                  <div>
                    <h3 className="font-semibold text-slate-800 mb-1">Confirm with the candidate</h3>
                    <ul className="list-disc list-inside text-slate-600 space-y-1">
                      {(selected.suggested_flags.confirm || []).map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              )}
            </div>
          )}

          {saveResult && (
            <div className="bg-white border border-slate-200 rounded-2xl p-4 text-sm text-slate-600">
              {saveResult.message} · JD {saveResult.jd_id}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
