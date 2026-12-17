from PIL import Image, ImageDraw, ImageFont
import os, math, wave, struct, subprocess
import numpy as np
import arabic_reshaper
from bidi.algorithm import get_display

W, H, FPS, SECONDS = 1280, 720, 30, 10
OUT = "agriculture_pirsahrab.mp4"
os.makedirs("frames", exist_ok=True)

def font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf" if bold else "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    ]
    for p in candidates:
        if os.path.exists(p): return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def rtl(s):
    return get_display(arabic_reshaper.reshape(s))

def draw_center(d, y, text, f, fill, sw=0):
    d.text((W//2, y), rtl(text), font=f, fill=fill, anchor="mm",
           stroke_width=sw, stroke_fill=(10,35,28))

def scene(i):
    palettes = [
        ((12,35,43),(36,105,66)), ((10,35,53),(22,100,74)),
        ((16,39,48),(42,105,63)), ((18,40,52),(25,94,65)),
        ((10,45,55),(20,110,82)), ((36,64,35),(176,139,52))
    ]
    top, bottom = palettes[i]
    im = Image.new("RGB",(W,H))
    pix = im.load()
    for y in range(H):
        t=y/H
        c=tuple(int(top[k]*(1-t)+bottom[k]*t) for k in range(3))
        for x in range(W): pix[x,y]=c
    d=ImageDraw.Draw(im,"RGBA")
    # distant hills and crop rows
    d.ellipse((-180,260,650,650), fill=(31,92,57,180))
    d.ellipse((520,240,1480,680), fill=(25,82,52,190))
    for n in range(12):
        y=430+n*24
        d.arc((-250,y-90,1530,y+280), 5,175, fill=(150,190,92,120), width=5)
    # sun
    d.ellipse((1000,75,1110,185), fill=(255,213,112,220))
    # scene-specific simple iconography
    if i == 1: # drone
        d.line((550,250,730,250), fill=(225,240,230,255), width=12)
        d.rounded_rectangle((615,225,670,275),12,fill=(220,235,230,255))
        for x in (560,720):
            d.line((x,240,x-35,205),fill=(230,240,230,255),width=7)
            d.arc((x-75,175,x+5,220),180,360,fill=(230,240,230,255),width=5)
        d.line((640,275,640,335),fill=(120,220,240,220),width=4)
    elif i == 2: # tractor / robot
        d.rounded_rectangle((480,310,790,440),30,fill=(224,166,45,255))
        d.rectangle((650,250,750,330),fill=(214,230,218,255))
        for x in (540,740):
            d.ellipse((x-55,390,x+55,500),fill=(22,30,27,255),outline=(190,190,160,255),width=8)
        d.line((790,400,900,450),fill=(225,200,100,255),width=12)
    elif i == 3: # plant scan
        d.line((640,450,640,270),fill=(110,230,150,255),width=14)
        d.ellipse((520,285,650,365),fill=(90,210,120,255))
        d.ellipse((640,330,770,410),fill=(65,180,100,255))
        d.arc((470,220,810,500),190,350,fill=(90,220,255,255),width=8)
        d.ellipse((610,240,670,300),outline=(90,220,255,255),width=6)
    elif i == 4: # irrigation
        for x in (430,640,850):
            d.line((x,270,x,420),fill=(210,230,230,255),width=9)
            d.arc((x-95,285,x+95,455),10,170,fill=(90,200,255,220),width=8)
            for k in range(5):
                xx=x-70+k*35
                d.line((xx,390,xx-12,430),fill=(90,190,255,200),width=4)
    elif i == 5: # harvest basket
        d.polygon([(500,330),(780,330),(740,470),(540,470)],fill=(180,115,48,255))
        for x,y in [(560,300),(620,270),(680,300),(730,275),(650,330)]:
            d.ellipse((x-35,y-35,x+35,y+35),fill=(245,190,45,255))
    # titles
    titles = [
      "بسم الله الرحمن الرحیم",
      "پایش هوشمند مزارع با پهپاد",
      "کاشت دقیق با ماشین‌آلات هوشمند",
      "تشخیص زودهنگام آفات و بیماری‌ها",
      "آبیاری هوشمند؛ آب کمتر، بهره‌وری بیشتر",
      "آینده‌ای پربار برای کشاورزی پیرسهراب"
    ]
    draw_center(d,85,titles[i],font(39,True),(255,255,255,255),1)
    if i == 0:
        draw_center(d,145,"موضوع: هوش مصنوعی در کشاورزی",font(31,True),(255,224,145,255))
        draw_center(d,195,"بخش پیرسهراب",font(30,True),(255,255,255,255))
    else:
        draw_center(d,150,"فناوری در خدمت زمین، آب و کشاورز",font(25),(225,245,230,255))
    d.rounded_rectangle((30,650,1250,690),18,fill=(0,0,0,100))
    draw_center(d,670,"هوش مصنوعی در کشاورزی | بخش پیرسهراب",font(20),(255,255,255,230))
    return im.convert("RGB")

def make_music(path):
    rate=44100
    t=np.arange(rate*60)/rate
    # Original gentle ambient instrumental: soft layered sine tones.
    signal=(0.10*np.sin(2*np.pi*220*t)+0.07*np.sin(2*np.pi*277.18*t)+
            0.06*np.sin(2*np.pi*329.63*t)+0.035*np.sin(2*np.pi*440*t))
    fade=np.minimum(1,np.minimum(t/2,(60-t)/2)).clip(0,1)
    signal=signal*fade
    with wave.open(path,"wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes((signal*32767).astype("<i2").tobytes())

def main():
    for i in range(6):
        scene(i).save(f"frames/scene_{i}.png")
    # Each still becomes a 10-second gently animated zoom/pan shot.
    inputs=[]
    for i in range(6):
        inputs += ["-loop","1","-t",str(SECONDS),"-i",f"frames/scene_{i}.png"]
    filters=[]
    for i in range(6):
        filters.append(
          f"[{i}:v]scale=1440:810,zoompan=z='min(zoom+0.0007,1.07)':"
          f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={FPS*SECONDS}:"
          f"s={W}x{H}:fps={FPS},setsar=1,format=yuv420p[v{i}]"
        )
    concat="".join(f"[v{i}]" for i in range(6))+f"concat=n=6:v=1:a=0[vout]"
    cmd=["ffmpeg","-y",*inputs,"-filter_complex",";".join(filters)+ ";"+concat,
         "-map","[vout]","-r",str(FPS),"-c:v","libx264","-preset","medium",
         "-crf","20","-pix_fmt","yuv420p","-an","video_silent.mp4"]
    subprocess.run(cmd,check=True)
    make_music("original_ambient.wav")
    subprocess.run(["ffmpeg","-y","-i","video_silent.mp4","-i","original_ambient.wav",
      "-c:v","copy","-c:a","aac","-b:a","160k","-shortest","-movflags","+faststart",OUT],check=True)
    print(f"Created {OUT}")

if __name__=="__main__": main()
