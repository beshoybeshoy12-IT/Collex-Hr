import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import createMiddleware from 'next-intl/middleware';
import { routing } from './i18n/routing';

const intlMiddleware = createMiddleware(routing);

// Role checks happen client-side (RoleGuard) and, authoritatively, in the API.
const publicRoutes = ["/login", "/forgot-password", "/"];

export function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;

  // 1. Run Intl Middleware first
  const response = intlMiddleware(request);

  // 2. Auth Logic
  // Strip locale prefix for route checking
  const pathnameWithoutLocale = pathname.replace(/^\/(en|ar)/, '') || '/';

  if (publicRoutes.some((route) => pathnameWithoutLocale === route)) {
    return response;
  }

  const token = request.cookies.get("access_token")?.value;

  if (!token && pathnameWithoutLocale.startsWith("/dashboard")) {
    const loginUrl = new URL(`/${request.nextUrl.pathname.split('/')[1] || 'en'}/login`, request.url);
    loginUrl.searchParams.set("redirect", pathnameWithoutLocale);
    return NextResponse.redirect(loginUrl);
  }

  return response;
}

export const config = {
  matcher: ['/', '/(ar|en)/:path*', '/((?!api|_next/static|_next/image|favicon.ico).*)'],
};
