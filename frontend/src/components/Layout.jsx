import React, { useState } from 'react';
import { NavLink, Outlet } from 'react-router-dom';
import { Briefcase, FileText, GitCompare, LayoutDashboard, Moon, Sun } from 'lucide-react';
import { cn } from './ui';

const NAV = [
  { to: '/', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/resumes', label: 'Resumes', icon: FileText },
  { to: '/roles', label: 'Roles', icon: Briefcase },
  { to: '/matching', label: 'Matching', icon: GitCompare },
];

export default function Layout({ children }) {
  const body = children ?? <Outlet />;
  const [light, setLight] = useState(() => document.documentElement.classList.contains('light'));

  const toggleTheme = () => {
    const next = !light;
    setLight(next);
    document.documentElement.classList.toggle('light', next);
  };

  return (
    <div className="fixed inset-0 flex h-screen w-full overflow-hidden bg-background text-foreground">
      <aside className="hidden w-64 shrink-0 border-r border-sidebar-border bg-sidebar md:flex md:flex-col">
        <div className="flex h-12 items-center gap-2 border-b border-sidebar-border px-4">
          <span className="flex size-7 items-center justify-center rounded-md bg-primary text-[10px] font-bold text-primary-foreground">
            H
          </span>
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold text-sidebar-foreground">HeroScouter</p>
            <p className="text-[10px] text-muted-foreground">Resume screening</p>
          </div>
        </div>
        <nav className="flex flex-1 flex-col gap-0.5 p-3">
          {NAV.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  cn(
                    'flex h-9 items-center gap-2.5 rounded-lg border px-3 text-sm font-medium transition-colors [&_svg]:size-4',
                    isActive
                      ? 'border-border bg-muted text-foreground'
                      : 'border-transparent text-gray-1100 hover:bg-muted hover:text-foreground',
                  )
                }
              >
                <Icon />
                <span className="truncate">{item.label}</span>
              </NavLink>
            );
          })}
        </nav>
      </aside>

      <div className="flex min-h-0 min-w-0 flex-1 flex-col">
        <header className="z-20 flex h-12 shrink-0 items-center justify-between border-b border-border bg-background px-4">
          <p className="text-sm font-medium md:hidden">HeroScouter</p>
          <nav className="flex gap-1 overflow-x-auto md:hidden">
            {NAV.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  cn(
                    'whitespace-nowrap rounded-full border px-2.5 py-1 text-xs',
                    isActive ? 'border-border bg-muted text-foreground' : 'border-transparent text-muted-foreground',
                  )
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
          <button
            type="button"
            aria-label={light ? 'Dark mode' : 'Light mode'}
            onClick={toggleTheme}
            className="ml-auto flex size-8 items-center justify-center rounded-lg border border-border text-muted-foreground hover:bg-secondary hover:text-foreground"
          >
            {light ? <Moon className="size-4" /> : <Sun className="size-4" />}
          </button>
        </header>
        <main className="relative min-h-0 flex-1 overflow-hidden">{body}</main>
      </div>
    </div>
  );
}