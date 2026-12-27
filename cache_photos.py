"""Cache public listing photos. Existing valid files survive temporary source failures."""
import html, io, json, pathlib, re, sys, urllib.error, urllib.parse, urllib.request
from html.parser import HTMLParser
from PIL import Image, ImageOps
ROOT=pathlib.Path(__file__).resolve().parent
DIR=ROOT/"photos"
DIR.mkdir(exist_ok=True)
manifest_file=ROOT/"photo-cache.json"
manifest=json.loads(manifest_file.read_text()) if manifest_file.exists() else {}
houses=json.loads((ROOT/"houses.json").read_text())["houses"]
MAX=15*1024*1024
class Images(HTMLParser):
    def __init__(self):
        super().__init__();self.urls=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="meta" and a.get("property") in ("og:image","og:image:secure_url"):
            self.urls.append(a.get("content",""))
        if tag in ("img","source"):
            self.urls.extend(a.get(k,"") for k in ("src","data-src","data-original"))
            for entry in a.get("srcset","").split(","):
                self.urls.append(entry.strip().split(" ")[0])
def get(url,referer=None):
    if urllib.parse.urlsplit(url).scheme!="https":raise ValueError("HTTPS required")
    headers={"User-Agent":"HomesPhotoCache/1.0 (public real-estate shortlist)","Accept":"image/avif,image/webp,image/png,image/jpeg,text/html;q=0.8,*/*;q=0.5"}
    if referer:headers["Referer"]=referer
    req=urllib.request.Request(url,headers=headers)
    with urllib.request.urlopen(req,timeout=15) as r:
        if urllib.parse.urlsplit(r.geturl()).scheme!="https":raise ValueError("Non-HTTPS redirect")
        body=r.read(MAX+1)
        if len(body)>MAX:raise ValueError("Too large")
        return body
def gallery_sources(house):
    for page in (house.get("mirror"),house.get("source")):
        if not page:continue
        match=re.search(r"_(\d{10})/?$",page)
        if not match or not urllib.parse.urlsplit(page).hostname.endswith("move.ru"):continue
        ident=match.group(1)
        try:
            raw=get(page).decode("utf-8","replace")
            parser=Images();parser.feed(raw)
            urls=parser.urls
            # Public listing image links may be embedded in ordinary gallery markup.
            urls+=re.findall(r'https://[^\s"<>\\]+/optimize/(?:large|big)/[^\s"<>\\]+\.(?:jpg|jpeg|webp|png)',raw,re.I)
            for url in urls:
                u=urllib.parse.urljoin(page,html.unescape(url))
                if f"/{ident}/" in u and "move.ru" in (urllib.parse.urlsplit(u).hostname or "") and "/optimize/large/" in u:
                    yield u,page
        except Exception as e:print(f"{house['id']} gallery: {type(e).__name__}")
def convert(raw,dest):
    with Image.open(io.BytesIO(raw)) as image:
        image=ImageOps.exif_transpose(image)
        if min(image.size)<250 or max(image.size)<600:raise ValueError("Small thumbnail refused")
        image.thumbnail((1200,1000))
        if image.mode!="RGB":image=image.convert("RGB")
        temp=dest.with_suffix(".tmp")
        image.save(temp,format="JPEG",quality=84,optimize=True)
        temp.replace(dest)
def main():
    ok=0
    for h in houses:
        ident=h["id"]
        if not re.fullmatch(r"[a-z0-9-]+",ident):continue
        dest=DIR/(ident+".jpg")
        previous=manifest.get(ident,{})
        if dest.exists() and previous.get("path")==f"photos/{ident}.jpg":
            print(f"{ident}: cached");ok+=1;continue
        candidates=[]
        if h.get("photo"):candidates.append((h["photo"],h.get("mirror") or h.get("source")))
        if ident=="poyma-151":candidates.append(("https://media.mirkvartir.me/custom/27/274ac6bd-fbc3-44c5-af42-3e68236b59ec.jpg",h["source"]))
        if ident=="rodniki-8":candidates.append(("https://afystatic.ru/files/vpbb/full/c/c3/c3a4dfe3d24d4ac3f0c905001715695100.webp",h.get("mirror")))
        seen=set(); blocked=set()
        def try_candidate(url,ref):
            host=urllib.parse.urlsplit(url).hostname
            if url in seen or host in blocked:return False
            seen.add(url)
            try:
                convert(get(url,ref),dest)
                manifest[ident]={"path":f"photos/{ident}.jpg","source":url}
                print(f"{ident}: saved {dest.stat().st_size} bytes")
                return True
            except urllib.error.HTTPError as e:
                if e.code in (403,429):blocked.add(host)
                print(f"{ident}: HTTP {e.code}")
            except Exception as e:print(f"{ident}: {type(e).__name__}")
            return False
        found=any(try_candidate(*item) for item in candidates)
        if not found and not blocked and h.get("status")!="archive":
            for url,ref in gallery_sources(h):
                if try_candidate(url,ref):found=True;break
                if len(seen)>=6:break
        if found:ok+=1
        else:print(f"{ident}: no usable photo; keep honest placeholder")
    manifest_file.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n")
    print(f"{ok}/{len(houses)} cached")
if __name__=="__main__":main()
