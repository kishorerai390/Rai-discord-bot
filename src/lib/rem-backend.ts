import { NextRequest, NextResponse } from "next/server";

const DEFAULT_BACKEND_ORIGIN = "https://rai-discord-bot.onrender.com";

function getBackendOrigin(): string {
  const configured =
    process.env.REM_BACKEND_URL ||
    process.env.DISCORD_BOT_API_URL ||
    DEFAULT_BACKEND_ORIGIN;

  try {
    return new URL(configured).origin;
  } catch {
    throw new Error("REM_BACKEND_URL must be a valid absolute URL");
  }
}

/**
 * Forward a dashboard API request to the single authoritative Rem backend.
 * The browser-facing Vercel origin remains same-origin, so backend session
 * cookies can be set on the dashboard domain when this route is used.
 */
export async function proxyRemBackend(req: NextRequest): Promise<NextResponse> {
  try {
    const backendOrigin = getBackendOrigin();
    const upstreamUrl = new URL(
      `${req.nextUrl.pathname}${req.nextUrl.search}`,
      `${backendOrigin}/`
    );

    const headers = new Headers();
    for (const name of [
      "accept",
      "content-type",
      "cookie",
      "authorization",
      "x-requested-with",
      "x-session-token",
      "x-csrf-token",
      "user-agent",
    ]) {
      const value = req.headers.get(name);
      if (value) headers.set(name, value);
    }

    // Preserve the public Vercel host for the backend OAuth redirect resolver.
    headers.set("x-forwarded-host", req.nextUrl.host);
    headers.set("x-forwarded-proto", req.nextUrl.protocol.replace(":", ""));

    const hasBody = !["GET", "HEAD"].includes(req.method.toUpperCase());
    const upstream = await fetch(upstreamUrl, {
      method: req.method,
      headers,
      body: hasBody ? await req.arrayBuffer() : undefined,
      redirect: "manual",
      cache: "no-store",
      signal: AbortSignal.timeout(15000),
    });

    const responseHeaders = new Headers();
    for (const name of [
      "content-type",
      "cache-control",
      "etag",
      "location",
      "retry-after",
      "vary",
    ]) {
      const value = upstream.headers.get(name);
      if (value) responseHeaders.set(name, value);
    }

    // Node's fetch implementation exposes individual Set-Cookie values.
    const setCookies =
      typeof upstream.headers.getSetCookie === "function"
        ? upstream.headers.getSetCookie()
        : [];
    for (const cookie of setCookies) {
      responseHeaders.append("set-cookie", cookie);
    }

    const responseBody =
      req.method.toUpperCase() === "HEAD"
        ? null
        : await upstream.arrayBuffer();

    return new NextResponse(responseBody, {
      status: upstream.status,
      headers: responseHeaders,
    });
  } catch (error) {
    console.error("[Rem backend proxy] Request failed:", error);
    return NextResponse.json(
      {
        success: false,
        error: {
          code: "REM_BACKEND_UNAVAILABLE",
          message: "Rem backend is temporarily unavailable. No local playback state was changed.",
        },
      },
      { status: 502 }
    );
  }
}
