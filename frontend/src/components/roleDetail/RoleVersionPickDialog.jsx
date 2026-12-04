import React from 'react';
import { Button } from '../ui';

export default function RoleVersionPickDialog({ open, version, jdId, onClose, onNavigate }) {
  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-[1px]">
      <div className="w-full max-w-md space-y-4 rounded-2xl border border-border bg-card p-5 shadow-custom-hover">
        <h2 className="text-lg title-type text-foreground">How do you want to edit?</h2>
        <p className="text-sm text-muted-foreground">
          You are on version {version}. Update in place or save a new version.
        </p>
        <button
          type="button"
          onClick={() => onNavigate(`/roles/${jdId}/edit?mode=current`)}
          className="w-full rounded-xl border border-border px-4 py-3 text-left transition-colors hover:border-gray-700 hover:bg-secondary"
        >
          <p className="font-medium text-foreground">Edit current version</p>
          <p className="mt-0.5 text-xs text-muted-foreground">Keeps v{version} on this record.</p>
        </button>
        <button
          type="button"
          onClick={() => onNavigate(`/roles/${jdId}/edit?mode=new`)}
          className="w-full rounded-xl border border-border px-4 py-3 text-left transition-colors hover:border-gray-700 hover:bg-secondary"
        >
          <p className="font-medium text-foreground">Create new version</p>
          <p className="mt-0.5 text-xs text-muted-foreground">Saves as v{version + 1}.</p>
        </button>
        <Button variant="ghost" className="w-full" onClick={onClose}>
          Cancel
        </Button>
      </div>
    </div>
  );
}