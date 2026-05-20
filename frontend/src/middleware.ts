import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import createMiddleware from 'next-intl/middleware';
import { locales, defaultLocale } from './i18n/config';

const intlMiddleware = createMiddleware({
  locales,
  defaultLocale,
  localePrefix: 'always'
});

const roleProtectedRoutes: Record<string, string[]> = {
  "/dashboard/payroll": ["SUPER_ADMIN", "HR_MANAGER"],
  "/dashboard/settings": ["SUPER_ADMIN"],
  "/dashboard/assets": ["SUPER_ADMIN", "HR_MANAGER"],
  "/dashboard/employees": ["SUPER_ADMIN", "HR_MANAGER", "DEPT_MANAGER"],
};

const publicRoutes = ["/login", "/forgot-password", "/"];

export function middleware(request: NextRequest) {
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
