import { NextRequest } from "next/server";
import { proxyRemBackend } from "@/lib/rem-backend";

export async function GET(req: NextRequest) {
  return proxyRemBackend(req);
}

export async function POST(req: NextRequest) {
  return proxyRemBackend(req);
}

