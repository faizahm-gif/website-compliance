import { useEffect } from "react";
import { NavLink, Outlet, Link, useLocation } from "react-router-dom";
import clsx from "clsx";
import ErrorBoundary from "./ErrorBoundary";
import ThemeToggle from "./ThemeToggle";

const NAV = [
  { to: "/", label: "New scan", end: true },
  { to: "/scans", label: "Scans", end: false },
  { to: "/laws", label: "Laws", end: false },
];

function Logo({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" aria-hidden="true" className={className}>
      <rect width="32" height="32" rx="7" fill="var(--color-brand)" />
      <path d="M9 7h9l5 5v13H9z" fill="none" stroke="#fff" strokeWidth="2.2" strokeLinejoin="round" />
      <path d="M12.5 19l2.5 2.5 5-5.5" fill="none" stroke="var(--color-brand-mark)" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export default function Layout() {
  const { pathname, hash } = useLocation();
  useEffect(() => {
    if (!hash) window.scrollTo(0, 0);
  }, [pathname, hash]);

  return (
    <div className="flex min-h-dvh flex-col">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:bg-surface focus:px-3 focus:py-2">
        Skip to content
      </a>
      <header className="border-b border-rule bg-surface">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-8 gap-y-2 px-5 py-3 sm:px-8">
          <Link to="/" className="flex items-center gap-2.5 rounded-sm">
            <Logo className="size-7" />
            <span className="text-[1.2rem] font-bold tracking-[-0.02em]">Anupalan</span>
          </Link>
          <nav aria-label="Main">
            <ul className="flex gap-1">
              {NAV.map((item) => (
                <li key={item.to}>
                  <NavLink
                    to={item.to}
                    end={item.end}
                    className={({ isActive }) =>
                      clsx(
                        "block rounded-md px-3 py-1.5 text-[0.94rem] font-medium transition-colors",
                        isActive ? "bg-indigo-wash text-indigo-deep" : "text-ink-soft hover:text-ink",
                      )
                    }
                  >
                    {item.label}
                  </NavLink>
                </li>
              ))}
            </ul>
          </nav>
        </div>
      </header>

      <main id="main" className="flex-1">
        <ErrorBoundary path={pathname}>
          <Outlet />
        </ErrorBoundary>
      </main>

      <footer className="border-t border-rule">
        <p className="mx-auto max-w-6xl py-6 pr-20 pl-5 text-sm leading-relaxed text-ink-soft sm:pl-8">
          Anupalan reports potential issues from what a website shows to visitors. It is not legal advice and does not
          replace a qualified compliance professional.
        </p>
      </footer>

      <ThemeToggle />
    </div>
  );
}
