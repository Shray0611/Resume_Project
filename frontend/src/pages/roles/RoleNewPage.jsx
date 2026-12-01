import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import ResumeUploader from '../../components/ResumeUploader';
import RoleReviewForm from '../../components/RoleReviewForm';
import { parseJobFile, parseJobText, saveJob } from '../../api/client';
import { formFromParsed, payloadFromForm } from '../../utils/jobForm';
import { Banner, Button, FieldTextarea, PageHeader, ScrollPage } from '../../components/ui';

export default function RoleNewPage() {
  const navigate = useNavigate();
  const [parsing, setParsing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [rawText, setRawText] = useState('');
  const [form, setForm] = useState(null);

  const applyParsed = (data) => {
    setForm(formFromParsed(data));
    setNotice('JD parsed. Review fields, then save. This creates role version 1.');
  };

  const handleFile = async (file) => {
    setParsing(true);
    setError('');
    try {
      const result = await parseJobFile(file);
      applyParsed(result.data || result);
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
    try {
      const result = await parseJobText(rawText);
      applyParsed(result.data || result);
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
      const payload = payloadFromForm(form, {
        status: 'open',
        jdVersion: 1,
      });
      const result = await saveJob(payload);
      const id = result.jd_id || result.data?.id;
      setNotice(`Saved ${result.data?.title || 'role'} (v1).`);
      if (id) navigate(`/roles/${id}`);
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const setField = (key, value) => setForm((prev) => ({ ...prev, [key]: value }));

  return (
    <ScrollPage>
      <Link to="/roles" className="text-sm text-muted-foreground hover:text-foreground">
        ← Back to roles
      </Link>
      <PageHeader
        title="New role"
        meta="Upload or paste a JD. Saving creates version 1."
      />

      {error && <Banner variant="error">{error}</Banner>}
      {notice && !form && <Banner variant="success">{notice}</Banner>}

      {!form && (
        <>
          <ResumeUploader
            onUpload={handleFile}
            isLoading={parsing}
            title="Drop a job description"
            hint="PDF or TXT · or paste text below"
          />
          <div className="rounded-2xl border border-border bg-gray-100 p-1">
            <div className="rounded-xl border border-border bg-card p-4 space-y-3">
              <span className="eyebrow text-[10px] text-gray-1000">Paste JD text</span>
              <FieldTextarea
                value={rawText}
                onChange={(e) => setRawText(e.target.value)}
                rows={8}
                placeholder="Paste the full job description here…"
              />
              <Button variant="primary" onClick={handleParseText} disabled={parsing || !rawText.trim()}>
                {parsing ? 'Parsing…' : 'Parse JD'}
              </Button>
            </div>
          </div>
        </>
      )}

      {form && (
        <>
          {notice && <Banner variant="success">{notice}</Banner>}
          <div className="flex justify-end">
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setForm(null);
                setNotice('');
              }}
            >
              Start over
            </Button>
          </div>
          <RoleReviewForm
            form={form}
            setField={setField}
            onSave={handleSave}
            saving={saving}
            saveLabel="Save role (v1)"
          />
        </>
      )}
    </ScrollPage>
  );
}