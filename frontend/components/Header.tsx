"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { logout } from "@/lib/auth";
import type { CurrentUser } from "@/lib/auth";
import {
  Layers,
  MessageSquare,
  ShieldCheck,
  FolderGit2,
  FileClock,
  LogOut,
  Sparkles,
} from "lucide-react";

const NAV = [
  { href: "/", label: "Overview", icon: Layers },
  { href: "/playground", label: "Playground", icon: MessageSquare },
  { href: "/contexts", label: "Contexts", icon: FolderGit2 },
  { href: "/reviews", label: "Review Queue", icon: ShieldCheck },
  { href: "/audit", label: "Audit Trail", icon: FileClock },
];

export default function Header({ user }: { user: CurrentUser }) {
  const pathname = usePathname();

  return (
    <header className="bg-white border-b border-slate-200 sticky top-0 z-30 shadow-xs">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 flex items-center justify-between h-16">
        <div className="flex items-center gap-8">
          <Link href="/" className="flex items-center gap-2.5 group">
            <div className="w-9 h-9 rounded-xl bg-linear-to-br from-indigo-500 to-indigo-700 flex items-center justify-center text-white shadow-xs group-hover:scale-105 transition-transform">
              <Sparkles className="w-5 h-5 text-indigo-100" />
            </div>
            <div>
              <div className="font-semibold text-slate-900 text-sm leading-tight flex items-center gap-1.5">
                MCP Server
                {user.isDevFallback && (
                  <span className="text-[10px] font-medium bg-amber-100 text-amber-800 px-1.5 py-0.5 rounded-md">
                    Local Dev
                  </span>
                )}
              </div>
              <div className="text-[11px] text-slate-400">Context & Safety Layer</div>
            </div>
          </Link>

          <nav className="hidden md:flex items-center gap-1">
            {NAV.map((item) => {
              const Icon = item.icon;
              const isActive =
                item.href === "/"
                  ? pathname === "/"
                  : pathname?.startsWith(item.href);

              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`flex items-center gap-2 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-indigo-50 text-indigo-700 font-semibold"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                  }`}
                >
                  <Icon className={`w-4 h-4 ${isActive ? "text-indigo-600" : "text-slate-400"}`} />
                  {item.label}
                </Link>
              );
            })}
          </nav>
        </div>

        <div className="flex items-center gap-4">
          <div className="text-right">
            <div className="text-xs font-semibold text-slate-800">
              {user.full_name || user.email}
            </div>
            <div className="text-[11px] text-slate-400 capitalize">{user.role}</div>
          </div>
          <button
            onClick={logout}
            className="flex items-center gap-1.5 text-xs text-slate-600 hover:text-rose-600 font-medium px-2.5 py-1.5 rounded-lg border border-slate-200 hover:border-rose-200 hover:bg-rose-50 transition-colors"
            title="Sign out of MCP Server"
          >
            <LogOut className="w-3.5 h-3.5" />
            <span>Sign out</span>
          </button>
        </div>
      </div>
    </header>
  );
}
