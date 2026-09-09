"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { logout } from "@/lib/auth";
import type { CurrentUser } from "@/lib/auth";

const NAV = [
  { href: "/", label: "Overview" },
  { href: "/reviews", label: "Reviews" },
  { href: "/contexts", label: "Contexts" },
  { href: "/audit", label: "Audit Trail" },
];

export default function Header({ user }: { user: CurrentUser }) {
  const pathname = usePathname();

  return (
    <header className="bg-white border-b border-slate-200 sticky top-0 z-20">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 flex items-center justify-between h-16">
        <div className="flex items-center gap-8">
          <Link href="/" className="flex items-center gap-2">
            <span className="w-8 h-8 rounded-lg bg-brand-600 flex items-center justify-center text-white font-bold">
              M
            </span>
            <span className="font-semibold text-slate-900">MCP Server</span>
          </Link>
          <nav className="hidden md:flex items-center gap-1">
            {NAV.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className={`px-3 py-2 rounded-lg text-sm font-medium ${
                  pathname === item.href
                    ? "bg-brand-50 text-brand-700"
                    : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                {item.label}
              </Link>
            ))}
          </nav>
        </div>
        <div className="flex items-center gap-4">
          <div className="text-right">
            <div className="text-sm font-medium text-slate-800">
              {user.full_name || user.email}
            </div>
            <div className="text-xs text-slate-500 capitalize">{user.role}</div>
          </div>
          <button
            onClick={logout}
            className="text-sm text-slate-600 hover:text-rose-600 font-medium"
          >
            Sign out
          </button>
        </div>
      </div>
    </header>
  );
}