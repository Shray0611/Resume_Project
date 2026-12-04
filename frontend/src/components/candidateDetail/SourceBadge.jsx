import React from 'react';

export function SourceBadge({ label = 'Resume' }) {
  return (
    <span className="ml-2 inline-flex h-5 items-center rounded border border-border bg-secondary px-1.5 text-[9px] font-semibold uppercase tracking-wider text-muted-foreground">
      {label}
    </span>
  );
}