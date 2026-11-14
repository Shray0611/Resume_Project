import React from 'react';
import { Briefcase, FileText, GitCompare, LayoutDashboard } from 'lucide-react';

const NAV = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'resumes', label: 'Resumes', icon: FileText },
  { id: 'jobs', label: 'Job Descriptions', icon: Briefcase },
  { id: 'matching', label: 'Matching Engine', icon: GitCompare },
];

export default function Layout({ view, onNavigate, children }) {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <div className="flex min-h-screen">
        <aside className="hidden md:flex w-64 flex-col border-r border-slate-200 bg-white">
          <div className="px-6 py-6 border-b border-slate-100">
            <p className="text-xl font-bold tracking-tight">
              Resume<span className="text-indigo-600">Screen</span>
            </p>
            <p className="text-xs text-slate-400 mt-1">AI screening workspace</p>
          </div>
          <nav className="flex-1 p-3 space-y-1">
            {NAV.map((item) => {
              const Icon = item.icon;
              const active = view === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => onNavigate(item.id)}
                  className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition ${
                    active
                      ? 'bg-indigo-600 text-white shadow-sm'
                      : 'text-slate-600 hover:bg-slate-100'
                  }`}
                >
                  <Icon className="w-4 h-4" />
                  {item.label}
                </button>
              );
            })}
          </nav>
        </aside>

        <div className="flex-1 min-w-0">
          <header className="md:hidden sticky top-0 z-20 bg-white border-b border-slate-200 px-4 py-3">
            <p className="font-bold">Resume<span className="text-indigo-600">Screen</span></p>
            <div className="flex gap-2 overflow-x-auto mt-3 pb-1">
              {NAV.map((item) => (
                <button
                  key={item.id}
                  onClick={() => onNavigate(item.id)}
                  className={`whitespace-nowrap px-3 py-1.5 rounded-full text-xs font-medium ${
                    view === item.id ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-600'
                  }`}
                >
                  {item.label}
                </button>
              ))}
            </div>
          </header>
          <main className="p-4 md:p-8 max-w-7xl mx-auto">{children}</main>
        </div>
      </div>
    </div>
  );
}
