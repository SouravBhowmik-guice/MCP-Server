"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Sparkles, ShieldCheck, Lock, ArrowRight } from "lucide-react";

export default function LoginPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(false);

  function handleLogin() {
    setLoading(true);
    // Navigates to Auth0 Universal Login route handled by @auth0/nextjs-auth0
    window.location.href = "/auth/login";
  }

  function handleDevBypass() {
    router.push("/");
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 px-4">
      <div className="w-full max-w-md">
        <div className="mb-8 flex items-center justify-center gap-3">
          <div className="w-11 h-11 rounded-2xl bg-linear-to-br from-indigo-500 to-indigo-700 flex items-center justify-center text-white shadow-md">
            <Sparkles className="w-6 h-6 text-indigo-100" />
          </div>
          <div>
            <div className="font-bold text-slate-900 text-xl leading-tight">MCP Server</div>
            <div className="text-xs text-slate-500">Personal Context & Safety Gateway</div>
          </div>
        </div>

        <div className="card p-8 shadow-sm">
          <div className="mb-6">
            <h1 className="text-xl font-bold text-slate-900">Sign in to your server</h1>
            <p className="text-xs text-slate-500 mt-1">
              Protected authentication via Auth0 Universal Login
            </p>
          </div>

          <div className="space-y-4">
            <button
              onClick={handleLogin}
              disabled={loading}
              className="btn-primary w-full py-3 flex items-center justify-center gap-2 shadow-xs"
            >
              <Lock className="w-4 h-4" />
              <span>{loading ? "Redirecting to Auth0..." : "Sign In with Auth0"}</span>
            </button>

            <div className="relative my-6">
              <div className="absolute inset-0 flex items-center">
                <div className="w-full border-t border-slate-200" />
              </div>
              <div className="relative flex justify-center text-xs uppercase">
                <span className="bg-white px-3 text-slate-400 font-medium">Or</span>
              </div>
            </div>

            <button
              onClick={handleDevBypass}
              type="button"
              className="btn-secondary w-full py-2.5 text-xs font-semibold flex items-center justify-center gap-2"
            >
              <span>Continue in Local Dev Mode</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>

          <div className="mt-8 pt-6 border-t border-slate-100 flex items-center gap-2 text-[11px] text-slate-400">
            <ShieldCheck className="w-4 h-4 text-emerald-600 shrink-0" />
            <span>End-to-end token validation, pgvector isolation, and audit logging</span>
          </div>
        </div>
      </div>
    </div>
  );
}
