import { NextResponse, type NextRequest } from "next/server";

const SESSION_COOKIE = "fi_session";
const AUTH_PAGES = ["/login", "/signup"];

/**
 * Cheap cookie-presence check so logged-out visitors never see an app page flash.
 * The API still validates the session on every request.
 */
export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const hasSession = request.cookies.has(SESSION_COOKIE);

  // Returning students go straight to work; everyone else sees the landing page.
  if (pathname === "/") {
    return hasSession ? NextResponse.redirect(new URL("/dashboard", request.url)) : NextResponse.next();
  }
  if (AUTH_PAGES.includes(pathname)) {
    return hasSession ? NextResponse.redirect(new URL("/dashboard", request.url)) : NextResponse.next();
  }
  if (!hasSession) {
    const login = new URL("/login", request.url);
    login.searchParams.set("next", pathname + search);
    return NextResponse.redirect(login);
  }
  return NextResponse.next();
}

export const config = {
  matcher: [
    "/",
    "/login",
    "/signup",
    "/dashboard/:path*",
    "/onboarding/:path*",
    "/profile/:path*",
    "/resumes/:path*",
    "/preferences/:path*",
    "/settings/:path*",
    "/jobs/:path*",
    "/matches/:path*",
    "/applications/:path*",
    "/system/:path*",
    "/insights/:path*",
    "/sources/:path*",
    "/hiring-now/:path*",
    "/outreach/:path*",
    "/outcomes/:path*",
    "/following/:path*",
    "/prep/:path*",
    "/referrals/:path*",
    "/practice/:path*",
  ],
};
