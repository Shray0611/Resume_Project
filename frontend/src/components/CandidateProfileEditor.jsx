import React, { useEffect, useRef, useState } from 'react';
import { Briefcase, FolderKanban, Sparkles, User } from 'lucide-react';
import { DetailCard } from './roleDetail/DetailCard';
import {
  jobBullets,
  patchEducation,
  patchExperience,
  patchProject,
  periodFromInput,
  periodInputValue,
  setJobBulletsText,
} from '../utils/candidateForm';
import { formatExperienceDuration, totalMonthsFromParts } from '../utils/experienceDuration';
import { AutoGrowTextarea, FieldInput } from './ui';

const DOMAINS = ['Technical', 'Sales', 'Marketing'];

const inputClass =
  'h-9 w-full rounded-lg border border-input bg-background px-2.5 text-sm text-foreground shadow-sm focus-ring';

function parseSkillsText(text) {
  return String(text || '')
    .split(/[,;|\n]/)
    .map((s) => s.trim())
    .filter(Boolean);
}

export default function CandidateProfileEditor({
  form,
  setForm,
  setField,
  idSection = null,
  banner = null,
}) {
  if (!form) return null;

  const patchContact = (key, value) => {
    setForm((prev) => ({
      ...prev,
      contact: { ...(prev.contact || {}), [key]: value },
    }));
  };

  const patchLocation = (key, value) => {
    setForm((prev) => ({
      ...prev,
      contact: {
        ...(prev.contact || {}),
        location: { ...(prev.contact?.location || {}), [key]: value },
      },
    }));
  };

  const [skillsDraft, setSkillsDraft] = useState(() => (form.skills || []).join(', '));
  const lastExternalSkills = useRef(JSON.stringify(form.skills || []));

  useEffect(() => {
    const external = JSON.stringify(form.skills || []);
    if (external !== lastExternalSkills.current) {
      lastExternalSkills.current = external;
      setSkillsDraft((form.skills || []).join(', '));
    }
  }, [form.skills]);

  const commitSkills = () => {
    const skills = parseSkillsText(skillsDraft);
    lastExternalSkills.current = JSON.stringify(skills);
    setField('skills', skills);
  };

  const skillChips = parseSkillsText(skillsDraft);

  return (
    <div className="space-y-5">
      {banner}
      {idSection}

      <DetailCard title="Basics" icon={<User className="size-4 text-muted-foreground" />}>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="block space-y-1.5 sm:col-span-2">
            <span className="eyebrow text-[10px] text-gray-1000">Full name</span>
            <FieldInput
              className="font-semibold"
              value={form.name || ''}
              onChange={(e) => setField('name', e.target.value)}
            />
          </label>
          <label className="block space-y-1.5">
            <span className="eyebrow text-[10px] text-gray-1000">Target role</span>
            <FieldInput
              value={form.headline || ''}
              onChange={(e) => setField('headline', e.target.value)}
              placeholder="Job title"
            />
          </label>
          <label className="block space-y-1.5">
            <span className="eyebrow text-[10px] text-gray-1000">Domain</span>
            <select
              className={inputClass}
              value={form.domain || 'Technical'}
              onChange={(e) => setField('domain', e.target.value)}
            >
              {DOMAINS.map((d) => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>
          </label>
          <label className="block space-y-1.5">
            <span className="eyebrow text-[10px] text-gray-1000">City</span>
            <FieldInput
              value={form.contact?.location?.city || ''}
              onChange={(e) => patchLocation('city', e.target.value)}
            />
          </label>
          <label className="block space-y-1.5">
            <span className="eyebrow text-[10px] text-gray-1000">State / region</span>
            <FieldInput
              value={form.contact?.location?.state || ''}
              onChange={(e) => patchLocation('state', e.target.value)}
            />
          </label>
          <label className="block space-y-1.5 sm:col-span-2">
            <span className="eyebrow text-[10px] text-gray-1000">Email</span>
            <FieldInput
              type="email"
              value={form.contact?.email || ''}
              onChange={(e) => patchContact('email', e.target.value)}
            />
          </label>
          <label className="block space-y-1.5">
            <span className="eyebrow text-[10px] text-gray-1000">Phone</span>
            <FieldInput
              value={form.contact?.phone || ''}
              onChange={(e) => patchContact('phone', e.target.value)}
            />
          </label>
          <label className="block space-y-1.5">
            <span className="eyebrow text-[10px] text-gray-1000">LinkedIn</span>
            <FieldInput
              value={form.contact?.linkedin || ''}
              onChange={(e) => patchContact('linkedin', e.target.value)}
              placeholder="linkedin.com/in/…"
            />
          </label>
        </div>
      </DetailCard>

      <DetailCard title="Experience" icon={<Briefcase className="size-4 text-muted-foreground" />}>
        <div className="mb-4 flex flex-wrap items-end gap-3">
          <label className="block w-[5.5rem] space-y-1.5">
            <span className="eyebrow text-[10px] text-gray-1000">Years</span>
            <FieldInput
              type="number"
              min={0}
              className="tnum"
              value={form.years_experience ?? ''}
              onChange={(e) => {
                const years = e.target.value === '' ? null : Number(e.target.value);
                const months = form.experience_months ?? 0;
                setForm((prev) => ({
                  ...prev,
                  years_experience: years,
                  experience_total_months:
                    years != null ? totalMonthsFromParts(years, months) : null,
                }));
              }}
            />
          </label>
          <label className="block w-[5.5rem] space-y-1.5">
            <span className="eyebrow text-[10px] text-gray-1000">Months</span>
            <FieldInput
              type="number"
              min={0}
              max={11}
              className="tnum"
              value={form.experience_months ?? ''}
              onChange={(e) => {
                const raw = e.target.value === '' ? 0 : Number(e.target.value);
                const months = Math.max(0, Math.min(11, Number.isNaN(raw) ? 0 : raw));
                const years = form.years_experience ?? 0;
                setForm((prev) => ({
                  ...prev,
                  experience_months: months,
                  experience_total_months: totalMonthsFromParts(years, months),
                }));
              }}
            />
          </label>
          <p className="pb-2 text-sm text-muted-foreground tnum">
            {formatExperienceDuration({
              totalMonths: form.experience_total_months,
              yearsExperience: form.years_experience,
              experienceMonths: form.experience_months,
            })}
          </p>
        </div>

        <p className="eyebrow mb-3 text-[9px] text-gray-1000">Companies</p>
        <div className="space-y-4">
          {(form.experience || []).length === 0 ? (
            <p className="text-sm text-muted-foreground">No roles yet.</p>
          ) : (
            (form.experience || []).map((job, i) => (
              <div
                key={i}
                className="space-y-2 rounded-xl border border-border bg-secondary/25 p-3.5"
              >
                <div className="grid gap-2 sm:grid-cols-2">
                  <FieldInput
                    placeholder="Role title"
                    value={job.role || ''}
                    onChange={(e) => setForm((prev) => patchExperience(prev, i, { role: e.target.value }))}
                  />
                  <FieldInput
                    placeholder="Company"
                    value={job.company || ''}
                    onChange={(e) =>
                      setForm((prev) => patchExperience(prev, i, { company: e.target.value }))
                    }
                  />
                </div>
                <FieldInput
                  placeholder="Period (e.g. 2021-01 – Present)"
                  className="text-xs tnum"
                  value={periodInputValue(job)}
                  onChange={(e) =>
                    setForm((prev) =>
                      patchExperience(prev, i, { period: periodFromInput(e.target.value) }),
                    )
                  }
                />
                <label className="block space-y-1.5">
                  <span className="text-[10px] font-medium text-muted-foreground">
                    What they did (one bullet per line)
                  </span>
                  <AutoGrowTextarea
                    minRows={3}
                    className="text-sm leading-relaxed"
                    value={jobBullets(job).join('\n')}
                    onChange={(e) => setForm((prev) => setJobBulletsText(prev, i, e.target.value))}
                  />
                </label>
              </div>
            ))
          )}
        </div>

        <p className="eyebrow mb-2 mt-6 text-[9px] text-gray-1000">Education</p>
        <div className="space-y-3">
          {(form.education || []).length === 0 ? (
            <p className="text-sm text-muted-foreground">—</p>
          ) : (
            (form.education || []).map((edu, i) => (
              <div key={i} className="grid gap-2 sm:grid-cols-2">
                <FieldInput
                  placeholder="Degree & field"
                  value={edu.degree || ''}
                  onChange={(e) =>
                    setForm((prev) => patchEducation(prev, i, { degree: e.target.value }))
                  }
                />
                <FieldInput
                  placeholder="School"
                  value={edu.institution || edu.school || ''}
                  onChange={(e) =>
                    setForm((prev) => patchEducation(prev, i, { institution: e.target.value }))
                  }
                />
              </div>
            ))
          )}
        </div>
      </DetailCard>

      <DetailCard title="Projects" icon={<FolderKanban className="size-4 text-muted-foreground" />}>
        {(form.projects || []).length === 0 ? (
          <p className="text-sm text-muted-foreground">No projects on this resume.</p>
        ) : (
          <div className="space-y-3">
            {(form.projects || []).map((project, i) => (
              <div key={i} className="space-y-2 rounded-xl border border-border bg-secondary/25 p-3.5">
                <FieldInput
                  placeholder="Project name"
                  value={project.name || project.title || ''}
                  onChange={(e) =>
                    setForm((prev) => patchProject(prev, i, { name: e.target.value }))
                  }
                />
                <FieldInput
                  placeholder="Tech / stack"
                  value={project.tech || project.tech_stack || ''}
                  onChange={(e) =>
                    setForm((prev) => patchProject(prev, i, { tech: e.target.value }))
                  }
                />
                <AutoGrowTextarea
                  minRows={2}
                  placeholder="Description"
                  value={project.description || ''}
                  onChange={(e) =>
                    setForm((prev) => patchProject(prev, i, { description: e.target.value }))
                  }
                />
              </div>
            ))}
          </div>
        )}
      </DetailCard>

      <DetailCard title="Skills" icon={<Sparkles className="size-4 text-muted-foreground" />}>
        <label className="block space-y-1.5">
          <span className="eyebrow text-[10px] text-gray-1000">Skills (comma or newline separated)</span>
          <textarea
            rows={3}
            value={skillsDraft}
            onChange={(e) => setSkillsDraft(e.target.value)}
            onBlur={commitSkills}
            placeholder="e.g. Payments, API products, Roadmapping"
            className="w-full resize-y rounded-lg border border-input bg-background px-3 py-2 text-sm leading-relaxed text-foreground focus-ring"
          />
          <p className="text-[10px] text-muted-foreground">Tab out of the field to apply chips for matching.</p>
        </label>
        <div className="mt-3 flex flex-wrap gap-1.5">
          {skillChips.map((skill) => (
            <span
              key={skill}
              className="inline-flex items-center rounded-md border border-border bg-secondary px-2 py-0.5 text-xs text-foreground"
            >
              {skill}
            </span>
          ))}
        </div>
      </DetailCard>
    </div>
  );
}