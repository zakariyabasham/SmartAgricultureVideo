from PIL import Image, ImageDraw, ImageFont, ImageOps
import os, math, wave, subprocess, json, urllib.parse, urllib.request
import numpy as np
import time
import arabic_reshaper
from bidi.algorithm import get_display

W, H, FPS = 1280, 720, 30
DURATION = 60
SCENE_SECONDS = 5
OUT = "agriculture_pirsahrab.mp4"
os.makedirs("frames", exist_ok=True)
os.makedirs("fruit_photos", exist_ok=True)

def font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf" if bold else "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    ]
    for p in candidates:
        if os.path.exists(p): return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def rtl(s): return get_display(arabic_reshaper.reshape(s))

def draw_rtl(draw, xy, text, f, fill, anchor="mm", sw=0):
    draw.text(xy, rtl(text), font=f, fill=fill, anchor=anchor,
              stroke_width=sw, stroke_fill=(8,28,24))

AI_LAST_REQUEST = 0.0

def ai_generated_photo(prompt, filename):
    """Generate an original AI image with Pollinations Classic free endpoint.
    The unauthenticated endpoint is rate-limited; retry-after is respected.
    """
    global AI_LAST_REQUEST
    from io import BytesIO
    safe_prompt = urllib.parse.quote(prompt)
    url = f"https://image.pollinations.ai/prompt/{safe_prompt}?width=768&height=432&nologo=true"
    # Public free endpoint documents a low per-IP rate. Leave a safety margin.
    wait = 46 - (time.monotonic() - AI_LAST_REQUEST)
    if wait > 0:
        time.sleep(wait)
    headers = {"User-Agent": "PirsahrabEducationalVideo/2.0"}
    last_error = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=150) as response:
                raw = response.read()
            check = Image.open(BytesIO(raw)).convert("RGB")
            if check.width < 256 or check.height < 256:
                raise RuntimeError("AI image response was too small")
            check.save(filename, "JPEG", quality=92)
            AI_LAST_REQUEST = time.monotonic()
            return {"query": prompt, "artist": "Pollinations AI image generation",
                    "license": "Generated image; service terms apply",
                    "source": "https://image.pollinations.ai/"}
        except Exception as exc:
            last_error = exc
            retry = getattr(exc, "headers", {}).get("Retry-After") if hasattr(exc, "headers") else None
            try:
                delay = max(46, int(retry)) if retry else 46
            except Exception:
                delay = 46
            if attempt < 2:
                time.sleep(delay)
    print(f"AI image generation unavailable for '{prompt}': {last_error}")
    return None

def commons_photo(query, filename):
    """Fetch a freely licensed Wikimedia Commons thumbnail with robust search fallbacks."""
    ai_prompts = {
        "papaya ripe fruit": "photorealistic ripe papaya fruit, one whole papaya and one cut open showing vivid orange flesh and black seeds, tropical orchard, natural daylight, cinematic agricultural photography, no text",
        "banana bunch ripe fruit": "photorealistic ripe banana bunch hanging on banana plant in lush tropical orchard, cinematic natural daylight, no text",
        "mango ripe fruit sliced": "photorealistic ripe golden red mangoes, one sliced showing juicy yellow flesh, tropical leaves, cinematic food photography, no text",
        "sapodilla chikoo fruit cut": "photorealistic sapodilla chikoo fruits, whole and cut open showing brown sweet flesh, tropical leaves, natural light, no text",
        "fig fruit fresh cut": "photorealistic fresh purple and green figs, some cut open showing red interior, fig tree leaves, cinematic macro photography, no text"
    }
    generated = ai_generated_photo(ai_prompts.get(query, query + ", photorealistic agricultural photography, no text"), filename)
    if generated:
        return generated
    alternatives = {
        "papaya ripe fruit": ["papaya fruit", "Carica papaya fruit", "papaya cut fruit"],
        "banana bunch ripe fruit": ["banana fruit bunch", "bananas fruit", "banana plant fruit"],
        "mango ripe fruit sliced": ["mango fruit", "mango sliced", "Mangifera indica fruit"],
        "sapodilla chikoo fruit cut": ["sapodilla fruit", "chikoo fruit", "Manilkara zapota fruit"],
        "fig fruit fresh cut": ["fig fruit", "fresh figs", "Ficus carica fruit"]
    }
    queries = [query] + alternatives.get(query, [])
    headers = {"User-Agent": "PirsahrabAgricultureVideo/1.1 (educational video; contact: video@example.org)"}
    for term in queries:
        try:
            search_params = {
                "action": "query", "format": "json", "formatversion": 2,
                "list": "search", "srnamespace": 6, "srlimit": 12,
                "srsearch": term
            }
            search_url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(search_params)
            req = urllib.request.Request(search_url, headers=headers)
            with urllib.request.urlopen(req, timeout=30) as response:
                search_data = json.loads(response.read().decode("utf-8"))
            titles = [item["title"] for item in search_data.get("query", {}).get("search", [])]
            if not titles:
                continue
            info_params = {
                "action": "query", "format": "json", "formatversion": 2,
                "titles": "|".join(titles), "prop": "imageinfo",
                "iiprop": "url|extmetadata", "iiurlwidth": 900
            }
            info_url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(info_params)
            req = urllib.request.Request(info_url, headers=headers)
            with urllib.request.urlopen(req, timeout=30) as response:
                info_data = json.loads(response.read().decode("utf-8"))
            for page in info_data.get("query", {}).get("pages", []):
                infos = page.get("imageinfo") or []
                if not infos:
                    continue
                info = infos[0]
                thumb = info.get("thumburl") or info.get("url")
                if not thumb:
                    continue
                try:
                    req = urllib.request.Request(thumb, headers=headers)
                    with urllib.request.urlopen(req, timeout=45) as response:
                        raw = response.read()
                    from io import BytesIO
                    check = Image.open(BytesIO(raw))
                    check.verify()
                    with open(filename, "wb") as out:
                        out.write(raw)
                    meta = info.get("extmetadata") or {}
                    artist = (meta.get("Artist") or {}).get("value", "Wikimedia Commons contributor")
                    license_name = (meta.get("LicenseShortName") or {}).get("value", "see source page")
                    return {
                        "query": term, "artist": artist, "license": license_name,
                        "source": info.get("descriptionurl", "https://commons.wikimedia.org/")
                    }
                except Exception:
                    continue
        except Exception as exc:
            print(f"Commons search retry for '{term}': {exc}")
    raise RuntimeError("Could not retrieve a usable Wikimedia Commons image for: " + query)

def cover_photo(path, size):
    im=Image.open(path).convert("RGB")
    return ImageOps.fit(im,size,method=Image.Resampling.LANCZOS,centering=(0.5,0.5))

def gradient():
    im=Image.new("RGB",(W,H)); p=im.load()
    top=(10,35,43); bottom=(35,105,66)
    for y in range(H):
        t=y/H; c=tuple(int(top[k]*(1-t)+bottom[k]*t) for k in range(3))
        for x in range(W): p[x,y]=c
    d=ImageDraw.Draw(im,"RGBA")
    d.ellipse((-250,340,700,850),fill=(34,91,55,180))
    d.ellipse((570,300,1500,830),fill=(25,78,49,190))
    for n in range(12):
        y=470+n*22
        d.arc((-250,y-90,1530,y+280),5,175,fill=(150,190,92,115),width=4)
    d.ellipse((1020,65,1120,165),fill=(255,214,115,220))
    return im

def make_scene(index, title, description, photo=None, kicker="کشاورزی و ظرفیت‌های پیرسهراب"):
    im=gradient()
    d=ImageDraw.Draw(im,"RGBA")
    # dark translucent information panel on the left
    d.rounded_rectangle((45,165,625,590),radius=28,fill=(0,0,0,155),outline=(255,255,255,45),width=2)
    draw_rtl(d,(335,220),title,font(42,True),(255,230,150,255))
    # wrap description into short readable lines
    words=description.split()
    lines=[]; line=""
    for word in words:
        trial=(line+" "+word).strip()
        if len(trial)>34 and line:
            lines.append(line); line=word
        else: line=trial
    if line: lines.append(line)
    y=300
    for part in lines[:6]:
        draw_rtl(d,(335,y),part,font(25),(255,255,255,255))
        y+=48
    if photo and os.path.exists(photo):
        pic=cover_photo(photo,(540,430))
        mask=Image.new("L",pic.size,0)
        md=ImageDraw.Draw(mask); md.rounded_rectangle((0,0,539,429),radius=28,fill=255)
        im.paste(pic,(690,175),mask)
        ImageDraw.Draw(im).rounded_rectangle((690,175,1230,605),radius=28,outline=(255,255,255,230),width=4)
    else:
        # Simple crop-row visual for non-photo agriculture scenes.
        dd=ImageDraw.Draw(im,"RGBA")
        for n in range(8):
            x=735+n*62
            dd.line((x,250,x-35,590),fill=(160,220,125,210),width=9)
    d=ImageDraw.Draw(im,"RGBA")
    d.rounded_rectangle((30,650,1250,694),18,fill=(0,0,0,130))
    draw_rtl(d,(640,672),kicker,font(20),(255,255,255,240))
    return im.convert("RGB")

def make_music(path):
    rate=44100
    t=np.arange(rate*DURATION)/rate
    # Original instrumental ambient tones; no vocals or copyrighted recording.
    melody=(0.095*np.sin(2*np.pi*220*t)+0.068*np.sin(2*np.pi*277.18*t)+
            0.058*np.sin(2*np.pi*329.63*t)+0.032*np.sin(2*np.pi*440*t))
    pulse=0.82+0.18*np.sin(2*np.pi*0.12*t)
    fade=np.minimum(1,np.minimum(t/2,(DURATION-t)/2)).clip(0,1)
    signal=melody*pulse*fade
    with wave.open(path,"wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes((signal*32767).astype("<i2").tobytes())

def main():
    fruit_specs=[
      ("پاپایا","میوه‌ای گرمسیری با گوشت نارنجی و طعمی شیرین؛ مناسب مصرف تازه و فرآوری.", "papaya ripe fruit"),
      ("موز","محصولی پرمصرف و انرژی‌بخش؛ کشت آن به گرما، آب کافی و مدیریت مناسب نیاز دارد.", "banana bunch ripe fruit"),
      ("انبه","میوه‌ای خوش‌عطر و محبوب مناطق گرم؛ کیفیت محصول به رقم، خاک و آبیاری وابسته است.", "mango ripe fruit sliced"),
      ("چیکو","میوه‌ای گرمسیری با گوشت شیرین و قهوه‌ای؛ در مناطق گرم و بدون سرمای شدید رشد می‌کند.", "sapodilla chikoo fruit cut"),
      ("انجیر","میوه‌ای شیرین و ارزشمند که تازه و خشک مصرف می‌شود و با مدیریت آب قابل کشت است.", "fig fruit fresh cut")
    ]
    credits=[]
    os.makedirs("ai_photos", exist_ok=True)
    ai_scene_prompts = {
      "landscape": "cinematic photorealistic aerial view of a lush agricultural landscape in Pirsahrab, southern Iran, green orchards, fertile fields, distant low hills, warm golden morning light, documentary film, no text",
      "drip": "cinematic photorealistic close-up of modern drip irrigation tubes watering the roots of healthy fruit trees in a sunny orchard, water droplets visible, no text",
      "sprinkler": "cinematic photorealistic agricultural field with modern sprinkler irrigation spraying fine arcs of water over green crops, golden sunlight, no text",
      "surface": "cinematic photorealistic view of orderly irrigation furrows and modern drip tape in a cultivated field, healthy crops, no text",
      "technology": "cinematic photorealistic smart agriculture scene, agricultural drone scanning a green orchard, small field robot and digital crop monitoring sensors, realistic not futuristic fantasy, no text"
    }
    ai_scene_files = {}
    for key, prompt in ai_scene_prompts.items():
        result = ai_generated_photo(prompt, f"ai_photos/{key}.jpg")
        if result:
            ai_scene_files[key] = f"ai_photos/{key}.jpg"

    for name,desc,q in fruit_specs:
        safe={"پاپایا":"papaya","موز":"banana","انبه":"mango","چیکو":"chikoo","انجیر":"fig"}[name]
        credits.append(commons_photo(q,f"fruit_photos/{safe}.jpg"))

    scenes=[
      ("بسم الله الرحمن الرحیم","موضوع: هوش مصنوعی در کشاورزی | بخش پیرسهراب",None),
      ("پیرسهراب؛ سرزمین حاصلخیز","زمین‌های حاصلخیز و آب‌وهوای گرم منطقه، ظرفیت ارزشمندی برای باغداری و کشت محصولات گرمسیری فراهم می‌کند.",ai_scene_files.get("landscape")),
      ("پاپایا",fruit_specs[0][1],"fruit_photos/papaya.jpg"),
      ("موز",fruit_specs[1][1],"fruit_photos/banana.jpg"),
      ("انبه",fruit_specs[2][1],"fruit_photos/mango.jpg"),
      ("چیکو",fruit_specs[3][1],"fruit_photos/chikoo.jpg"),
      ("انجیر",fruit_specs[4][1],"fruit_photos/fig.jpg"),
      ("آبیاری قطره‌ای","آب مستقیماً و آرام به محدوده ریشه می‌رسد؛ روشی مناسب برای کاهش هدررفت آب در باغ‌ها.",ai_scene_files.get("drip")),
      ("آبیاری بارانی","آب به شکل قطره‌های باران پخش می‌شود؛ انتخاب نازل و زمان آبیاری باید با باد و نوع کشت هماهنگ باشد.",ai_scene_files.get("sprinkler")),
      ("آبیاری سطحی و نوین","جوی و پشته، نوار تیپ و سامانه‌های زمان‌بندی‌شده؛ روش مناسب با توجه به خاک، شیب زمین و دسترسی آب انتخاب می‌شود.",ai_scene_files.get("surface")),
      ("هوش مصنوعی در خدمت کشاورز","حسگرهای خاک، پیش‌بینی هوا و پهپادها می‌توانند به تشخیص تنش گیاه، آفات و زمان مناسب آبیاری کمک کنند.",ai_scene_files.get("technology")),
      ("پیرسهراب؛ آینده‌ای پربار","با مدیریت علمی آب و خاک، انتخاب نهال مناسب و بهره‌گیری از فناوری، می‌توان کشاورزی پایدارتر و پربارتری داشت.",None)
    ]
    for i,(title,desc,photo) in enumerate(scenes):
        if i==0:
            desc="بسم الله الرحمن الرحیم\nموضوع: هوش مصنوعی در کشاورزی\nبخش پیرسهراب"
        make_scene(i,title,desc,photo).save(f"frames/scene_{i:02d}.png")

    with open("PHOTO_CREDITS.txt","w",encoding="utf-8") as f:
        f.write("تصاویر میوه‌ها از Wikimedia Commons دریافت شده‌اند. مشخصات و مجوز هر تصویر:\n\n")
        for item in credits:
            f.write(f"{item['query']}\nپدیدآور: {item['artist']}\nمجوز: {item['license']}\nمنبع: {item['source']}\n\n")

    inputs=[]
    for i in range(len(scenes)):
        inputs += ["-i",f"frames/scene_{i:02d}.png"]  # one still frame; zoompan creates exactly SCENE_SECONDS of video
    filters=[]
    for i in range(len(scenes)):
        filters.append(
          f"[{i}:v]scale=1440:810,zoompan=z='min(zoom+0.0008,1.06)':"
          f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={FPS*SCENE_SECONDS}:"
          f"s={W}x{H}:fps={FPS},setsar=1,format=yuv420p[v{i}]"
        )
    concat="".join(f"[v{i}]" for i in range(len(scenes)))+f"concat=n={len(scenes)}:v=1:a=0[vout]"
    cmd=["ffmpeg","-y",*inputs,"-filter_complex",";".join(filters)+";"+concat,
         "-map","[vout]","-r",str(FPS),"-c:v","libx264","-preset","medium",
         "-crf","20","-pix_fmt","yuv420p","-an","video_silent.mp4"]
    subprocess.run(cmd,check=True)
    make_music("original_ambient.wav")
    subprocess.run(["ffmpeg","-y","-i","video_silent.mp4","-i","original_ambient.wav",
      "-c:v","copy","-c:a","aac","-b:a","160k","-shortest","-movflags","+faststart",OUT],check=True)
    print(f"Created {OUT} with {len(scenes)} scenes, duration {len(scenes)*SCENE_SECONDS}s")

if __name__=="__main__": main()
