import { NextResponse } from "next/server";

const js = `
(function() {
  function log(msg) {
    var el = document.getElementById('log');
    if (el) el.textContent += new Date().toISOString().slice(11,23) + ' ' + msg + '\\n';
  }

  function setResult(id, pass, msg) {
    var el = document.getElementById(id);
    if (!el) return;
    el.textContent = (pass ? '\\u2705 PASS: ' : '\\u274c FAIL: ') + msg;
    el.className = 'result ' + (pass ? 'pass' : 'fail');
  }

  // Test 1: external JS executed
  setResult('t1', true, '外部JSファイルが動いています');
  log('Test1: external JS OK');

  // Test 2: crossorigin script load
  (function() {
    var s = document.createElement('script');
    s.src = '/_next/static/chunks/apps_web_04g3dnb._.js';
    s.async = true;
    s.crossOrigin = 'anonymous';
    s.onload = function() {
      setResult('t2', true, 'crossorigin=anonymous: ロード成功');
      log('Test2: crossorigin LOADED');
    };
    s.onerror = function(e) {
      setResult('t2', false, 'crossorigin=anonymous: ロード失敗 (CORSまたはネットワークエラー)');
      log('Test2: crossorigin FAILED type=' + (e.type||'?'));
    };
    document.head.appendChild(s);
    log('Test2: loading crossorigin script...');
  })();

  // Test 3: same script WITHOUT crossorigin
  (function() {
    var s = document.createElement('script');
    s.src = '/_next/static/chunks/apps_web_04g3dnb._.js?nc=1';
    s.async = true;
    s.onload = function() {
      setResult('t3', true, 'crossorigin無し: ロード成功');
      log('Test3: no-crossorigin LOADED');
    };
    s.onerror = function(e) {
      setResult('t3', false, 'crossorigin無し: ロード失敗');
      log('Test3: no-crossorigin FAILED');
    };
    document.head.appendChild(s);
    log('Test3: loading no-crossorigin script...');
  })();

  // Test 4: fetch
  fetch('/api/network')
    .then(function(r) { return r.json(); })
    .then(function(d) {
      setResult('t4', true, 'fetch成功: ノード数=' + (d.nodes ? d.nodes.length : '?'));
      log('Test4: fetch OK nodes=' + (d.nodes ? d.nodes.length : '?'));
    })
    .catch(function(e) {
      setResult('t4', false, 'fetch失敗: ' + e.message);
      log('Test4: fetch FAILED ' + e.message);
    });

  // Test 5: CSP check - try to see if eval works
  try {
    var fn = new Function('return 42');
    var val = fn();
    setResult('t5', true, 'eval/Function: 動作OK (値=' + val + ')');
    log('Test5: eval OK');
  } catch(e) {
    setResult('t5', false, 'eval/Function: ブロックされています (CSPのunsafe-eval制限の可能性) - ' + e.message);
    log('Test5: eval BLOCKED ' + e.message);
  }

  // Test 6: inline script check
  if (window.__inlineTest === 42) {
    setResult('t6', true, 'インラインスクリプト: 動作OK (CSP unsafe-inline 許可されています)');
    log('Test6: inline script OK __inlineTest=42');
  } else {
    setResult('t6', false, 'インラインスクリプト: ブロックされています! (CSPが unsafe-inline を禁止している可能性)  __inlineTest=' + window.__inlineTest);
    log('Test6: inline script BLOCKED __inlineTest=' + window.__inlineTest);
  }

  // Test 7: RSC-style inline script
  var rscOk = self.__nextF && self.__nextF.length > 0 && self.__nextF[0][1] === 'rsc-test-payload';
  setResult('t7', rscOk,
    rscOk
      ? 'RSCスタイルインライン: 動作OK (Next.jsのRSCペイロードが機能します)'
      : 'RSCスタイルインライン: ブロックされています! (Next.jsが動かない原因の可能性大) __nextF=' + JSON.stringify(self.__nextF)
  );
  log('Test7: RSC inline ' + (rscOk ? 'OK' : 'BLOCKED __nextF=' + JSON.stringify(self.__nextF)));

  log('外部JSファイルのロード完了');
})();
`;

export async function GET() {
  // A diagnostic page for local development only. Production has no such page.
  if (process.env.NODE_ENV === "production") {
    return NextResponse.json({ error: { code: "NOT_FOUND" } }, { status: 404 });
  }
  return new NextResponse(js, {
    headers: { "Content-Type": "application/javascript; charset=utf-8" },
  });
}
