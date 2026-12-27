"""Cache public listing photos. Existing valid files survive temporary source failures."""
import html, io, json, pathlib, re, sys, hashlib, concurrent.futures, urllib.error, urllib.parse, urllib.request
from html.parser import HTMLParser
from PIL import Image, ImageOps
ROOT=pathlib.Path(__file__).resolve().parent
DIR=ROOT/"photos"
DIR.mkdir(exist_ok=True)
manifest_file=ROOT/"photo-cache.json"
manifest=json.loads(manifest_file.read_text()) if manifest_file.exists() else {}
houses=json.loads((ROOT/"houses.json").read_text())["houses"]
MAX=15*1024*1024
MAX_GALLERY=16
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
    with urllib.request.urlopen(req,timeout=12) as r:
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
                if f"/{ident}/" in u and (urllib.parse.urlsplit(u).hostname or "").endswith(".move.ru") and "/optimize/large/" in u:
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
def cache_house(h):
    ident=h["id"]
    if not re.fullmatch(r"[a-z0-9-]+",ident):return ident,{}
    dest=DIR/(ident+".jpg")
    previous=manifest.get(ident,{})
    prior=previous.get("gallery",[])
    gallery=[]
    seen=set()
    blocked=set()
    digests=set()
    def preserve(item):
        if isinstance(item,str):item={"path":item}
        path=item.get("path","")
        if not re.fullmatch(r"photos/[a-z0-9-]+\.jpg",path):return
        f=ROOT/path
        if not f.is_file():return
        digest=hashlib.sha256(f.read_bytes()).hexdigest()
        if digest in digests:return
        digests.add(digest);gallery.append(item)
        if item.get("source"):seen.add(item["source"])
    if previous.get("path"):
        preserve({"path":previous["path"],"source":previous.get("source")})
    for item in prior:preserve(item)
    if h.get("status")=="archive" or len(gallery)>=MAX_GALLERY:
        return ident,dict(previous,gallery=gallery) if gallery else previous
    candidates=[]
    if h.get("photo"):candidates.append((h["photo"],h.get("mirror") or h.get("source")))
    for url in h.get("photoGallery",[]):candidates.append((url,h.get("mirror") or h.get("source")))
    if ident=="poyma-151":candidates.append(("https://media.mirkvartir.me/custom/27/274ac6bd-fbc3-44c5-af42-3e68236b59ec.jpg",h["source"]))
    if ident=="rodniki-8":candidates.append(("https://afystatic.ru/files/vpbb/full/c/c3/c3a4dfe3d24d4ac3f0c905001715695100.webp",h.get("mirror")))
    def try_candidate(url,ref):
        host=urllib.parse.urlsplit(url).hostname
        if url in seen or host in blocked or len(gallery)>=MAX_GALLERY:return
        seen.add(url)
        filename=ident+".jpg" if not gallery else ident+"-"+hashlib.sha256(url.encode()).hexdigest()[:12]+".jpg"
        target=DIR/filename
        try:
            convert(get(url,ref),target)
            digest=hashlib.sha256(target.read_bytes()).hexdigest()
            if digest in digests:
                if f"photos/{filename}" not in {i["path"] for i in gallery}:target.unlink(missing_ok=True)
                return
            digests.add(digest);gallery.append({"path":f"photos/{filename}","source":url})
        except urllib.error.HTTPError as e:
            if e.code in (403,429):blocked.add(host)
            print(f"{ident}: HTTP {e.code}")
        except Exception as e:print(f"{ident}: {type(e).__name__}")
    for url,ref in candidates:try_candidate(url,ref)
    for url,ref in gallery_sources(h):
        try_candidate(url,ref)
        if len(gallery)>=MAX_GALLERY or len(seen)>=35:break
    print(f"{ident}: {len(gallery)} unique cached photos")
    if not gallery:return ident,previous
    return ident,{"path":gallery[0]["path"],"source":gallery[0].get("source"),"gallery":gallery}
def main():
    # Listings are independent; bounded parallelism keeps one failed host from blocking the rest.
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        for ident,entry in executor.map(cache_house,houses):
            if entry:manifest[ident]=entry
    manifest_file.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n")
    print(f"{sum(bool(e.get('path')) for e in manifest.values())}/{len(houses)} cached")
if __name__=="__main__":main()
