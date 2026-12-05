import { NextResponse } from "next/server";

export async function GET() {
  return NextResponse.json({
    status: "ok",
    app: "roi-plus",
    timestamp: new Date().toISOString(),
  });
}
