"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { clearSession, getStoredUser, getToken, User } from "@/lib/api";
import { useTheme } from "@/components/ThemeProvider";

const NAV = [
  { href: "/app", label: "Dashboard" },
  { href: "/app/markets", label: "Market explorer" },
  { href: "/app/import", label: "Import data" },
  { href: "/app/feedback", label: "Customer feedback" },
  { href: "/app/surveys", label: "Surveys" },
  { href: "/app/analyze", label: "New analysis" },
  { href: "/app/opportunities", label: "Opportunities" },
  { href: "/app/complaints", label: "Complaints" },
  { href: "/app/competitors", label: "Competitors" },
  { href: "/app/demand", label: "Demand search" },
  { href: "/app/saved", label: "Saved analyses" },
  { href: "/app/reports", label: "Reports" },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { theme, toggle } = useTheme();
  const [user, setUser] = useState<User | null>(null);

  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
      return;
    }
    setUser(getStoredUser());
  }, [router]);

  return (
    <div className="min-h-screen md:grid md:grid-cols-[240px_1fr]">
      <aside className="border-b border-[var(--border)] bg-[var(--card)] md:border-b-0 md:border-r">
        <div className="flex items-center justify-between px-4 py-4">
          <Link href="/app" className="text-lg font-semibold tracking-tight">
            GapScout
          </Link>
          <button onClick={toggle} className="rounded-md border border-[var(--border)] px-2 py-1 text-xs">
            {theme === "dark" ? "Light" : "Dark"}
          </button>
        </div>
        <nav className="flex gap-1 overflow-x-auto px-2 pb-3 md:block md:space-y-1">
          {NAV.map((item) => {
            const active = pathname === item.href || (item.href !== "/app" && pathname.startsWith(item.href));
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`block whitespace-nowrap rounded-lg px-3 py-2 text-sm ${
                  active ? "bg-indigo-500/15 text-indigo-600 dark:text-indigo-300" : "text-[var(--muted)] hover:bg-black/5 dark:hover:bg-white/5"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>
        <div className="hidden px-4 py-4 text-xs text-[var(--muted)] md:block">
          <div>{user?.organization_name}</div>
          <div>{user?.email}</div>
          <button
            className="mt-2 underline"
            onClick={() => {
              clearSession();
              router.push("/login");
            }}
          >
            Sign out
          </button>
        </div>
      </aside>
      <main className="p-4 md:p-8">{children}</main>
    </div>
  );
}
