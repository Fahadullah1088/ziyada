import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;
  if (pathname.startsWith("/api") || pathname.startsWith("/_next") || pathname.includes(".")) {
    return NextResponse.next();
  }
  if (pathname === "/") {
    return NextResponse.redirect(new URL("/ar", request.url));
  }
  if (!pathname.startsWith("/ar") && !pathname.startsWith("/en")) {
    return NextResponse.redirect(new URL(`/ar${pathname}`, request.url));
  }
  return NextResponse.next();
}

export const config = { matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"] };
