import React from 'react';
import { cn } from '../ui';

export function DetailCard({ title, icon, badge, action, children, className }) {
  return (
    <section className={cn('h-auto min-h-0 rounded-2xl border border-border bg-gray-100 p-1', className)}>
      <div className="h-auto overflow-visible rounded-xl border border-border bg-card">
        {(title || action) && (
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border px-5 py-3.5">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-foreground">
              {icon}
              {title}
              {badge}
            </h2>
            {action}
          </div>
        )}
        <div className="overflow-visible px-5 py-4">{children}</div>
      </div>
    </section>
  );
}

export function DetailField({ label, children, className }) {
  return (
    <div className={cn('space-y-1', className)}>
      <p className="eyebrow text-[9px] text-gray-1000">{label}</p>
      <div className="text-sm text-foreground">{children}</div>
    </div>
  );
}