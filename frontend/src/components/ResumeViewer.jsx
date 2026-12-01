import React, { useState } from 'react';
import MaskedField from './MaskedField';
import Section from './Section';
import { periodLabel, placeLabel } from '../utils/formatProfile';

const formatAchievement = (item) => {
  if (!item) return '';
  if (typeof item === 'string') return item;
  const bits = [item.title || item.name, item.issuer, item.year].filter(Boolean);
  const head = bits.join(' — ');
  return item.description ? `${head}${head ? ': ' : ''}${item.description}` : head;
};

const formatCert = (item) => {
  if (!item) return '';
  if (typeof item === 'string') return item;
  const bits = [item.name || item.title || item.certification, item.issuer, item.year].filter(Boolean);
  const head = bits.join(' — ');
  return item.credential_id ? `${head}${head ? ' · ' : ''}ID ${item.credential_id}` : head;
};

const ResumeViewer = ({ data, maskedData, fileName, onReset, footer }) => {
  const [showOriginal, setShowOriginal] = useState(false);
  const displayData = showOriginal ? data : (maskedData || data);
  const summary = displayData.professional_summary || displayData.summary;
  const achievements = displayData.achievements_and_awards || displayData.awards || [];
  const certifications = displayData.certifications || [];
  const projects = displayData.projects || [];

  return (
    <div className="bg-white rounded-2xl shadow-xl overflow-hidden border border-slate-200">
      {/* Header */}
      <div className="bg-indigo-600 px-6 py-4 flex flex-wrap justify-between items-center gap-3">
        <div className="flex items-center gap-3 flex-wrap">
          <h2 className="text-white text-xl font-semibold">Resume Preview</h2>
          <span className="bg-white/20 text-white text-xs px-3 py-1 rounded-full">
            {fileName}
          </span>
          {displayData.years_experience != null && (
            <span className="bg-white text-indigo-700 text-xs font-semibold px-3 py-1 rounded-full">
              {displayData.years_experience} years experience
            </span>
          )}
        </div>
        <div className="flex items-center gap-3 flex-wrap">
          <button
            onClick={() => setShowOriginal(!showOriginal)}
            className={`text-xs px-3 py-1 rounded-lg transition ${
              showOriginal 
                ? 'bg-white text-indigo-600' 
                : 'bg-white/20 text-white hover:bg-white/30'
            }`}
          >
            {showOriginal ? 'Show Masked' : 'Show Original'}
          </button>
          <button 
            onClick={onReset}
            className="text-white/80 hover:text-white transition text-sm flex items-center gap-1"
          >
            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
            </svg>
            Upload New
          </button>
        </div>
      </div>

      <div className="p-6 space-y-6">
        {/* Personal Information */}
        <div className="border-b border-slate-200 pb-4">
          <h3 className="text-lg font-bold text-slate-800 mb-2 flex items-center gap-2">
            <span className={`px-2 py-0.5 rounded text-xs ${showOriginal ? 'bg-yellow-100 text-yellow-700' : 'bg-indigo-100 text-indigo-700'}`}>
              {showOriginal ? 'ORIGINAL' : 'MASKED'}
            </span>
            Personal Information
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
            <MaskedField label="Full Name" value={displayData.name} isMasked={!showOriginal} />
            <MaskedField label="Phone" value={displayData.contact?.phone || 'Not found'} isMasked={!showOriginal} />
            <MaskedField label="Email" value={displayData.contact?.email || 'Not found'} isMasked={!showOriginal} />
            <MaskedField label="Location" value={placeLabel(displayData.contact?.location) || 'Not found'} isMasked={false} />
            <MaskedField label="Domain" value={displayData.domain || 'Not found'} isMasked={false} />
            <MaskedField
              label="Years of experience"
              value={displayData.years_experience != null ? `${displayData.years_experience} years` : 'Not found'}
              isMasked={false}
            />
          </div>
          {summary && (
            <div className="mt-3">
              <p className="text-xs text-slate-400">Professional Summary</p>
              <p className="text-sm text-slate-700">{summary}</p>
            </div>
          )}
        </div>

        {/* Education */}
        <Section title="Education">
          {displayData.education && displayData.education.length > 0 ? (
            displayData.education.map((edu, idx) => (
              <div key={idx} className="border-l-2 border-indigo-200 pl-4 py-1">
                <p className="font-semibold text-slate-800">{edu.institution || 'Institution not specified'}</p>
                <p className="text-slate-600 text-sm">{edu.degree || ''}</p>
                <p className="text-slate-400 text-xs">
                  {placeLabel(edu.location)} {periodLabel(edu.period) ? `| ${periodLabel(edu.period)}` : ''}
                </p>
              </div>
            ))
          ) : (
            <p className="text-slate-400 text-sm">No education information found</p>
          )}
        </Section>

        {/* Skills */}
        <Section title="Skills">
          {displayData.skills && displayData.skills.length > 0 ? (
            <div className="flex flex-wrap gap-2">
              {displayData.skills.map((skill, idx) => (
                <span key={idx} className="px-3 py-1 bg-indigo-50 text-indigo-700 rounded-lg text-sm">
                  {skill}
                </span>
              ))}
            </div>
          ) : (
            <p className="text-slate-400 text-sm">No skills information found</p>
          )}
        </Section>

        {/* Experience */}
        <Section title="Work Experience">
          {displayData.experience && displayData.experience.length > 0 ? (
            displayData.experience.map((exp, idx) => (
              <div key={idx} className="mb-4 last:mb-0">
                <div className="flex flex-wrap justify-between items-start">
                  <div>
                    <p className="font-semibold text-slate-800">{exp.company || 'Company not specified'}</p>
                    {exp.role && <p className="text-sm text-indigo-600 font-medium">{exp.role}</p>}
                  </div>
                  {periodLabel(exp.period) && (
                    <span className="text-xs text-slate-400 bg-slate-100 px-2 py-0.5 rounded">
                      {periodLabel(exp.period)}
                    </span>
                  )}
                </div>
                {exp.bullets && exp.bullets.length > 0 && (
                  <ul className="mt-2 space-y-1 text-sm text-slate-600 list-disc list-inside">
                    {exp.bullets.map((bullet, i) => (
                      <li key={i} className="leading-relaxed">{bullet}</li>
                    ))}
                  </ul>
                )}
              </div>
            ))
          ) : (
            <p className="text-slate-400 text-sm">No work experience found</p>
          )}
        </Section>

        {projects.length > 0 && (
          <Section title="Projects">
            {projects.map((proj, idx) => (
              <div key={idx} className="border-l-2 border-indigo-200 pl-4 py-1 mb-3 last:mb-0">
                <p className="font-semibold text-slate-800">{proj.name || 'Project'}</p>
                {(proj.tech || proj.tech_stack) && (
                  <p className="text-xs text-slate-400">{proj.tech || proj.tech_stack}</p>
                )}
                <p className="text-sm text-slate-600 mt-1">{proj.description || ''}</p>
              </div>
            ))}
          </Section>
        )}

        <Section title="Certifications">
          {certifications.length > 0 ? (
            <ul className="list-disc list-inside text-sm text-slate-600 space-y-1">
              {certifications.map((cert, idx) => (
                <li key={idx}>{formatCert(cert)}</li>
              ))}
            </ul>
          ) : (
            <p className="text-slate-400 text-sm">No certifications found</p>
          )}
        </Section>

        <Section title="Achievements & Awards">
          {achievements.length > 0 ? (
            <ul className="list-disc list-inside text-sm text-slate-600 space-y-1">
              {achievements.map((award, idx) => (
                <li key={idx}>{formatAchievement(award)}</li>
              ))}
            </ul>
          ) : (
            <p className="text-slate-400 text-sm">No awards or achievements found</p>
          )}
        </Section>

        {footer}
      </div>
    </div>
  );
};

export default ResumeViewer;