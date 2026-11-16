import { NextRequest, NextResponse } from "next/server";
import * as fs from "fs";
import * as path from "path";

const LOG_FILE = path.join(process.cwd(), ".nc-hydration-log.txt");

export async function GET(req: NextRequest) {
  const phase = req.nextUrl.searchParams.get("phase") ?? "unknown";
  const t = req.nextUrl.searchParams.get("t") ?? Date.now().toString();
  const line = `[${new Date().toISOString()}] phase=${phase} t=${t}\n`;

  try {
    fs.appendFileSync(LOG_FILE, line);
  } catch {
    // ignore write errors
  }

  return NextResponse.json({ ok: true, phase, logged: line.trim() });
}
