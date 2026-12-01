import React from 'react';
import { Plus, Trash2 } from 'lucide-react';
import { Button, FieldInput, cn } from './ui';

const LABEL_TONES = {
  req: 'text-foreground border-l-4 border-primary pl-2',
  green: 'text-success border-l-4 border-success pl-2',
  red: 'text-destructive border-l-4 border-destructive pl-2',
  confirm: 'text-muted-foreground border-l-4 border-border pl-2',
  default: 'text-foreground',
};

export default function RequirementListEditor({
  label,
  labelTone = 'default',
  description,
  items = [],
  onChange,
  placeholder = 'Requirement text…',
  tone = 'default',
}) {
  const list = Array.isArray(items) ? items : [];

  const updateItem = (index, value) => {
    onChange(list.map((line, i) => (i === index ? value : line)));
  };

  const removeItem = (index) => {
    onChange(list.filter((_, i) => i !== index));
  };

  const addItem = () => {
    onChange([...list, '']);
  };

  const toneBorder = {
    default: 'border-border',
    green: 'border-success/30',
    red: 'border-destructive/30',
    confirm: 'border-border',
  }[tone];

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <p className={cn('text-xs font-semibold', LABEL_TONES[labelTone] || LABEL_TONES.default)}>{label}</p>
          {description && <p className="text-[11px] text-muted-foreground">{description}</p>}
        </div>
        <span className="font-mono text-[10px] text-muted-foreground tnum">{list.length}</span>
      </div>
      <div className={cn('space-y-1.5 rounded-xl border bg-secondary/20 p-2', toneBorder)}>
        {list.length === 0 ? (
          <p className="px-1 py-2 text-xs text-muted-foreground">None parsed. Add one below.</p>
        ) : (
          list.map((text, index) => (
            <div
              key={`${label}-${index}`}
              className="group flex items-start gap-1.5 rounded-lg border border-border bg-card p-1.5"
            >
              <FieldInput
                className="min-h-8 flex-1 border-0 bg-transparent py-1.5 text-sm shadow-none focus-visible:ring-0"
                value={text}
                onChange={(e) => updateItem(index, e.target.value)}
                placeholder={placeholder}
              />
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="shrink-0 text-muted-foreground hover:text-destructive"
                aria-label="Remove"
                onClick={() => removeItem(index)}
              >
                <Trash2 className="size-3.5" />
              </Button>
            </div>
          ))
        )}
      </div>
      <Button type="button" variant="outline" size="sm" icon={<Plus className="size-3.5" />} onClick={addItem}>
        Add line
      </Button>
    </div>
  );
}