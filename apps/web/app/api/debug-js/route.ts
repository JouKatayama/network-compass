import { NextResponse } from "next/server";

export async function GET() {
  // A diagnostic page for local development only. Production has no such page.
  if (process.env.NODE_ENV === "production") {
    return NextResponse.json({ error: { code: "NOT_FOUND" } }, { status: 404 });
  }
  const html = `<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<title>JS診断ページ v2</title>
<style>
  body { font-family: monospace; max-width: 800px; margin: 2rem auto; padding: 0 1rem; background: #0f172a; color: #e2e8f0; }
  h1 { color: #60a5fa; }
  .test { margin: 1rem 0; padding: 1rem; border-radius: 8px; background: #1e293b; }
  .label { color: #94a3b8; font-size: 0.85rem; margin-bottom: 0.5rem; }
  .result { font-weight: bold; font-size: 1.1rem; }
  .pass { color: #4ade80; }
  .fail { color: #f87171; }
  .wait { color: #fbbf24; }
  #log { margin-top: 2rem; padding: 1rem; background: #0f172a; border: 1px solid #334155; border-radius: 8px; min-height: 80px; white-space: pre-wrap; font-size: 0.8rem; color: #94a3b8; }
</style>
</head>
<body>
<h1>JS診断ページ</h1>
<p>インラインJSを使わず、外部JSファイルで動作確認します。</p>

<div class="test">
  <div class="label">Test 1: 外部JavaScriptファイルの実行</div>
  <div class="result wait" id="t1">待機中...</div>
</div>

<div class="test">
  <div class="label">Test 2: crossorigin=anonymous スクリプトロード (apps_web_04g3dnb)</div>
  <div class="result wait" id="t2">待機中...</div>
</div>

<div class="test">
  <div class="label">Test 3: crossorigin無しスクリプトロード (同じファイル)</div>
  <div class="result wait" id="t3">待機中...</div>
</div>

<div class="test">
  <div class="label">Test 4: /api/network fetch</div>
  <div class="result wait" id="t4">待機中...</div>
</div>

<div class="test">
  <div class="label">Test 5: eval/new Function (CSP unsafe-eval チェック)</div>
  <div class="result wait" id="t5">待機中...</div>
</div>

<div class="test">
  <div class="label">Test 6: インラインスクリプト実行チェック (CSP unsafe-inline)</div>
  <div class="result wait" id="t6">待機中...</div>
</div>

<div class="test">
  <div class="label">Test 7: Next.js RSCスタイルインラインスクリプト</div>
  <div class="result wait" id="t7">待機中...</div>
</div>

<div id="log">ログ:
</div>

<script>window.__inlineTest=42</script>
<script>(self.__nextF=self.__nextF||[]).push([1,"rsc-test-payload"])</script>
<script src="/api/debug-js/script"></script>
</body>
</html>`;

  return new NextResponse(html, {
    headers: { "Content-Type": "text/html; charset=utf-8" },
  });
}
