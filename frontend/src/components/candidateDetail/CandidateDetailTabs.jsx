import React from 'react';
import { FileText, Sparkles, Users } from 'lucide-react';
import { cn } from '../ui';

const TABS = [
  { id: 'matches', label: 'Matches', icon: Sparkles, countKey: 'matchCount' },
  { id: 'shortlist', label: 'Shortlist', icon: Users, countKey: 'shortlistCount' },
  { id: 'profile', label: 'Profile', icon: FileText },
];

export default function CandidateDetailTabs({ active, onChange, matchCount, shortlistCount }) {
  const counts = { matchCount, shortlistCount };
  return (
    <nav
      className="inline-flex flex-wrap items-center gap-1 rounded-2xl border border-border bg-gray-100 p-1"
      aria-label="Candidate sections"
    >
      {TABS.map((tab) => {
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
            {tab.countKey ? (
              <span className="font-mono text-[10px] text-muted-foreground tnum">
                {count == null ? '—' : count}
              </span>
            ) : null}
          </button>
        );
      })}
    </nav>
  );
}