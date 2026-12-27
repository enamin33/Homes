import contextlib, http.server, pathlib, threading
from playwright.sync_api import sync_playwright
ROOT=pathlib.Path(__file__).resolve().parents[1]
class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(ROOT),**kwargs)
    def log_message(self,*args):pass
server=http.server.ThreadingHTTPServer(("127.0.0.1",0),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
with sync_playwright() as p:
    browser=p.chromium.launch(channel="chrome",headless=True,args=["--no-sandbox"])
    page=browser.new_page(viewport={"width":390,"height":844},device_scale_factor=1,is_mobile=True,has_touch=True)
    errors=[];external=[]
    page.on("pageerror",lambda x:errors.append(str(x)))
    page.on("request",lambda x:external.append(x.url) if not x.url.startswith("http://127.0.0.1:") else None)
    page.goto(f"http://127.0.0.1:{server.server_port}/")
    page.wait_for_selector(".local-map")
    pins=page.locator(".map-price")
    assert pins.count()==6,pins.all_text_contents()
    assert page.locator(".local-map path").count()>50
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
    rects=page.locator(".local-map a rect").evaluate_all("(a)=>a.map(e=>{let r=e.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height}})")
    for i,a in enumerate(rects):
        for b in rects[i+1:]:
            assert min(a['x']+a['w'],b['x']+b['w'])-max(a['x'],b['x'])<=1 or min(a['y']+a['h'],b['y']+b['h'])-max(a['y'],b['y'])<=1,"Overlapping price labels"
    page.locator(".map-box").screenshot(path=str(ROOT/"mobile-map-test.png"))
    page.locator(".local-map a").first.click()
    assert "#home-chaykina-3b" in page.url
    page.locator("#home-chaykina-3b .photo img").wait_for()
    page.wait_for_function("document.querySelector('#home-chaykina-3b .photo img').naturalWidth > 0")
    assert not external,external
    assert not errors,errors
    print("Mobile map: six visible price labels, no overlap or horizontal overflow; card navigation and local image verified.")
    browser.close()
