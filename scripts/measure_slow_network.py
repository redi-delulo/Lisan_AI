"""Load key website pages on a slow mobile connection and a slower phone CPU; report bytes, requests and timings.

    pip install playwright && playwright install chromium
    LISAN_URL=http://localhost:3000 LISAN_LOGIN=parent@example.com LISAN_PASSWORD=... LANG_UI=am python scripts/measure_slow_network.py

The connection: 400 kbit/s down, 200 kbit/s up, 400 ms delay; the CPU 4x slower. Use a test account on a local or
staging server (never production). Prints JSON: TTFB, first paint (fcp), largest paint (lcp), "ready" (the page's
heading shown with no spinner), full load (ms), kB downloaded, JavaScript kB, requests and API calls.
See docs/PERFORMANCE.md.
"""
import json, os, sys
from playwright.sync_api import sync_playwright
B=os.environ.get("LISAN_URL","http://localhost:3000")
LANG=os.environ.get("LANG_UI","en")
PAGES=[("/",False),("/signin",False),("/home",True),("/ai-tutor",True),("/school",True),("/learn",True),("/family",True),("/progress",True)]
NET={"offline":False,"latency":400,"downloadThroughput":400*1024/8,"uploadThroughput":200*1024/8}
def measure(pg, path):
    cdp=pg.context.new_cdp_session(pg); cdp.send("Network.enable"); cdp.send("Network.emulateNetworkConditions", NET); cdp.send("Emulation.setCPUThrottlingRate", {"rate":4})
    sizes={"bytes":0,"requests":0,"js":0,"api":0}
    def on_finished(e):
        sizes["bytes"]+=e.get("encodedDataLength",0); sizes["requests"]+=1
    types={}
    def on_resp(e): types[e["requestId"]]=(e["type"], e["response"]["url"])
    def on_fin(e):
        on_finished(e); t,u=types.get(e["requestId"],("",""))
        if t=="Script": sizes["js"]+=e.get("encodedDataLength",0)
        if "/api/v1/" in u: sizes["api"]+=1
    cdp.on("Network.responseReceived", on_resp); cdp.on("Network.loadingFinished", on_fin)
    pg.add_init_script("""window.__ready=null;new MutationObserver((_, o)=>{const h=document.querySelector('main h1, main h2');if(h&&!document.querySelector('main [role=status] .animate-spin, main .animate-spin')){window.__ready=Math.round(performance.now());o.disconnect()}}).observe(document,{subtree:true,childList:true})""")
    pg.goto(B+path, wait_until="load", timeout=120000); pg.wait_for_timeout(5000)
    m=pg.evaluate("""()=>{const n=performance.getEntriesByType('navigation')[0];const fcp=performance.getEntriesByName('first-contentful-paint')[0];
      return {ttfb:Math.round(n.responseStart), fcp:fcp?Math.round(fcp.startTime):null, load:Math.round(n.loadEventEnd)}}""")
    lcp=pg.evaluate("""()=>new Promise(r=>{let v=null;new PerformanceObserver(l=>{for(const e of l.getEntries())v=e.startTime}).observe({type:'largest-contentful-paint',buffered:true});setTimeout(()=>r(v&&Math.round(v)),300)})""")
    ready=pg.evaluate("window.__ready")
    cdp.detach()
    return {"page":path, **m, "lcp":lcp, "ready":ready, "kB":round(sizes["bytes"]/1024), "js_kB":round(sizes["js"]/1024), "requests":sizes["requests"], "api_calls":sizes["api"]}
with sync_playwright() as p:
    b=p.chromium.launch()
    ctx=b.new_context(viewport={"width":390,"height":844}, device_scale_factor=2)
    pg=ctx.new_page()
    # sign in once (fast), then measure each page cold-ish: new page, same cookies, empty cache
    pg.goto(B+"/signin"); pg.fill("input[name=login]",os.environ["LISAN_LOGIN"]); pg.fill("input[name=password]",os.environ["LISAN_PASSWORD"]); pg.click("button[type=submit]"); pg.wait_for_timeout(2000)
    out=[]
    for path,auth in PAGES:
        c=b.new_context(viewport={"width":390,"height":844}, device_scale_factor=2, storage_state=ctx.storage_state() if auth else None)
        c.add_cookies([{"name":"lisan_lang","value":LANG,"url":B}])
        q=c.new_page(); out.append(measure(q,path)); c.close()
    print(json.dumps(out, indent=None))
    b.close()
