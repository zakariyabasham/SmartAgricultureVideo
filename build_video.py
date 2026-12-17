from PIL import Image, ImageDraw, ImageFont, ImageOps
import os, math, wave, subprocess, json, urllib.parse, urllib.request
import numpy as np
import time
import arabic_reshaper
from bidi.algorithm import get_display

W, H, FPS = 1280, 720, 30
DURATION = 60
SCENE_SECONDS = 5.42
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
    # Full-frame cinematic composition: no side-by-side slide/card layout.
    if photo and os.path.exists(photo):
        im = cover_photo(photo, (W, H)).convert("RGBA")
    else:
        im = gradient().convert("RGBA")
    # Dark cinematic veil and subtle vignette keep Persian text readable.
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 72))
    im = Image.alpha_composite(im, shade)
    vignette = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vignette)
    vd.rectangle((0, 0, W, 115), fill=(0, 0, 0, 65))
    vd.rectangle((0, 475, W, H), fill=(0, 0, 0, 150))
    im = Image.alpha_composite(im, vignette)
    d = ImageDraw.Draw(im, "RGBA")

    # Fine glowing particles add a subtle celestial atmosphere without obscuring imagery.
    for n in range(34):
        x = (n * 197 + index * 83) % W
        y = (n * 113 + index * 47) % H
        r = 1 + (n % 3)
        d.ellipse((x-r, y-r, x+r, y+r), fill=(225, 238, 255, 115))

    if index == 0:
        # Dedicated title frame: three clean, separate RTL lines.
        d.rounded_rectangle((145, 145, 1135, 565), radius=42,
                            fill=(3, 17, 29, 158), outline=(255, 255, 255, 105), width=2)
        draw_rtl(d, (640, 235), "بسم الله الرحمن الرحیم", font(48, True), (255, 239, 190, 255))
        draw_rtl(d, (640, 355), "موضوع: هوش مصنوعی در کشاورزی", font(43, True), (255, 255, 255, 255))
        draw_rtl(d, (640, 465), "بخش پیرسهراب", font(42, True), (194, 235, 177, 255))
    else:
        # Title and description sit over the full image, not inside a slide panel.
        d.rounded_rectangle((65, 485, 1215, 675), radius=30,
                            fill=(0, 0, 0, 158), outline=(255, 255, 255, 60), width=2)
        draw_rtl(d, (640, 530), title, font(39, True), (255, 229, 155, 255))
        # Wrap by visual pixel width after RTL shaping to prevent broken Persian lines.
        words = description.replace("\\n", " ").split()
        lines, line = [], ""
        max_width = 1050
        for word in words:
            candidate = (line + " " + word).strip()
            shaped = rtl(candidate)
            if line and d.textbbox((0, 0), shaped, font=font(24))[2] > max_width:
                lines.append(line)
                line = word
            else:
                line = candidate
        if line:
            lines.append(line)
        if len(lines) > 2:
            lines = lines[:2]
        y_positions = [590] if len(lines) == 1 else [575, 620]
        for part, yy in zip(lines, y_positions):
            draw_rtl(d, (640, yy), part, font(23), (255, 255, 255, 255))
    return im.convert("RGB")

def make_music(path):
    # Warm, gentle instrumental bed: plucked-note melody, soft arpeggios and light pulse.
    # No vocals, harsh bass drone, or dissonant sustained tones.
    rate = 44100
    total = rate * DURATION
    audio = np.zeros(total, dtype=np.float64)
    beat = 0.50
    # Calm major/pentatonic-inspired progression with a repeating lyrical melody.
    chords = [
        [220.00, 261.63, 329.63], [196.00, 246.94, 293.66],
        [174.61, 220.00, 261.63], [196.00, 246.94, 293.66]
    ]
    melody = [440.00, 392.00, 329.63, 392.00, 523.25, 440.00, 392.00, 329.63,
              392.00, 440.00, 392.00, 293.66, 329.63, 392.00, 440.00, 392.00]
    def pluck(freq, start, dur, amp, bright=1.0):
        i0 = int(start * rate)
        n = min(int(dur * rate), total - i0)
        if n <= 0: return
        tt = np.arange(n) / rate
        env = np.exp(-tt * (3.2 if bright else 2.0)) * np.minimum(1.0, tt * 55)
        tone = (np.sin(2*np.pi*freq*tt) +
                0.28*np.sin(2*np.pi*freq*2*tt) +
                0.10*np.sin(2*np.pi*freq*3*tt))
        audio[i0:i0+n] += amp * env * tone
    # Soft broken-chord accompaniment, changing every two seconds.
    for bar in range(int(DURATION / 2) + 1):
        chord = chords[bar % len(chords)]
        start = bar * 2.0
        for k, freq in enumerate(chord):
            pluck(freq, start + k * 0.22, 1.65, 0.105, bright=False)
            pluck(freq * 2, start + 1.0 + k * 0.12, 0.85, 0.045, bright=True)
    # Gentle, memorable upper melody.
    for step, freq in enumerate(melody * 8):
        pluck(freq, step * beat, 0.72, 0.115, bright=True)
    # Very soft warm pulse; deliberately no booming kick or aggressive percussion.
    for t0 in np.arange(0, DURATION, 1.0):
        pluck(110.0, t0, 0.22, 0.025, bright=False)
    fade = np.minimum(1.0, np.minimum(np.arange(total)/rate/2.0,
                                      (DURATION - np.arange(total)/rate)/2.0)).clip(0, 1)
    audio *= fade
    peak = np.max(np.abs(audio)) or 1.0
    audio = audio / peak * 0.72
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((audio * 32767).astype("<i2").tobytes())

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

    # Render each scene as a moving 5.4-second shot, then join with a soft
    # radial/galaxy-like transition instead of hard slide cuts.
    inputs = []
    filters = []
    for i in range(len(scenes)):
        inputs += ["-loop", "1", "-framerate", str(FPS), "-t", str(SCENE_SECONDS),
                   "-i", f"frames/scene_{i:02d}.png"]
        filters.append(
            f"[{i}:v]scale=1440:810,zoompan=z='min(zoom+0.00055,1.08)':"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={int(FPS*SCENE_SECONDS)}:"
            f"s={W}x{H}:fps={FPS},setsar=1,format=yuv420p[v{i}]"
        )
    chain = "[v0]"
    for i in range(1, len(scenes)):
        offset = i * (SCENE_SECONDS - 0.45)
        out = f"xf{i}"
        filters.append(f"{chain}[v{i}]xfade=transition=radial:duration=0.45:offset={offset:.2f}[{out}]")
        chain = f"[{out}]"
    cmd = ["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filters),
           "-map", chain, "-t", str(DURATION), "-r", str(FPS),
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
           "-pix_fmt", "yuv420p", "-an", "video_silent.mp4"]
    subprocess.run(cmd, check=True)
    make_music("original_ambient.wav")
    subprocess.run(["ffmpeg", "-y", "-i", "video_silent.mp4", "-i", "original_ambient.wav",
      "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest",
      "-movflags", "+faststart", OUT], check=True)
    print(f"Created {OUT} with {len(scenes)} scenes, duration {len(scenes)*SCENE_SECONDS}s")

if __name__=="__main__": main()
