#!/usr/bin/env python3
"""Prepare the existing Release build for GitHub Pages without changing the engine."""
from pathlib import Path
import shutil
import sys

src = Path(sys.argv[1])
dst = Path(sys.argv[2])
dst.mkdir(parents=True, exist_ok=True)
for name in ("index.js", "index.wasm", "vlfs.js", "assets.zip",
             "manifest.webmanifest", "sw.js"):
    shutil.copy2(src / name, dst / name)
if (src / "index.worker.js").is_file():
    shutil.copy2(src / "index.worker.js", dst / "index.worker.js")
shutil.copytree(src / "pwa", dst / "pwa", dirs_exist_ok=True)
shutil.copy2(src / "index.html", dst / "play.html")
(dst / ".nojekyll").touch()

# Keep a single service worker. It supplies isolation headers to same-origin
# responses, while retaining upstream precaching and its consented updates.
sw = (dst / "sw.js").read_text(encoding="utf-8")
assert "event.respondWith(" in sw and "'./index.html'," in sw
sw = sw.replace("'./index.html',", "'./index.html',\n    './play.html',")
sw = sw.replace("event.respondWith(", "respondIsolated(event, ")
sw = sw.replace("return cached || caches.match('./index.html');",
                "return cached || caches.match(new URL(request.url).pathname.endsWith('/play.html') ? './play.html' : './index.html');")
sw = sw.replace("caches.open(CACHE_NAME).then(function (cache) { cache.put(request, clone); });",
                "if (!new URL(request.url).search && response.ok) caches.open(CACHE_NAME).then(function (cache) { cache.put(request, clone); });", 1)
# Scope cache cleanup to this project, not unrelated apps sharing the Pages origin.
sw = sw.replace("'krkr2-v'", "'kirikiri-web-v'")
sw += """
function respondIsolated(event, responsePromise) {
    event.respondWith(Promise.resolve(responsePromise).then(function(response) {
        if (!response || response.type === 'opaque' || response.type === 'opaqueredirect' ||
            response.status === 0 || new URL(event.request.url).origin !== self.location.origin) {
            return response;
        }
        var headers = new Headers(response.headers);
        headers.set('Cross-Origin-Opener-Policy', 'same-origin');
        headers.set('Cross-Origin-Embedder-Policy', 'require-corp');
        return new Response(response.body, {
            status: response.status, statusText: response.statusText, headers: headers
        });
    }));
}
"""
(dst / "sw.js").write_text(sw, encoding="utf-8")

# Local bootstrap is separate from the engine so WASM only starts after
# a controlled navigation has established cross-origin isolation.
launcher = """<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Kirikiri Web</title>
<style>body{font:16px system-ui,sans-serif;background:#15171c;color:#f1f1f1;display:grid;place-items:center;min-height:95vh;margin:0}main{max-width:32rem;padding:24px}button{padding:10px 16px;cursor:pointer}</style>
</head><body><main><h1>Kirikiri Web</h1>
<p id="status" role="status">웹 엔진을 준비하고 있습니다. 최초 실행에는 엔진 다운로드가 필요합니다.</p>
<button id="retry" hidden>다시 시도</button></main>
<script>
(async function(){
  const status = document.getElementById('status');
  const retry = document.getElementById('retry');
  retry.onclick = () => location.reload();
  const current = new URL(location.href);
  const target = new URL('./play.html', current);
  target.search = current.search;
  target.searchParams.delete('_coi_retry');
  target.hash = current.hash;
  try {
    if (crossOriginIsolated) { location.replace(target); return; }
    if (!('serviceWorker' in navigator)) throw Error('서비스 워커를 지원하는 HTTPS 브라우저가 필요합니다.');
    if (current.searchParams.has('_coi_retry')) throw Error('브라우저에서 교차 출처 격리를 활성화하지 못했습니다.');
    await navigator.serviceWorker.register('./sw.js', {scope:'./'});
    await navigator.serviceWorker.ready;
    if (!navigator.serviceWorker.controller) {
      await new Promise((resolve,reject) => {
        const timer = setTimeout(() => reject(Error('서비스 워커 연결 실패')), 120000);
        navigator.serviceWorker.addEventListener('controllerchange', () => {clearTimeout(timer);resolve();},{once:true});
        if (navigator.serviceWorker.controller) {clearTimeout(timer);resolve();}
      });
    }
    current.searchParams.set('_coi_retry','1');
    location.replace(current);
  } catch (e) {
    status.textContent = e.message || String(e);
    retry.hidden = false;
    current.searchParams.delete('_coi_retry');
    history.replaceState(null,'',current);
  }
})();
</script></body></html>"""
(dst / "index.html").write_text(launcher, encoding="utf-8")
# Direct deep links use the same bootstrap when not isolated.
play = (dst / "play.html").read_text(encoding="utf-8")
assert "<head>" in play
play = play.replace("<head>", """<head><script>
if (!crossOriginIsolated) {
  const target = new URL('./index.html', location.href);
  target.search = location.search;
  target.hash = location.hash;
  location.replace(target);
}
</script>""", 1)
play = play.replace("https://krkr2.fenghengzhi.com/", "https://pingpingjinping.github.io/kirikiri-web/")
(dst / "play.html").write_text(play, encoding="utf-8")
