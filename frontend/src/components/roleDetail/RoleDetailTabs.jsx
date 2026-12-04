import React from 'react';
import { FileText, Sparkles, Users } from 'lucide-react';
import { cn } from '../ui';

const TAB_META = [
  { id: 'matches', label: 'Matches', icon: Sparkles, countKey: 'matchCount' },
  { id: 'shortlist', label: 'Shortlist', icon: Users, countKey: 'shortlistCount' },
  { id: 'details', label: 'Details', icon: FileText },
];

function formatCount(value) {
  if (value === null || value === undefined) return '—';
  return String(value);
}

export default function RoleDetailTabs({ active, onChange, matchCount, shortlistCount }) {
  const counts = { matchCount, shortlistCount };

  return (
    <nav
      className="inline-flex flex-wrap items-center gap-1 rounded-2xl border border-border bg-gray-100 p-1"
      aria-label="Role sections"
    >
      {TAB_META.map((tab) => {
        const Icon = tab.icon;
        const isActive = active === tab.id;
        const count = tab.countKey ? counts[tab.countKey] : null;
        return (
          <button
            key={tab.id}
            type="button"
            onClick={() => onChange(tab.id)}
            className={cn(
              'inline-flex h-9 items-center gap-1.5 rounded-xl px-3.5 text-xs font-medium transition-colors',
              isActive
                ? 'border border-border bg-card text-foreground shadow-sm'
                : 'border border-transparent text-muted-foreground hover:text-foreground',
            )}
          >
            <Icon className="size-3.5 shrink-0" />
            {tab.label}
            {tab.countKey != null && (
              <span className="font-mono text-[10px] text-muted-foreground tnum">{formatCount(count)}</span>
            )}
          </button>
        );
      })}
    </nav>
  );
}