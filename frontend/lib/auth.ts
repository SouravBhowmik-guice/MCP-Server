import { useEffect, useState } from "react";
import { api } from "./api";

export type CurrentUser = {
  id: string;
  email: string;
  full_name?: string;
  role: string;
  is_active: boolean;
  isDevFallback?: boolean;
};

/** Fetch current user session from /api/auth/me */
export async function fetchCurrentUser(): Promise<CurrentUser | null> {
  try {
    return await api<CurrentUser>("/auth/me");
  } catch {
    return null;
  }
}

export function useCurrentUser() {
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchCurrentUser()
      .then(setUser)
      .finally(() => setLoading(false));
  }, []);

  return { user, loading, setUser };
}

export function logout() {
  window.location.href = "/auth/logout";
}

export function login() {
  window.location.href = "/auth/login";
}
