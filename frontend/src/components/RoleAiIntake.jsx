import React, { useRef } from 'react';
import { ArrowRight, Sparkles, Upload } from 'lucide-react';
import { Button, cn } from './ui';

import { EXAMPLE_JD_RAW } from '../utils/jdSource';

export const EXAMPLE_ROLE_INTAKE = EXAMPLE_JD_RAW;

export default function RoleAiIntake({
  value,
  onChange,
  onSubmit,
  onUploadFile,
  onManualSetup,
  busy = false,
}) {
  const fileRef = useRef(null);

  const pasteExample = () => onChange(EXAMPLE_ROLE_INTAKE);

  return (
    <section className="mx-auto flex w-full max-w-[920px] flex-col gap-8 py-6 sm:py-10">
      <header className="flex flex-col items-center gap-4 text-center">
        <span className="flex size-14 items-center justify-center rounded-full border border-violet-500/25 bg-violet-500/10 shadow-[0_0_40px_-8px_rgba(139,92,246,0.55)]">
          <Sparkles className="size-7 text-violet-400" strokeWidth={1.75} />
        </span>
        <div className="max-w-2xl space-y-2">
          <h1 className="title-type text-2xl font-semibold tracking-tight text-foreground sm:text-[1.65rem]">
            Paste all role data — AI sets up the rest
          </h1>
          <p className="text-sm leading-relaxed text-muted-foreground sm:text-[15px]">
            Copy-paste the job description, company details, hiring contact, compensation, or client intake notes in one
            box — or upload a JD file. AI structures the role and prepares your candidate shortlist.
          </p>
        </div>
      </header>

      <div className="rounded-2xl border border-border bg-gray-100 p-1 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border px-4 py-3">
          <p className="text-xs text-muted-foreground">
            <span className="font-medium text-foreground">AI Role Intake</span>
            <span className="mx-1.5 text-border">·</span>
            Extracts company, requirements, flags &amp; role fields
          </p>
          <button
            type="button"
            onClick={onManualSetup}
            className="inline-flex items-center gap-1 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground"
          >
            Manual setup
            <ArrowRight className="size-3.5" />
          </button>
        </div>

        <div className="m-1.5 space-y-0 rounded-xl border border-border bg-card">
          <textarea
            rows={11}
            value={value}
            onChange={(e) => onChange(e.target.value)}
            placeholder="Paste everything here — job description, company name, hiring contact, compensation, or raw intake notes…"
            className={cn(
              'min-h-[260px] w-full resize-none bg-transparent px-5 pb-3 pt-5 text-sm leading-relaxed text-foreground',
              'placeholder:text-muted-foreground/90 focus:outline-none',
            )}
          />

          <div className="flex flex-col gap-3 border-t border-border px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex flex-wrap items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                icon={<Upload className="size-3.5" />}
                onClick={() => fileRef.current?.click()}
                disabled={busy}
              >
                Upload JD file
              </Button>
              <button
                type="button"
                onClick={pasteExample}
                disabled={busy}
                className="rounded-lg px-2 py-1.5 text-xs text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground disabled:opacity-40"
              >
                Paste example role
              </button>
            </div>

            <Button
              variant="primary"
              size="default"
              className="h-10 px-5 shadow-sm"
              icon={<Sparkles className="size-4" />}
              onClick={onSubmit}
              disabled={busy || !value.trim()}
            >
              {busy ? 'Setting up…' : 'Set up role with AI'}
            </Button>
          </div>
        </div>
      </div>

      <input
        ref={fileRef}
        type="file"
        accept=".pdf,.txt"
        className="hidden"
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) onUploadFile(file);
          e.target.value = '';
        }}
      />
    </section>
  );
}