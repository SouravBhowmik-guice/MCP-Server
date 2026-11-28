import { NextResponse } from "next/server";
import { getCurrentUser } from "@/lib/auth0";

export async function GET() {
  const user = await getCurrentUser();
  if (!user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  return NextResponse.json({
    id: user.sub,
    email: user.email,
    full_name: user.name,
    role: user.role,
    is_active: true,
    isDevFallback: user.isDevFallback,
  });
}
