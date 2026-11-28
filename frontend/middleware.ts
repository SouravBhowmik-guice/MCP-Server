import { NextRequest, NextResponse } from "next/server";
import { auth0, isAuth0Configured } from "./lib/auth0";

export async function middleware(request: NextRequest) {
  if (isAuth0Configured) {
    return await auth0.middleware(request);
  }
  return NextResponse.next();
}

export const config = {
  matcher: [
    "/((?!_next/static|_next/image|favicon.ico|sitemap.xml|robots.txt|icon.svg).*)",
  ],
};
