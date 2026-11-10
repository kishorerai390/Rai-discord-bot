import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  serverExternalPackages: ["better-sqlite3"],
  images: {
    remotePatterns: [
      {
        protocol: "https",
        hostname: "cdn.discordapp.com",
      },
      {
        protocol: "https",
        hostname: "images.unsplash.com",
      },
      {
        protocol: "https",
        hostname: "i.ytimg.com",
      },
      {
        protocol: "https",
        hostname: "i.scdn.co",
      },
    ],
  },
  async rewrites() {
    const backendOrigin = (
      process.env.REM_BACKEND_URL ||
      process.env.DISCORD_BOT_API_URL ||
      (process.env.NODE_ENV === "development"
        ? "http://127.0.0.1:8080"
        : "https://rai-discord-bot.onrender.com")
    ).replace(/\/+$/, "");

    const activityOrigin = (
      process.env.DISCORD_ACTIVITY_URL ||
      "http://localhost:3001"
    ).replace(/\/+$/, "");

    return {
      beforeFiles: [
        // Discord Activity Server endpoints
        { source: "/api/token", destination: `${activityOrigin}/api/token` },
        { source: "/api/activity/:path*", destination: `${activityOrigin}/api/activity/:path*` },

        // Python Bot Core & Rai Community OS endpoints (Owner, Music, System)
        { source: "/api/auth/:path*", destination: `${backendOrigin}/api/auth/:path*` },
        { source: "/api/music/:path*", destination: `${backendOrigin}/api/music/:path*` },
        { source: "/api/owner/:path*", destination: `${backendOrigin}/api/owner/:path*` },
        { source: "/api/premium/:path*", destination: `${backendOrigin}/api/premium/:path*` },
        { source: "/api/system/:path*", destination: `${backendOrigin}/api/system/:path*` },
        { source: "/api/stats", destination: `${backendOrigin}/api/stats` },
        { source: "/api/bot/status", destination: `${backendOrigin}/api/bot/status` },
        { source: "/api/health", destination: `${backendOrigin}/api/health` },
        { source: "/health", destination: `${backendOrigin}/health` },
        { source: "/healthz", destination: `${backendOrigin}/healthz` },
      ],
    };
  },
};

export default nextConfig;
