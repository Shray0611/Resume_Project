import React from 'react';

export default function RoleDetailStaticTab({ title, description }) {
  return (
    <section className="rounded-2xl border border-dashed border-border bg-card/40 px-6 py-16 text-center">
      <h2 className="text-lg font-semibold text-foreground">{title}</h2>
      <p className="mx-auto mt-2 max-w-md text-sm text-muted-foreground">{description}</p>
      <p className="mt-4 text-xs text-muted-foreground">Coming soon — you’ll enable this from a future update.</p>
    </section>
  );
}