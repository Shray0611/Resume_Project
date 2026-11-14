import React, { useEffect, useState } from 'react';
import { Briefcase, FileText, Layers, UserCheck } from 'lucide-react';
import { getDashboard } from '../api/client';

const CARDS = [
  { key: 'resumes', label: 'Saved resumes', icon: FileText },
  { key: 'current_profiles', label: 'Current profiles', icon: UserCheck },
  { key: 'jds', label: 'Job descriptions', icon: Briefcase },
  { key: 'chunks_with_embeddings', label: 'Embedded chunks', icon: Layers },
];

export default function OverviewPage({ onNavigate }) {
  const [stats, setStats] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    getDashboard()
      .then((data) => {
        setStats(data);
        setError('');
      })
      .catch((err) => setError(err.message));
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-800">Screening overview</h1>
        <p className="text-slate-500 mt-1">
          Parse with the Python LLM, save validated profiles and JDs, then rank candidates.
        </p>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm">
          Could not load dashboard stats. Start the backend on port 8000. {error}
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {CARDS.map((card) => {
          const Icon = card.icon;
          return (
            <div key={card.key} className="bg-white border border-slate-200 rounded-2xl p-5">
              <div className="flex items-center justify-between">
                <p className="text-sm text-slate-500">{card.label}</p>
                <Icon className="w-4 h-4 text-indigo-500" />
              </div>
              <p className="text-3xl font-semibold mt-3">{stats ? stats[card.key] : '—'}</p>
            </div>
          );
        })}
      </div>

      {stats && (
        <div className="bg-white border border-slate-200 rounded-2xl p-5 text-sm text-slate-600 space-y-2">
          <p>
            JD requirements with embeddings:{' '}
            <span className="font-medium text-slate-800">
              {stats.requirements_with_embeddings}/{stats.jd_requirements}
            </span>
          </p>
          <p>
            Resume chunks with embeddings:{' '}
            <span className="font-medium text-slate-800">
              {stats.chunks_with_embeddings}/{stats.resume_chunks}
            </span>
          </p>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <button
          onClick={() => onNavigate('resumes')}
          className="text-left bg-indigo-600 text-white rounded-2xl p-5 hover:bg-indigo-700 transition"
        >
          <p className="font-semibold">Upload a resume</p>
          <p className="text-indigo-100 text-sm mt-1">Parse, review, and save a candidate profile.</p>
        </button>
        <button
          onClick={() => onNavigate('jobs')}
          className="text-left bg-white border border-slate-200 rounded-2xl p-5 hover:border-indigo-300 transition"
        >
          <p className="font-semibold text-slate-800">Add a job description</p>
          <p className="text-slate-500 text-sm mt-1">Parse a JD, review requirements, and save embeddings.</p>
        </button>
        <button
          onClick={() => onNavigate('matching')}
          className="text-left bg-white border border-slate-200 rounded-2xl p-5 hover:border-indigo-300 transition"
        >
          <p className="font-semibold text-slate-800">Run matching</p>
          <p className="text-slate-500 text-sm mt-1">Rank every saved candidate against a JD.</p>
        </button>
      </div>
    </div>
  );
}
