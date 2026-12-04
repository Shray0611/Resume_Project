import React from 'react';
import { Link } from 'react-router-dom';
import { ChevronDown, Pencil } from 'lucide-react';
import { isRoleOpen, jdCode, roleId as roleCode, roleStatusLabel, roleVersion } from '../../utils/roleHelpers';
import { Button, cn } from '../ui';

export default function RoleDetailHeader({
  job,
  versions = [],
  onNavigateJd,
  statusOpen,
  onStatusOpenChange,
  onToggleStatus,
  jdMenuOpen,
  onJdMenuOpenChange,
  onRoleSetup,
  showMatchLink = true,
}) {
  if (!job) return null;

  const open = isRoleOpen(job);
  const v = roleVersion(job);
  const domain = job.domain || 'Technical';
  const category = job.jobCategory || 'Product';

  return (
    <header className="flex flex-wrap items-start justify-between gap-4">
      <div className="min-w-0 space-y-2">
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="title-type text-2xl font-semibold tracking-tight text-foreground sm:text-[1.65rem]">
            {job.title}
          </h1>
        </div>
        <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-muted-foreground">
          <span className="font-semibold text-foreground">{job.company}</span>
          <span className="rounded-md border border-border bg-secondary px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-foreground">
            {(job.companyType || 'Client').toUpperCase()}
          </span>
          <span className="text-border">·</span>
          <span>
            {category} · {domain}
          </span>
          <span className="font-mono text-[10px] text-gray-1000 tnum">
            {roleCode(job)} · {jdCode(job)}
          </span>
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <div className="relative">
          <Button variant="outline" size="sm" onClick={() => onStatusOpenChange((o) => !o)}>
            {roleStatusLabel(job)}
            <ChevronDown className="size-3.5" />
          </Button>
          {statusOpen ? (
            <div className="absolute right-0 z-20 mt-1 min-w-[8rem] rounded-xl border border-border bg-card p-1 shadow-lg">
              <button
                type="button"
                className="block w-full rounded-lg px-3 py-2 text-left text-xs hover:bg-secondary"
                onClick={onToggleStatus}
              >
                Mark {open ? 'closed' : 'open'}
              </button>
            </div>
          ) : null}
        </div>

        <div className="relative">
          <Button variant="outline" size="sm" onClick={() => onJdMenuOpenChange((o) => !o)}>
            JD v{v}
            <ChevronDown className="size-3.5" />
          </Button>
          {jdMenuOpen && versions.length > 0 ? (
            <div className="absolute right-0 z-20 mt-1 max-h-60 min-w-[10rem] overflow-y-auto rounded-xl border border-border bg-card p-1 shadow-lg">
              {versions.map((row) => (
                <button
                  key={row.id}
                  type="button"
                  className={cn(
                    'block w-full rounded-lg px-3 py-2 text-left text-xs hover:bg-secondary',
                    row.id === job.id && 'bg-secondary font-medium',
                  )}
                  onClick={() => {
                    onJdMenuOpenChange(false);
                    if (row.id !== job.id) onNavigateJd(row.id);
                  }}
                >
                  JD v{roleVersion(row)} {row.id === job.id ? '(current)' : ''}
                </button>
              ))}
            </div>
          ) : null}
        </div>

        {showMatchLink ? (
          <Link
            to={`/roles/${job.id}/matches`}
            className="inline-flex h-8 items-center rounded-2xl border border-border bg-card px-3 text-xs font-medium text-foreground hover:bg-secondary"
          >
            Match candidates
          </Link>
        ) : null}

        <Button variant="outline" size="sm" icon={<Pencil className="size-3.5" />} onClick={onRoleSetup}>
          Role setup
        </Button>
      </div>
    </header>
  );
}