import { NextResponse } from "next/server";
import { cache } from "@/lib/cache";

export const dynamic = "force-dynamic";

export async function GET() {
  cache.clear();
  return NextResponse.json({ cleared: true, timestamp: new Date().toISOString() });
}
