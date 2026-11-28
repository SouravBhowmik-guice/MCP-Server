import { Auth0Client } from "@auth0/nextjs-auth0/server";

export const isAuth0Configured = Boolean(
  process.env.AUTH0_DOMAIN &&
  process.env.AUTH0_CLIENT_ID &&
  process.env.AUTH0_SECRET
);

export const auth0 = new Auth0Client({
  domain: process.env.AUTH0_DOMAIN,
  clientId: process.env.AUTH0_CLIENT_ID,
  clientSecret: process.env.AUTH0_CLIENT_SECRET,
  secret: process.env.AUTH0_SECRET,
  appBaseUrl: process.env.APP_BASE_URL || process.env.AUTH0_BASE_URL || "http://localhost:3000",
});

/**
 * Retrieves the current authenticated session user, or a fallback dev user
 * when Auth0 is not configured yet.
 */
export async function getCurrentUser() {
  if (!isAuth0Configured) {
    return {
      sub: "dev-user-001",
      email: "personal@mcp.local",
      name: "Personal User",
      role: "admin",
      isDevFallback: true,
    };
  }

  try {
    const session = await auth0.getSession();
    if (!session || !session.user) {
      return null;
    }
    return {
      sub: session.user.sub as string,
      email: (session.user.email as string) || "user@mcp.local",
      name: (session.user.name as string) || (session.user.email as string)?.split("@")[0] || "User",
      role: (session.user["https://mcp.local/role"] as string) || "admin",
      isDevFallback: false,
    };
  } catch (err) {
    console.error("Error retrieving Auth0 session:", err);
    return null;
  }
}
