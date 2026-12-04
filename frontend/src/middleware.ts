import { NextResponse, type NextRequest } from "next/server";

const PUBLIC = ["/login", "/register", "/forgot-password", "/reset-password", "/verify-email", "/auth/google/callback"];

/**
 * Cheap edge guard: unauthenticated users (no session cookies at all) are sent to /login.
 * It deliberately does NOT redirect /login -> /overview when cookies exist, because cookies can be
 * stale; the login page itself checks the session with the API and forwards only if it is valid.
 */
export function middleware(req: NextRequest) {
  const { pathname } = req.nextUrl;
  const hasSession = req.cookies.has("investos_refresh") || req.cookies.has("investos_access");
  const isPublic = PUBLIC.some((p) => pathname.startsWith(p));
  if (pathname === "/") {
    return NextResponse.redirect(new URL(hasSession ? "/overview" : "/login", req.url));
  }
  if (!hasSession && !isPublic) {
    const url = new URL("/login", req.url);
    url.searchParams.set("next", pathname);
    return NextResponse.redirect(url);
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!api|_next/static|_next/image|favicon.ico|icons|icon.svg|templates|manifest.webmanifest|robots.txt).*)"],
};
