import React from 'react';
import { Eye } from 'lucide-react';
import { cn } from '../ui';

/** Vertical rules between columns on header and body rows */
const rowDividers =
  '[&>th]:border-r [&>th]:border-border [&>th:last-child]:border-r-0 [&>td]:border-r [&>td]:border-border [&>td:last-child]:border-r-0';

export function LibraryTableSection({ children, footer }) {
  return (
    <section className="flex min-h-0 flex-1 flex-col overflow-hidden rounded-xl border border-border bg-gray-100">
      <div className="min-h-0 flex-1 overflow-auto">{children}</div>
      {footer}
    </section>
  );
}

export function LibraryTable({ children }) {
  return (
    <table className="w-full border-collapse border-spacing-0 text-left text-sm [&_tbody_tr_td]:border-border">
      {children}
    </table>
  );
}

export function LibraryThead({ children }) {
  return (
    <thead className="sticky top-0 z-10 border-b border-border bg-gray-100">
      <tr
        className={cn(
          rowDividers,
          'text-[10px] font-semibold uppercase tracking-[0.06em] text-gray-1000',
          '[&>th]:px-4 [&>th]:py-3 [&>th]:text-left [&>th:first-child]:pl-5',
        )}
      >
        {children}
      </tr>
    </thead>
  );
}

export function LibraryRow({ onClick, scoring, className, children }) {
  return (
    <tr
      onClick={onClick}
      className={cn(
        rowDividers,
        'border-b border-border last:border-b-0',
        onClick && 'cursor-pointer',
        'transition-colors hover:bg-gray-200/80',
        scoring && 'bg-primary/[0.05]',
        className,
      )}
    >
      {children}
    </tr>
  );
}

export function IdCol({ children }) {
  return (
    <td className="whitespace-nowrap px-3 py-3 align-middle font-mono text-[11px] text-foreground tnum sm:px-4">
      {children}
    </td>
  );
}

export function TextCol({ children, className, muted }) {
  return (
    <td
      className={cn(
        'px-3 py-3 align-middle sm:px-4',
        muted ? 'text-muted-foreground' : 'text-foreground',
        className,
      )}
    >
      {children}
    </td>
  );
}

export function ScoringSelect({ value, disabled, onChange, ariaLabel, children }) {
  return (
    <select
      className="h-8 w-full min-w-[7.5rem] max-w-[9.5rem] rounded-lg border border-border bg-gray-300/80 px-2 font-mono text-[11px] text-foreground tnum focus-ring"
      value={value || ''}
      disabled={disabled}
      aria-label={ariaLabel}
      onClick={(e) => e.stopPropagation()}
      onChange={(e) => onChange(e.target.value)}
    >
      {children}
    </select>
  );
}

export function OpenActionCell({ onOpen }) {
  return (
    <td className="w-16 px-3 py-3 text-right align-middle sm:px-4" onClick={(e) => e.stopPropagation()}>
      <button
        type="button"
        onClick={onOpen}
        className="inline-flex size-9 items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-gray-300 hover:text-foreground"
        aria-label="Open"
      >
        <Eye className="size-4" />
      </button>
    </td>
  );
}

/** Left circle — delete entire candidate / role (profile) */
export function RowDeleteCell({ onDelete, disabled, label = 'Delete profile' }) {
  return (
    <td className="w-11 pl-4 pr-0 py-3 align-middle" onClick={(e) => e.stopPropagation()}>
      <button
        type="button"
        disabled={disabled}
        title={label}
        aria-label={label}
        onClick={onDelete}
        className={cn(
          'block size-4 rounded-full border border-gray-700 transition-colors',
          'hover:border-destructive hover:bg-destructive/25 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-destructive/40',
          disabled && 'opacity-40',
        )}
      />
    </td>
  );
}

export function Cell({ children, className, ...props }) {
  return (
    <td className={cn('px-4 py-4 align-top', className)} {...props}>
      {children}
    </td>
  );
}

export function TitleBlock({ title, badge, meta, live = true }) {
  return (
    <div className="min-w-0 max-w-md">
      <div className="flex flex-wrap items-center gap-2">
        {live ? <span className="size-2 shrink-0 rounded-full bg-success" title="Active" /> : null}
        <span className="truncate text-[15px] font-semibold leading-tight text-foreground">{title || '—'}</span>
        {badge ? (
          <span className="shrink-0 rounded-md border border-gray-600 bg-gray-300 px-2 py-0.5 text-[10px] font-medium text-gray-1100">
            {badge}
          </span>
        ) : null}
      </div>
      {meta ? <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">{meta}</p> : null}
    </div>
  );
}

export function EntityBlock({ title, tag, tagDashed, sub }) {
  return (
    <div className="min-w-0 max-w-xs">
      <div className="flex flex-wrap items-center gap-2">
        <span className="truncate text-sm font-semibold text-foreground">{title || '—'}</span>
        {tag ? (
          <span
            className={cn(
              'shrink-0 rounded px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-wider text-gray-1100',
              tagDashed ? 'border border-dashed border-gray-700' : 'border border-gray-600',
            )}
          >
            {tag}
          </span>
        ) : null}
      </div>
      {sub ? <p className="mt-1 text-xs text-muted-foreground">{sub}</p> : null}
    </div>
  );
}

export function MetaChip({ icon: Icon, children, className }) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-lg border border-border bg-gray-300 px-2.5 py-1 text-xs text-gray-1100',
        className,
      )}
    >
      {Icon ? <Icon className="size-3.5 shrink-0 opacity-70" /> : null}
      {children}
    </span>
  );
}

export function ScoringChipSelect({ value, disabled, onChange, ariaLabel, children }) {
  return (
    <div className="inline-flex max-w-full items-center rounded-lg border border-border bg-gray-300 px-1 py-0.5">
      <select
        className="max-w-[8.5rem] cursor-pointer border-0 bg-transparent py-1 pl-2 pr-6 font-mono text-[11px] text-foreground tnum focus:outline-none focus:ring-0 disabled:opacity-50"
        value={value || ''}
        disabled={disabled}
        aria-label={ariaLabel}
        onClick={(e) => e.stopPropagation()}
        onChange={(e) => onChange(e.target.value)}
      >
        {children}
      </select>
    </div>
  );
}

export function UpdateBlock({ primary, secondary }) {
  return (
    <div className="min-w-0 max-w-[220px]">
      <p className="text-sm leading-snug text-foreground">{primary}</p>
      {secondary ? <p className="mt-1 text-xs text-muted-foreground">{secondary}</p> : null}
    </div>
  );
}

export function LibraryTableFooter({ children }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border px-5 py-2.5 text-xs text-muted-foreground">
      {children}
    </div>
  );
}
