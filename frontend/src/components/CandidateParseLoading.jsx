import React, { useEffect, useState } from 'react';
import { Check, Loader2 } from 'lucide-react';
import { cn } from './ui';

const PARSE_STEPS = [
  'Reading the resume',
  'Extracting basics & experience',
  'Normalizing skills & domain',
  'Preparing review',
];

const SAVE_STEPS = [
  'Saving candidate profile',
  'Chunking resume sections',
  'Generating embeddings',
  'Opening candidate',
];

const MATCH_STEPS = [
  'Loading role & scoring versions',
  'Ranking candidates by vector fit',
  'Applying similarity bar',
  'Saving matches',
];

const PROFILE_STEPS = ['Fetching resume version', 'Building profile preview'];

export default function CandidateParseLoading({
  variant = 'fullscreen',
  mode = 'parse',
  title,
}) {
  const steps =
    mode === 'save'
      ? SAVE_STEPS
      : mode === 'match'
        ? MATCH_STEPS
        : mode === 'profile'
          ? PROFILE_STEPS
          : PARSE_STEPS;
  const defaultTitle =
    mode === 'save'
      ? 'Creating candidate'
      : mode === 'match'
        ? 'Finding matches for this role'
        : mode === 'profile'
          ? 'Loading candidate profile'
          : variant === 'panel'
            ? 'Extracting candidate details'
            : 'Setting up candidate from your resume';
  const heading = title || defaultTitle;

  const [active, setActive] = useState(0);
  const [progress, setProgress] = useState(8);

  useEffect(() => {
    setActive(0);
    setProgress(8);
    const stepTimers = steps.map((_, i) => window.setTimeout(() => setActive(i), i * 1100));
    const progressTimer = window.setInterval(() => {
      setProgress((p) => (p >= 92 ? p : p + 4));
    }, 320);
    return () => {
      stepTimers.forEach((t) => window.clearTimeout(t));
      window.clearInterval(progressTimer);
    };
  }, [mode, steps.length]);

  const body = (
    <div className={cn('mx-auto w-full max-w-lg space-y-8', variant === 'panel' && 'py-4')}>
      <div className="space-y-4">
        <div className="h-1 w-full overflow-hidden rounded-full bg-secondary">
          <div
            className="h-full rounded-full bg-gradient-to-r from-orange-400 via-foreground to-sky-400 transition-[width] duration-500 ease-out"
            style={{ width: `${progress}%` }}
          />
        </div>
        <h2 className="title-type text-center text-lg font-semibold tracking-tight text-foreground sm:text-xl">
          {heading}
        </h2>
      </div>

      <ul className="space-y-4">
        {steps.map((label, i) => {
          const done = i < active;
          const current = i === active;
          return (
            <li
              key={label}
              className={cn(
                'flex items-center gap-3 text-sm transition-colors',
                done || current ? 'text-foreground' : 'text-muted-foreground',
              )}
            >
              <span
                className={cn(
                  'flex size-7 shrink-0 items-center justify-center rounded-full border',
                  done
                    ? 'border-foreground/80 bg-foreground text-primary-foreground'
                    : current
                      ? 'border-border bg-card'
                      : 'border-border/60 bg-transparent',
                )}
              >
                {done ? (
                  <Check className="size-3.5" strokeWidth={2.5} />
                ) : current ? (
                  <Loader2 className="size-3.5 animate-spin text-muted-foreground" />
                ) : null}
              </span>
              <span className={cn(current && 'font-medium')}>{label}</span>
            </li>
          );
        })}
      </ul>

      <p className="text-center text-xs text-muted-foreground">
        You can keep working. We&apos;ll let you know when it&apos;s ready.
      </p>
    </div>
  );

  if (variant === 'panel') {
    return (
      <div className="flex min-h-[min(100%,420px)] items-center justify-center rounded-2xl border border-border bg-card/80 px-6 py-10 sm:px-8">
        {body}
      </div>
    );
  }

  return (
    <section className="flex min-h-[min(70vh,640px)] flex-col items-center justify-center rounded-2xl border border-border bg-gray-100 p-1">
      <div className="w-full rounded-xl border border-border bg-card px-6 py-12 sm:px-10">{body}</div>
    </section>
  );
}