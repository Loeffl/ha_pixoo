"""Small deterministic RGB pixel renderer; no external fonts."""
from PIL import Image
from pathlib import Path
import os

SIZE = 32

def save_frame(pixels, path):
    if len(pixels) != SIZE * SIZE or any(type(p) is not int or not 0 <= p <= 0xffffff for p in pixels):
        raise ValueError("Expected 1024 RGB integers")
    image = Image.new("RGB", (SIZE, SIZE))
    image.putdata([(p >> 16, (p >> 8) & 255, p & 255) for p in pixels])
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    image.save(tmp, format="GIF")
    os.replace(tmp, path)

import json
import math
from PIL import ImageColor

GLYPHS = {'A': '25775', 'B': '65656', 'C': '34443', 'D': '65556', 'E': '74647', 'F': '74644', 'G': '34553', 'H': '55755', 'I': '72227', 'J': '11152', 'K': '55655', 'L': '44447', 'M': '57755', 'N': '57775', 'O': '75557', 'P': '65644', 'Q': '25573', 'R': '65655', 'S': '34216', 'T': '72222', 'U': '55557', 'V': '55552', 'W': '55775', 'X': '55255', 'Y': '55222', 'Z': '71247', '0': '75557', '1': '26227', '2': '71247', '3': '71317', '4': '55711', '5': '74617', '6': '74657', '7': '71111', '8': '75757', '9': '75717', '!': '22202', '?': '71202', '-': '00700', '+': '02720', '.': '00002', ':': '02020', '/': '11244', '%': '51245', ' ': '00000', '°': '66000', 'Ä': '50775', 'Ö': '50757', 'Ü': '50557', 'ß': '65656', '_': '00007', ',': '00024', '=': '07070', '<': '12421', '>': '42124'}

def number(value, default=0):
    try:
        n = float(value)
        return n if math.isfinite(n) else default
    except (ValueError, TypeError, OverflowError):
        return default

def media_values(st, now):
    from datetime import datetime, timezone
    a=st.get('attributes',{}); duration=number(a.get('media_duration')); pos=number(a.get('media_position'))
    if st.get('state')=='playing' and a.get('media_position_updated_at'):
        try:
            stamp=datetime.fromisoformat(str(a['media_position_updated_at']).replace('Z','+00:00'))
            pos+=max(0,(now.astimezone(timezone.utc)-stamp).total_seconds())
        except (ValueError,TypeError): pass
    pos=max(0,min(duration,pos))
    return pos,max(0,duration-pos),duration

def glyph_geometry(char, compact):
    g=GLYPHS.get(char,GLYPHS['?'])
    if not compact: return g,0,3
    cols=[i for i in range(3) if any(int(b)&(4>>i) for b in g)]
    return g,min(cols) if cols else 0,max(cols)-min(cols)+1 if cols else 1

def render_page(page, states, now=None, offset=0, pictures=None):
    from datetime import datetime
    now = now or datetime.now()
    pictures = pictures or {}
    from PIL import ImageDraw
    def color(v, default='#ffffff'):
        try: return ImageColor.getrgb(v or default)[:3]
        except (ValueError, TypeError): return ImageColor.getrgb(default)
    image = Image.new('RGB', (32,32), color(page.get('background'), '#000000'))
    draw = ImageDraw.Draw(image)
    def rect(x,y,w,h,c):
        x,y,w,h = map(int,(x,y,w,h))
        if w>0 and h>0: draw.rectangle((x,y,x+w-1,y+h-1),fill=c)
    for e in page.get('elements', [])[:128]:
        if e.get('hidden'): continue
        x,y = (int(number(e.get(k))) for k in ('x','y'))
        c=color(e.get('color')); kind=e.get('type'); st=states.get(e.get('entity'), {})
        raw=st.get('attributes',{}).get(e['attribute'],'--') if e.get('attribute') else st.get('state','--')
        pos,remaining,duration=media_values(st,now)
        source=e.get('mediaSource')
        if source=='position': raw=pos if duration>0 else '--'
        elif source=='remaining': raw=remaining if duration>0 else '--'
        w,h=(int(number(e.get(k),d)) for k,d in [('width',28),('height',3)])
        if kind=='image':
            pic=pictures.get(str(e.get('entity'))+'|'+(e.get('attribute') or ''),pictures.get(e.get('entity')))
            if pic:
                try: image.paste(pic.resize((max(1,min(32,w)),max(1,min(32,h))),Image.Resampling.LANCZOS), (x,y))
                except (ValueError, OSError): pass
            continue
        if kind=='rect': rect(x,y,w,h,c); continue
        if kind=='bar':
            rect(x,y,w,h,(37,37,37)); lo=number(e.get('min')); hi=duration if source in ('position','remaining') else number(st.get('attributes',{}).get(e['maxAttribute']),100) if e.get('maxAttribute') else number(e.get('max'),100)
            if e.get('minAttribute'): lo=number(st.get('attributes',{}).get(e['minAttribute']))
            val=number(raw,float('nan')); f=max(0,min(1,(val-lo)/(hi-lo or 1))) if math.isfinite(val) else 0
            if e.get('threshold') not in ('',None) and val>=number(e['threshold']): c=color(e.get('highColor'),e.get('color') or '#ffffff')
            n,m=math.floor(w*f+.5),math.floor(h*f+.5)
            direction=e.get('direction')
            if direction=='left': rect(x+w-n,y,n,h,c)
            elif direction=='up': rect(x,y+h-m,w,m,c)
            elif direction=='down': rect(x,y,w,m,c)
            else: rect(x,y,n,h,c)
            continue
        if kind=='pixels':
            for key,v in list(e.get('pixels',{}).items())[:4096]:
                try: px,py=map(int,key.split(',')); rect(x+px,y+py,1,1,color(v))
                except (ValueError,TypeError): continue
            continue
        if kind=='sensor':
            val=number(raw,float('nan')); decimals=int(max(0,min(3,number(e.get('decimals')))))
            unit = st.get('attributes',{}).get('unit_of_measurement') if e.get('unitMode')=='auto' else e.get('unitCustom') if e.get('unitMode')=='custom' else None
            formatted = f'{val:.{decimals}f}' if math.isfinite(val) and e.get('decimals')!='auto' else str(raw)
            if e.get('timeFormat')=='mmss' and math.isfinite(val): formatted=f'{int(max(0,val))//60:02d}:{int(max(0,val))%60:02d}'
            text=str(e.get('prefix') or '')+formatted+((('' if e.get('unitSpace') is False else ' ')+str(unit)) if unit else '')+str(e.get('suffix') or '')
        elif kind=='clock':
            text=('MO','DI','MI','DO','FR','SA','SO')[now.weekday()]+' '+now.strftime('%d.%m.') if e.get('format')=='weekday' else now.strftime({'time':'%H:%M','date':'%d.%m.','full':'%d.%m.%Y','short':'%d.%m.%y'}.get(e.get('format'),'%H:%M'))
        else: text=str(e.get('text') or '')
        text=text.upper()[:64]; scale=int(max(1,min(4,number(e.get('scale'),1)))); compact=e.get('font')=='compact'; tw=max(0,(sum(glyph_geometry(ch,compact)[2]+1 for ch in text)-1)*scale)
        if e.get('align')=='center': x+=(32-tw)//2
        elif e.get('align')=='right': x=32-tw-x
        if e.get('scroll') and tw>32: x=32-int(offset*(tw+32))
        for char in text:
            g,left,width=glyph_geometry(char,compact)
            for row,bits in enumerate(g):
                for col in range(left,left+width):
                    if int(bits)&(4>>col): rect(x+(col-left)*scale,y+row*scale,scale,scale,c)
            x+=(width+1)*scale
    return [(r<<16)|(g<<8)|b for r,g,b in image.getdata()]


def save_animation(frames, path):
    images=[]
    for pixels in frames[:60]:
        im=Image.new('RGB',(32,32)); im.putdata([(v>>16,(v>>8)&255,v&255) for v in pixels]); images.append(im)
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True); tmp=path.with_suffix('.tmp')
    # A shared, opaque palette reduces the Bluetooth animation payload and avoids
    # per-frame palette/disposal changes. Static images retain their original path.
    atlas=Image.new('RGB',(32,32*len(images)))
    for i,im in enumerate(images): atlas.paste(im,(0,32*i))
    palette=atlas.quantize(colors=32,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
    indexed=[im.quantize(palette=palette,dither=Image.Dither.NONE) for im in images]
    indexed[0].save(tmp,format='GIF',save_all=True,append_images=indexed[1:],duration=150,loop=0,disposal=1,optimize=False)
    os.replace(tmp,path)

def render_animation(page,states,now,pictures):
    first=render_page(page,states,now,0,pictures)
    if not any(e.get('scroll') and not e.get('hidden') for e in page.get('elements',[])): return first
    frames=[render_page(page,states,now,i/59,pictures) for i in range(60)]
    return frames if any(f!=first for f in frames) else first


def diagnostic_frames(count):
    """Move a bright square across the panel with a progress bar."""
    if count not in (2, 10, 60):
        raise ValueError("Unsupported frame count")
    frames = []
    for i in range(count):
        x = round(26 * i / (count - 1))
        frame = [0] * 1024
        for row in range(12, 18):
            start = row * 32 + x
            frame[start:start+6] = [0x00FFCC] * 6
        frame[960:961+i//2] = [0xFFAA00] * (1+i//2)
        frame[i % 32 + (i // 32)*32] = 0xFFFFFF
        frames.append(frame)
    return frames
