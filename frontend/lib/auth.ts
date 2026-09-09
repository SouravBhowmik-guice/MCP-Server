import { useEffect, useState } from "react";
import { api, getAccessToken, clearTokens } from "./api";

export type CurrentUser = {
  id: string;
  email: string;
  full_name?: string;
  role: string;
  is_active: boolean;
};

/** Fetch current user; returns null when not authenticated. */
export async function fetchCurrentUser(): Promise<CurrentUser | null> {
  const token = getAccessToken();
  if (!token) return null;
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
  clearTokens();
  window.location.href = "/login";
}