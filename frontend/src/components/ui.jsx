import React from 'react';

export function cn(...parts) {
  return parts.filter(Boolean).join(' ');
}

export function Button({ variant = 'outline', size = 'default', className, children, icon, ...props }) {
  const base =
    'inline-flex items-center justify-center gap-2 rounded-2xl border text-sm btn-type transition-colors disabled:opacity-40 disabled:pointer-events-none';
  const sizes = {
    default: 'h-9 px-4',
    sm: 'h-8 px-3 text-xs',
    icon: 'size-8 p-0',
  };
  const variants = {
    primary: 'border-transparent bg-primary text-primary-foreground hover:opacity-90',
    outline: 'border-border bg-card text-foreground hover:bg-secondary',
    ghost: 'border-transparent bg-transparent text-muted-foreground hover:bg-secondary hover:text-foreground',
    destructive: 'border-destructive/40 bg-destructive/15 text-destructive hover:bg-destructive/25',
  };
  return (
    <button type="button" className={cn(base, sizes[size] || sizes.default, variants[variant], className)} {...props}>
      {icon}
      {children}
    </button>
  );
}

export function PageHeader({ title, meta, actions }) {
  return (
    <header className="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h1 className="text-2xl title-type text-foreground">{title}</h1>
        {meta && <p className="mt-1 text-sm text-muted-foreground tnum">{meta}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  );
}

export function ScrollPage({ children, className, scroll = true }) {
  return (
    <div
      className={cn(
        'mx-auto flex h-full w-full max-w-[1440px] flex-col gap-3 px-4 pt-3.5 sm:px-6',
        scroll ? 'no-scrollbar overflow-y-auto pb-6' : 'min-h-0 overflow-hidden pb-0',
        className,
      )}
    >
      {children}
    </div>
  );
}

export function Banner({ variant = 'error', children }) {
  const tone = {
    error: 'border-destructive/30 bg-destructive/10 text-foreground',
    success: 'border-success/30 bg-success/10 text-foreground',
    warning: 'border-warning/40 bg-warning/10 text-foreground',
  }[variant];
  return <div className={cn('rounded-xl border px-3.5 py-2.5 text-sm', tone)}>{children}</div>;
}

export function FieldInput({ className, ...props }) {
  return (
    <input
      className={cn(
        'w-full rounded-lg border border-input bg-background px-3 py-2 text-sm text-foreground focus-ring',
        className,
      )}
      {...props}
    />
  );
}

export function FieldTextarea({ className, ...props }) {
  return (
    <textarea
      className={cn(
        'w-full rounded-lg border border-input bg-background px-3 py-2 text-sm text-foreground focus-ring',
        className,
      )}
      {...props}
    />
  );
}

/** Grows vertically with content; use for long narrative fields. */
export function AutoGrowTextarea({ className, value, minRows = 4, onChange, ...props }) {
  const ref = React.useRef(null);

  const syncHeight = React.useCallback(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.max(el.scrollHeight, minRows * 24)}px`;
  }, [minRows]);

  React.useLayoutEffect(() => {
    syncHeight();
  }, [value, syncHeight]);

  return (
    <textarea
      ref={ref}
      rows={minRows}
      value={value}
      onChange={(e) => {
        onChange?.(e);
        syncHeight();
      }}
      className={cn(
        'w-full resize-y overflow-hidden rounded-lg border border-input bg-background px-3 py-2 text-sm leading-relaxed text-foreground focus-ring',
        className,
      )}
      {...props}
    />
  );
}