import React, { useMemo, useState } from 'react';
import { Pencil, Plus, X } from 'lucide-react';
import { Button, FieldInput, cn } from './ui';

const KINDS = [
  { id: 'req', field: 'embeddable_requirements', label: 'Requirement', editLabel: 'Requirement (rules out)', badge: 'REQUIREMENT', tone: 'req' },
  { id: 'green', field: 'green_flags', label: 'Green flag', editLabel: 'Green flag (raises score)', badge: 'GREEN', tone: 'green' },
  { id: 'red', field: 'red_flags', label: 'Red flag', editLabel: 'Red flag (lowers score)', badge: 'RED', tone: 'red' },
  { id: 'confirm', field: 'confirm_flags', label: 'Confirm', editLabel: 'Confirm (with candidate)', badge: 'CONFIRM', tone: 'confirm' },
];

const DISPLAY_KINDS = KINDS.filter((k) => k.id !== 'confirm');

const BADGE_CLASS = {
  req: 'bg-foreground text-primary-foreground',
  green: 'bg-success/15 text-success border border-success/35',
  red: 'bg-destructive/15 text-destructive border border-destructive/35',
  confirm: 'bg-secondary text-muted-foreground border border-border',
};

const CARD_RING = {
  req: 'border-border',
  green: 'border-success/25',
  red: 'border-destructive/25',
  confirm: 'border-border',
};

function rowKey(kindId, index) {
  return `${kindId}:${index}`;
}

function flatItems(form) {
  const rows = [];
  for (const kind of KINDS) {
    const list = form[kind.field] || [];
    list.forEach((text, index) => {
      rows.push({ kindId: kind.id, index, text: text ?? '', kind });
    });
  }
  return rows;
}

export default function RoleCriterionBoard({ form, setField, patchFields, filter = 'all' }) {
  const [editingKey, setEditingKey] = useState(null);
  const [draft, setDraft] = useState({ text: '', kindId: 'req' });

  const rows = useMemo(() => flatItems(form), [form]);
  const visible = useMemo(() => {
    const base = filter === 'all' ? rows : rows.filter((r) => r.kindId === filter);
    return base.filter(({ kindId, index, text }) => {
      const key = rowKey(kindId, index);
      return String(text || '').trim() || editingKey === key;
    });
  }, [rows, filter, editingKey]);

  const updateAt = (kindId, index, value) => {
    const field = KINDS.find((k) => k.id === kindId).field;
    const list = [...(form[field] || [])];
    list[index] = value;
    setField(field, list);
  };

  const removeAt = (kindId, index) => {
    const field = KINDS.find((k) => k.id === kindId).field;
    const list = (form[field] || []).filter((_, i) => i !== index);
    setField(field, list);
    if (editingKey === rowKey(kindId, index)) setEditingKey(null);
  };

  const setKindAt = (fromKindId, index, toKindId) => {
    if (fromKindId === toKindId) return;
    const from = KINDS.find((k) => k.id === fromKindId);
    const to = KINDS.find((k) => k.id === toKindId);
    const fromList = [...(form[from.field] || [])];
    const text = fromList[index];
    if (text === undefined) return;
    if (!String(text || '').trim()) return;
    fromList.splice(index, 1);
    const toList = [...(form[to.field] || []), text];
    if (patchFields) {
      patchFields({ [from.field]: fromList, [to.field]: toList });
    } else {
      setField(from.field, fromList);
      setField(to.field, toList);
    }
  };

  const addOfKind = (kindId) => {
    const field = KINDS.find((k) => k.id === kindId).field;
    const next = [...(form[field] || []), ''];
    setField(field, next);
    const newIndex = next.length - 1;
    const key = rowKey(kindId, newIndex);
    setEditingKey(key);
    setDraft({ text: '', kindId });
  };

  const startEdit = (kindId, index, text) => {
    setEditingKey(rowKey(kindId, index));
    setDraft({ text, kindId });
  };

  const cancelEdit = (kindId, index) => {
    const field = KINDS.find((k) => k.id === kindId).field;
    const persisted = (form[field] || [])[index];
    if (!String(persisted ?? '').trim()) {
      removeAt(kindId, index);
    }
    setEditingKey(null);
  };

  const saveEdit = (kindId, index) => {
    const trimmed = draft.text.trim();
    if (!trimmed) {
      removeAt(kindId, index);
      setEditingKey(null);
      return;
    }
    if (draft.kindId !== kindId) {
      const from = KINDS.find((k) => k.id === kindId);
      const to = KINDS.find((k) => k.id === draft.kindId);
      const fromList = [...(form[from.field] || [])];
      fromList.splice(index, 1);
      const toList = [...(form[to.field] || []), trimmed];
      if (patchFields) {
        patchFields({ [from.field]: fromList, [to.field]: toList });
      } else {
        setField(from.field, fromList);
        setField(to.field, toList);
      }
    } else {
      updateAt(kindId, index, trimmed);
    }
    setEditingKey(null);
  };

  const defaultAddKind = filter === 'all' || filter === 'confirm' ? 'req' : filter;

  return (
    <div className="space-y-3">
      {visible.length === 0 ? (
        <div className="rounded-xl border border-dashed border-border bg-secondary/20 px-4 py-10 text-center">
          <p className="text-sm text-muted-foreground">Nothing in this view yet.</p>
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="mt-3"
            icon={<Plus className="size-3.5" />}
            onClick={() => addOfKind(defaultAddKind)}
          >
            Add manually
          </Button>
        </div>
      ) : (
        visible.map(({ kindId, index, text, kind }) => {
          const key = rowKey(kindId, index);
          const isEditing = editingKey === key;

          if (isEditing) {
            return (
              <article
                key={key}
                className="rounded-xl border border-border bg-secondary/30 px-5 py-5 shadow-sm"
              >
                <p className="eyebrow mb-3 text-[10px] text-gray-1000">Edit criteria directly</p>
                <EditKindPicker kindId={draft.kindId} onChange={(id) => setDraft((d) => ({ ...d, kindId: id }))} />
                <FieldInput
                  className="mt-3 min-h-12 rounded-2xl text-base leading-relaxed"
                  value={draft.text}
                  onChange={(e) => setDraft((d) => ({ ...d, text: e.target.value }))}
                  placeholder="Criterion text…"
                  autoFocus
                />
                <div className="mt-4 flex flex-wrap items-center justify-end gap-2">
                  <Button type="button" variant="ghost" size="sm" onClick={() => cancelEdit(kindId, index)}>
                    Cancel
                  </Button>
                  <Button type="button" variant="primary" size="sm" onClick={() => saveEdit(kindId, index)}>
                    Save
                  </Button>
                </div>
              </article>
            );
          }

          return (
            <article
              key={key}
              className={cn('relative rounded-xl border bg-card px-5 py-5 pr-14 shadow-sm', CARD_RING[kind.tone])}
            >
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="absolute right-3 top-3 h-9 w-9 border-destructive/45 bg-destructive/15 p-0 text-destructive hover:border-destructive/60 hover:bg-destructive/25 hover:text-destructive"
                aria-label="Remove criterion"
                onClick={() => removeAt(kindId, index)}
              >
                <X className="size-4" strokeWidth={2.25} />
              </Button>

              <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between lg:gap-6 lg:pr-2">
                <div className="min-w-0 flex-1 space-y-3">
                  <span
                    className={cn(
                      'eyebrow inline-flex rounded-md px-2 py-0.5 text-[9px] font-semibold tracking-wide',
                      BADGE_CLASS[kind.tone],
                    )}
                  >
                    {kind.badge}
                  </span>
                  <p className="whitespace-normal text-base font-medium leading-relaxed text-foreground">{text}</p>
                </div>

                <div className="flex shrink-0 flex-col items-stretch gap-3 sm:flex-row sm:items-center">
                  {kindId === 'confirm' ? (
                    <span className="text-[10px] text-muted-foreground sm:min-w-[11rem]">Use Edit to change type</span>
                  ) : (
                    <DisplayKindSegment kindId={kindId} onChange={(next) => setKindAt(kindId, index, next)} />
                  )}
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    className="text-muted-foreground"
                    icon={<Pencil className="size-3.5" />}
                    onClick={() => startEdit(kindId, index, text)}
                  >
                    Edit
                  </Button>
                </div>
              </div>
            </article>
          );
        })
      )}

      {visible.length > 0 && (
        <Button
          type="button"
          variant="outline"
          size="sm"
          icon={<Plus className="size-3.5" />}
          onClick={() => addOfKind(defaultAddKind)}
        >
          Add manually
        </Button>
      )}
    </div>
  );
}

function kindPillClass(tone, active, compact) {
  const base = cn(
    'font-medium transition-all',
    compact ? 'rounded-md px-2.5 py-1.5 text-[10px]' : 'rounded-lg px-3 py-2 text-[11px]',
  );
  if (!active) {
    return cn(base, 'text-muted-foreground hover:bg-secondary/60 hover:text-foreground');
  }
  if (tone === 'green') {
    return cn(base, 'bg-card text-success shadow-sm ring-1 ring-success/30');
  }
  if (tone === 'red') {
    return cn(base, 'bg-card text-destructive shadow-sm ring-1 ring-destructive/30');
  }
  if (tone === 'req') {
    return cn(base, 'bg-card text-foreground shadow-sm ring-1 ring-border');
  }
  return cn(base, 'bg-card text-foreground shadow-sm');
}

function DisplayKindSegment({ kindId, onChange }) {
  return (
    <div className="inline-flex max-w-full flex-wrap items-center gap-0.5 rounded-xl border border-border bg-secondary/40 p-1">
      {DISPLAY_KINDS.map((k) => (
        <button
          key={k.id}
          type="button"
          onClick={() => onChange(k.id)}
          className={kindPillClass(k.tone, kindId === k.id, true)}
        >
          {k.label}
        </button>
      ))}
    </div>
  );
}

function EditKindPicker({ kindId, onChange }) {
  return (
    <div className="flex flex-wrap gap-1 rounded-xl border border-border bg-secondary/40 p-1">
      {KINDS.map((k) => (
        <button
          key={k.id}
          type="button"
          onClick={() => onChange(k.id)}
          className={cn(
            kindPillClass(k.tone, kindId === k.id, false),
            'text-left',
            kindId === k.id && k.tone === 'req' && 'bg-foreground text-primary-foreground ring-0',
          )}
        >
          {k.editLabel}
        </button>
      ))}
    </div>
  );
}