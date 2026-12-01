import React from 'react';
import { placeLabel } from '../utils/formatProfile';
import { Button, FieldInput, FieldTextarea } from './ui';

export default function RoleReviewForm({ form, setField, onSave, saving, saveLabel }) {
  const fields = [
    ['title', 'Title'],
    ['company', 'Company'],
    ['location', 'Location'],
    ['workLocation', 'Work mode'],
    ['jobCategory', 'Category'],
    ['domain', 'Domain'],
    ['employmentType', 'Employment type'],
    ['yoe', 'Years (as written)'],
  ];

  return (
    <div className="rounded-2xl border border-border bg-gray-100 p-1">
      <div className="space-y-4 rounded-xl border border-border bg-card p-5">
        <h2 className="text-sm font-semibold text-foreground">Review role</h2>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {fields.map(([key, label]) => (
            <label key={key} className="eyebrow text-[10px] text-gray-1000">
              {label}
              <FieldInput
                className="mt-1.5 font-sans normal-case tracking-normal"
                value={key === 'location' ? placeLabel(form[key]) : (form[key] || '')}
                onChange={(e) => setField(key, e.target.value)}
              />
            </label>
          ))}
        </div>
        <label className="eyebrow block text-[10px] text-gray-1000">
          Requirements (one per line)
          <FieldTextarea
            className="mt-1.5 font-sans normal-case tracking-normal"
            rows={6}
            value={form.embeddable_requirements_text || ''}
            onChange={(e) => setField('embeddable_requirements_text', e.target.value)}
          />
        </label>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {[
            ['green_text', 'Green flags'],
            ['confirm_text', 'Confirm with candidate'],
            ['red_text', 'Red flags'],
          ].map(([key, label]) => (
            <label key={key} className="eyebrow text-[10px] text-gray-1000">
              {label}
              <FieldTextarea
                className="mt-1.5 font-sans normal-case tracking-normal"
                rows={4}
                value={form[key] || ''}
                onChange={(e) => setField(key, e.target.value)}
              />
            </label>
          ))}
        </div>
        {onSave && (
          <Button variant="primary" onClick={onSave} disabled={saving}>
            {saving ? 'Saving…' : saveLabel || 'Save role'}
          </Button>
        )}
      </div>
    </div>
  );
}