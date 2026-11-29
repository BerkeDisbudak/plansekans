"""Atölye's orthographic scene renderer. All geometry and animation are local."""
from __future__ import annotations

import functools
import json
import math
import os
import random
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw, ImageFont, ImageOps

from editorial import LOOKS

STYLES = tuple(LOOKS)
SHAPES = ('box', 'sphere', 'cylinder', 'ship', 'lock')
PILOT_OBJECTS = [
    {'shape': 'lock', 'position': [0, 0, 0], 'size': [8, 4, 1.2], 'color': '#859183'},
    {'shape': 'ship', 'position': [0, 0, .72], 'end': [0, 0, 1.2], 'size': [5, 1.5, 1.25], 'color': '#b24e36'},
]


def _color(a, b, f):
    return tuple(round(v + (w - v) * f) for v, w in zip(a, b))


def _project(p):
    x, y, z = p
    return (.87*x - .62*y, .32*x + .455*y - .94*z)


def _depth(p):
    x, y, z = p
    return .57*x + .80*y + .58*z


class Model:
    def __init__(self, complete=False):
        self.complete = complete
        self.groups = []
        self.faces = []
        self.lines = []
        self.origin = (0, 0, 0)
        self.scale = (1, 1, 1)

    def point(self, p):
        return tuple(a+b*c for a,b,c in zip(self.origin, self.scale, p))

    def face(self, points, color, shade=1, layer=0):
        self.faces.append(([self.point(p) for p in points], color, shade, layer))

    def line(self, a, b, color, width=1, layer=0):
        self.lines.append(([self.point(a),self.point(b)],color,width,layer))

    def prism(self, rim, lo, hi, color, upper=None, layer=0):
        up = upper or rim
        self.face([(x,y,hi) for x,y in up],color,1.12,layer)
        if self.complete:
            self.face([(x,y,lo) for x,y in reversed(rim)],color,.75,layer)
        for i,(x,y) in enumerate(rim):
            j = (i+1)%len(rim)
            nx,ny = rim[j]
            dx,dy = nx-x,ny-y
            d = math.hypot(dx,dy)
            if d and (self.complete or (dy*.57-dx*.80)/d > -.01):
                self.face([(x,y,lo),(nx,ny,lo),(*up[j],hi),(*up[i],hi)],
                          color,.68+.16*dy/d+.05*dx/d,layer)

    def box(self, x,y,z,w,d,h,color,layer=0):
        self.prism([(x-w/2,y-d/2),(x+w/2,y-d/2),(x+w/2,y+d/2),(x-w/2,y+d/2)],
                   z,z+h,color,layer=layer)

    def cylinder(self,x,y,z,w,d,h,color,layer=0):
        self.prism([(x+w/2*math.cos(i*math.tau/20), y+d/2*math.sin(i*math.tau/20))
                    for i in range(20)],z,z+h,color,layer=layer)

    def sphere(self):
        for row in range(8):
            for col in range(16):
                pts=[]
                for r,c in [(row,col),(row,col+1),(row+1,col+1),(row+1,col)]:
                    lat=(r/8-.5)*math.pi
                    lon=c*math.tau/16
                    pts.append((.5*math.cos(lat)*math.cos(lon),.5*math.cos(lat)*math.sin(lon),.5+.5*math.sin(lat)))
                x,y,z=(sum(v[i] for v in pts)/len(pts) for i in range(3))
                if self.complete or .57*x+.80*y+.58*(z-.5)>=-.025:
                    self.face(pts,self.tint,.83+.44*(z-.5)-.25*y)

    def ship(self):
        # Two tapered hulls give the freighter a visible waterline and flared bow.
        outline=[(-.5,-.18),(-.46,-.39),(-.32,-.48),(.29,-.48),(.42,-.32),(.5,0),
                 (.42,.32),(.29,.48),(-.32,.48),(-.46,.39),(-.5,.18)]
        keel=[(x*.88,y*.70) for x,y in outline]
        waterline=[(x*.97,y*.94) for x,y in outline]
        self.prism(keel,0,.17,'#65382f',waterline,1)
        self.prism(waterline,.17,.34,self.tint,outline,1)
        self.prism(outline,.34,.385,'#203e43',layer=1)
        self.prism([(x*.971,y*.90) for x,y in outline],.385,.405,'#bcab83',layer=1)
        colors=['#bd5535','#b7834b','#597974','#be6745','#d3a35c','#526869']
        for row in range(3):
            for col in range(4):
                x,y=-.195+col*.139,-.275+row*.275
                stacks=2 if col in (0,1,2) and (col+row)%3!=2 else 1
                for tier in range(stacks):
                    z=.405+tier*.135
                    self.box(x,y,z,.129,.253,.132,colors[(col+2*row+tier)%len(colors)],2)
                    for rib in range(1,9) if tier+1==stacks else ():
                        # Roof corrugations stay visible in the bird's-eye composition.
                        xx=x-.064+rib*.014
                        self.line((xx,y-.117,z+.134),(xx,y+.117,z+.134),'#977850',.65,2.01)
                    for rib in range(1,5):
                        xx=x-.064+rib*.026
                        self.line((xx,y+.127,z+.01),(xx,y+.127,z+.118),'#614f40',.7,2)
        self.box(-.365,0,.405,.141,.64,.26,'#e3d7bd',2)
        self.box(-.375,0,.665,.12,.61,.135,'#ebdfc1',2)
        self.box(-.375,0,.755,.125,.645,.04,'#314a4c',2)
        self.box(-.375,0,.795,.135,.67,.035,'#e6dcc6',2)
        for window in range(6):
            yy=-.252+window*.10
            self.box(-.308,yy,.702,.001,.060,.040,'#344f56',2.6)
        for x in [-.415,-.384,-.353,-.322]:
            self.box(x,.322,.502,.017,.003,.042,'#3f585d',2.6)
        self.box(-.435,0,.61,.052,.17,.25,'#a45c3a',2)
        self.box(-.435,0,.86,.055,.18,.06,'#35413c',2)
        self.line((-.37,0,.83),(-.37,0,1.15),'#f1deb0',1.4,3)
        self.line((-.386,0,1.05),(-.353,0,1.05),'#f1deb0',1.2,3)
        for side in (-1,1):
            for x in [-.459,-.27,-.1,.07,.24,.39]:
                y=side*(.38 if abs(x)>.38 else .452)
                self.line((x,y,.394),(x,y,.45),'#d7c9ab',.8,2)
        self.cylinder(.367,0,.406,.045,.10,.06,'#475856',2)

    def lock(self, level):
        self.box(0,0,-.40,1,1,.66,'#8b7760',-3)
        for j in range(9):
            xp=-.445+j*.112
            self.line((xp,.501,-.35),(xp,.501,.19),'#796751',.7,-2.91)
        # Sectional stratum and the masonry seam are parallel to the footing.
        for z in [-.30,-.055,.17]:
            self.line((-.50,.501,z),(.50,.501,z),'#a19075',1,-2.9)
        self.box(0,0,.26,1,1,.12,'#365858',-3)
        self.box(0,0,.38,.997,.72,max(.012,level-.38),'#429495',-2)
        ripple=random.Random(3279)
        for _ in range(124):
            x=ripple.uniform(-.48,.46)
            y=ripple.uniform(-.348,.348)
            ln=ripple.uniform(.005,.023)
            self.line((x,y,level+.002),(x+ln,y+.002,level+.002),
                      ripple.choice(['#72aba7','#66a9a2','#92bdb3']),.75,-1.93)
        # Upstream gate leaves meet at the mitre. Braces reveal their construction.
        for side in (-1,1):
            a=(-.464,side*.354)
            b=(-.425,0)
            if self.complete:
                # A gate leaf is a thin, closed solid when viewed from the far approach.
                rim=[a,b,(b[0]-.006,b[1]),(a[0]-.006,a[1])]
                if side > 0:
                    rim.reverse()
                self.prism(rim,.38,1.11,'#746f5e',layer=-.35)
            else:
                self.face([(*a,.38),(*b,.38),(*b,1.11),(*a,1.11)],'#746f5e',.95,-.35)
            for z in [.66,.88,1.1]:
                self.line((*a,z),(*b,z),'#a69c7f',1,-.30)
            self.line((*a,.60),(*b,1.1),'#a69c7f',1,-.30)
        for side in (-1,1):
            y=side*.426
            for i in range(12):
                x=-.5+(i+.5)/12
                self.box(x,y,.36,.0829,.149,.67,self.tint,0)
                self.box(x,y,1.03,.083,.155,.046,'#b8b6a0',0)
                if side==1:
                    self.line((x-.040,.501,.395),(x-.040,.501,1.03),'#717c71',1,.08)
            # Promenade edge and joint run continuously along the retaining wall.
            self.line((-.499,y+side*.061,1.078),(.499,y+side*.061,1.078),'#d0ccb3',1,.11)
            for j in range(8):
                x=-.45+j*.128
                self.cylinder(x,side*.395,1.078,.010,.022,.055,'#404c48',1)
        # Control house and roof, along the far service walkway.
        self.box(-.30,-.429,1.078,.102,.092,.35,'#d3bd8f',1)
        self.box(-.30,-.429,1.43,.112,.11,.025,'#99583c',1)
        self.face([(-.357,-.488,1.455),(-.243,-.488,1.455),(-.243,-.429,1.56),(-.357,-.429,1.56)],'#aa6947',.91,1.08)
        self.face([(-.357,-.429,1.56),(-.243,-.429,1.56),(-.243,-.370,1.455),(-.357,-.370,1.455)],'#b47653',1,1.09)
        self.face([(-.243,-.488,1.455),(-.243,-.370,1.455),(-.243,-.429,1.56)],'#bda982',1,1.1)
        if self.complete:
            self.face([(-.357,-.370,1.455),(-.357,-.488,1.455),(-.357,-.429,1.56)],'#bda982',1,1.1)
            self.face([(-.357,-.488,1.455),(-.357,-.370,1.455),(-.243,-.370,1.455),(-.243,-.488,1.455)],'#99583c',1,1.1)
        for x in [-.33,-.30,-.27]:
            self.box(x,-.381,1.25,.013,.004,.105,'#314b4d',1)
        for x in [.29,.40]:
            self.box(x,-.445,1.08,.018,.033,.18,'#d1ad76',1)
        for x in [-.41,-.12,.16,.43]:
            self.line((x,-.468,1.08),(x,-.468,1.48),'#3b5050',1.25,1.05)
            self.line((x,-.468,1.48),(x,-.434,1.48),'#3b5050',1.25,1.05)
            self.box(x,-.434,1.45,.009,.02,.027,'#e5c292',1.06)
        # Gauge marks on the near wall at the approach.
        for j in range(5):
            self.line((.498,.345,.49+j*.11),(.498,.362+j%2*.012,.49+j*.11),'#e4d9b2',.8,1)


def _triplet(src, default, positive=False):
    if not isinstance(src,(list,tuple)) or len(src)!=3:
        return default
    try:
        values=tuple(float(x) for x in src)
    except (ValueError,TypeError,OverflowError):
        return default
    if not all(math.isfinite(x) for x in values):
        return default
    return tuple(max(.01 if positive else -100,min(100,v)) for v in values)


def _make(objs,t,complete=False):
    m=Model(complete)
    items=[]
    for item in objs:
        if not isinstance(item,dict) or item.get('shape') not in SHAPES:
            continue
        pos=_triplet(item.get('position'),(0,0,0))
        end=_triplet(item.get('end'),pos)
        pos=tuple(a+(b-a)*t for a,b in zip(pos,end))
        size=_triplet(item.get('size'),(1,1,1),True)
        try:
            tint=ImageColor.getrgb(item.get('color','#ac7657'))
            tint='#%02x%02x%02x'%tint[:3]
        except (ValueError,TypeError,AttributeError):
            tint='#ac7657'
        items.append((item['shape'],pos,size,tint))
    for shape,m.origin,m.scale,m.tint in items:
        start_face,start_line=len(m.faces),len(m.lines)
        if shape=='box':
            m.box(0,0,0,1,1,1,m.tint)
        elif shape=='sphere':
            m.sphere()
        elif shape=='cylinder':
            m.cylinder(0,0,0,1,1,1,m.tint)
        elif shape=='ship':
            m.ship()
        elif shape=='lock':
            level=.60
            for kind,pos,_,_ in items:
                if kind=='ship' and all(abs(pos[k]-m.origin[k])<m.scale[k]/2 for k in (0,1)):
                    level=max(.39,min(1.02,(pos[2]-m.origin[2])/m.scale[2]+.037))
                    break
            m.lock(level)
        if complete:
            m.groups.append((shape,m.origin,slice(start_face,len(m.faces)),slice(start_line,len(m.lines))))
    return m


@functools.lru_cache(maxsize=100)
def _bounds(serialized):
    objs=json.loads(serialized)
    coordinates=[]
    for t in (0,1):
        m=_make(objs,t)
        for pts,*_ in m.faces+m.lines:
            coordinates.extend(_project(p) for p in pts)
    if not coordinates:
        return (-2,-1,2,1)
    return (min(x for x,_ in coordinates),min(y for _,y in coordinates),
            max(x for x,_ in coordinates),max(y for _,y in coordinates))


@functools.lru_cache(maxsize=9)
def _backdrop(w,h,style):
    if style in ("flat","vox"):
        background,grid=("#f6eee0","#e3d6c0") if style=="flat" else ("#e9ebe4","#d0d7ce")
        canvas=Image.new("RGB",(w,h),background)
        d=ImageDraw.Draw(canvas)
        step=max(23,w//20)
        for x in range(step,w,step):
            d.line((x,0,x,h),fill=grid)
        for y in range(step,h,step):
            d.line((0,y,w,y),fill=grid)
        return canvas
    if style=='diorama':
        start,end=(24,54,57),(10,30,32)
        contour=(49,77,74)
    elif style=="whatif":
        start,end=(219,240,249),(99,164,194)
        contour=(167,197,206)
    elif style=='engraving':
        start,end=(238,226,196),(217,198,157)
        contour=(202,184,150)
    else:
        start,end=(35,80,83),(24,48,65)
        contour=(77,100,91)
    canvas=Image.new('RGB',(w,h))
    d=ImageDraw.Draw(canvas)
    for y in range(h):
        d.line((0,y,w,y),fill=_color(start,end,y/max(1,h-1)))
    # Engraved contour lines in the background, kept faint to preserve the silhouette.
    for line in range(34):
        cy=(line-10)*h/17
        points=[]
        for k in range(91):
            u=k/90
            y=cy+h*(.09*math.sin(7*u+.10*line)+.035*math.cos(13*u-.10*line))
            points.append((u*w,y))
        d.line(points,fill=_color(contour,start,.52),width=1)
    if style=='miniature':
        gold=(197,160,93)
        edge=max(3,round(min(w,h)*.019))
        for dist in (edge,edge+3):
            d.rectangle((dist,dist,w-dist-1,h-dist-1),outline=gold)
        for x in range(edge+13,w-edge-10,20):
            for y in (edge+7,h-edge-8):
                d.polygon([(x-3,y),(x,y-2),(x+3,y),(x,y+2)],fill=gold)
        # Mirrored gilded leaves evoke an illuminated margin.
        unit=max(3,round(min(w,h)*.012))
        for cornerx,sx in [(edge+6,1),(w-edge-7,-1)]:
            for cornery,sy in [(edge+6,1),(h-edge-7,-1)]:
                def local(x,y):
                    return (cornerx+sx*x*unit, cornery+sy*y*unit)
                for i in range(9):
                    a=i*.53
                    cx=(3.6+a*.39)*math.cos(a)+3.4
                    cy=(3.6+a*.39)*math.sin(a)+3.4
                    d.polygon([local(cx,cy),local(cx+.24,cy-.6),local(cx+.75,cy-.72),
                               local(cx+.57,cy-.20)],fill=(163,145,89))
                for x,y,r in [(2,2,.49),(5.2,2.4,.39),(2.4,5.2,.39)]:
                    for j in range(6):
                        dx=r*.75*math.cos(j*math.tau/6)
                        dy=r*.75*math.sin(j*math.tau/6)
                        cc=local(x+dx,y+dy)
                        radius=r*unit*.50
                        d.ellipse((cc[0]-radius,cc[1]-radius,cc[0]+radius,cc[1]+radius),
                                  fill=(187,119,81))
                    cc=local(x,y)
                    d.ellipse((cc[0]-1,cc[1]-1,cc[0]+1,cc[1]+1),fill=gold)
    elif style=='engraving':
        texture=random.Random(213)
        for _ in range(w*h//24):
            x=texture.randrange(w)
            y=texture.randrange(h)
            d.point((x,y),fill=_color(canvas.getpixel((x,y)),(116,96,68),.08))
    return canvas


@functools.lru_cache(maxsize=300)
def _pigment(tint,shade,style):
    color=ImageColor.getrgb(tint)
    if style=='engraving':
        light=(.22*color[0]+.59*color[1]+.19*color[2])/255
        return _color((75,63,47),(243,229,193),min(.96,.16+light*shade))
    if style=='miniature':
        palette=[(163,69,54),(221,172,89),(44,115,110),(50,68,91),(206,193,150),(144,126,83)]
        color=min(palette,key=lambda q:sum((q[i]-color[i])**2 for i in range(3)))
    if style=="flat":
        shade=round(shade*3)/3
    if style=="vox":
        light=sum(color)/3
        if max(color)-min(color)<45:
            color=_color((57,74,66),(217,220,205),light/255)
        elif color[0]>color[2]*1.15:
            color=(224,162,55)
    return tuple(max(0,min(255,round(v*shade))) for v in color)


def camera_zoom(scene,t):
    start=scene.get("zoomFrom",1)
    return start+(scene.get("zoomTo",start)-start)*t


def fade_opacity(scene,t):
    edge=min(.45/max(1,scene["seconds"]),.3)
    fade=scene.get("fade","cut")
    return min(1,t/edge if fade in ("in","both") else 1,(1-t)/edge if fade in ("out","both") else 1)


def caption_groups(scene,portrait):
    if scene.get("captionMode")=="none":
        return []
    text=scene.get("voice") or scene.get("title") or ""
    words=text.split()
    step=3 if scene.get("captionMode")=="short" or scene.get("style")=="whatif" else 8 if portrait else 12
    return [" ".join(words[i:i+step]) for i in range(0,len(words),step)]


def media_path(scene):
    from store import DATA
    token=scene.get("mediaId","")
    if not isinstance(token,str) or len(token)!=64 or any(ch not in "0123456789abcdef" for ch in token):
        return None
    file=DATA/"images"/(token+".jpg")
    return file if file.is_file() else None


@functools.lru_cache(maxsize=8)
def media_crop(file,width,height):
    with Image.open(file) as source:
        return ImageOps.fit(source.convert("RGB"),(width,height),Image.Resampling.LANCZOS)


def _hatch(d,poly,spacing,ink):
    # Clip diagonal hatch strokes directly to each convex projected surface.
    keys=[x*.55+y for x,y in poly]
    for band in range(math.ceil(min(keys)/spacing),math.ceil(max(keys)/spacing)):
        at=band*spacing
        pts=[]
        for i,one in enumerate(poly):
            j=(i+1)%len(poly)
            a,b=keys[i],keys[j]
            if min(a,b)<=at<max(a,b):
                t=(at-a)/(b-a)
                pts.append((one[0]+t*(poly[j][0]-one[0]),one[1]+t*(poly[j][1]-one[1])))
        if len(pts)>=2:
            d.line(pts[:2],fill=ink)


def still(scene,width,height,t=0.5,transition=True):
    """Return a rendered RGB frame. Positions are base-centred with Z pointing up."""
    w,h=int(width),int(height)
    if min(w,h)<16 or max(w,h)>4096:
        raise ValueError('Görsel boyutu 16–4096 piksel arasında olmalı.')
    style=scene.get('style','diorama')
    if style not in STYLES:
        style='diorama'
    objs=scene.get('objects') or []
    if not isinstance(objs,list) or len(objs)>100:
        raise ValueError('Bir sahnede en fazla 100 nesne olabilir.')
    t=max(0,min(1,float(t)))
    model=_make(objs,t)
    left,top,right,bottom=_bounds(json.dumps(objs,sort_keys=True))
    zoom=min(w*.83/max(.01,right-left),h*.72/max(.01,bottom-top))*camera_zoom(scene,t)
    ox=w*.50-zoom*(left+right)/2
    oy=h*.50-zoom*(top+bottom)/2
    img=_backdrop(w,h,style).copy()
    if file:=media_path(scene):
        img=Image.blend(img,media_crop(file,w,h),scene.get("mediaOpacity",1))
    d=ImageDraw.Draw(img)
    def map_point(p):
        x,y=_project(p)
        return (ox+zoom*x,oy+zoom*y)
    if style=='diorama' and model.faces:
        # Contact shadow follows the scene base.
        radiusx=(right-left)*zoom*.38
        radiusy=max(.014*h,(bottom-top)*zoom*.094)
        cy=oy+bottom*zoom-radiusy*.50
        for step in range(10):
            q=1-step*.045
            d.ellipse((w*.51-radiusx*q,cy-radiusy*q,w*.51+radiusx*q,cy+radiusy*q),
                      fill=_color((21,43,44),(12,28,29),step/9))
    elements=[(pts,tint,shade,layer,False) for pts,tint,shade,layer in model.faces]
    elements.extend((pts,tint,width,layer,True) for pts,tint,width,layer in model.lines)
    elements.sort(key=lambda el:(el[3],sum(_depth(p) for p in el[0])/len(el[0])+.035*el[4]))
    pen=max(1,round(min(w,h)/780))
    for coords,tint,scalar,_,isline in elements:
        points=[map_point(p) for p in coords]
        if isline:
            d.line(points,fill=_pigment(tint,1,style),width=max(1,round(pen*scalar)))
            continue
        fill=_pigment(tint,scalar,style)
        d.polygon(points,fill=fill)
        if style=='engraving':
            ink=_color(fill,(49,45,35),.60)
            if scalar<1.08:
                _hatch(d,points,max(3,round(min(w,h)*.008)),ink)
            d.line(points+[points[0]],fill=ink,width=pen)
        elif style=='miniature':
            d.line(points+[points[0]],fill=_color(fill,(196,157,79),.42),width=pen)
        elif style in ("flat","vox"):
            d.line(points+[points[0]],fill="#183a35",width=pen)
    label=scene.get("overlay","")
    if label:
        size=max(10,round(min(w,h)*min(.044,1.46/max(1,len(label)))))
        # Vertical video: stay below the top 14% and clear of the right 12% (Shorts/Reels UI).
        x,y,right=(w*.07,h*.16,w*.85) if h>w else (w*.09,h*.085,w*.91)
        d.rounded_rectangle((x-8,y-5,right,y+size*1.55),radius=5,fill="#173234")
        d.text((x,y),label,font=_font(size),fill="#fff8e8")
    if transition and fade_opacity(scene,t)<1:
        img=Image.blend(Image.new("RGB",(w,h),"#173234"),img,fade_opacity(scene,t))
    return img


@functools.lru_cache(maxsize=8)
def _font(size):
    for name in ('C:/Windows/Fonts/segoeui.ttf','DejaVuSans.ttf'):
        try:
            return ImageFont.truetype(name,size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def _caption(frame,text):
    if not text:
        return frame
    w,h=frame.size
    d=ImageDraw.Draw(frame)
    f=_font(max(16,round(min(w,h)*.040)))
    words=str(text).split()
    lines=[]
    current=''
    for word in words:
        next_line=(current+' '+word).strip()
        if current and d.textlength(next_line,font=f)>w*(.72 if h>w else .83):
            lines.append(current)
            current=word
        else:
            current=next_line
    if current:
        lines.append(current)
    lines=lines[:3]
    y=h*(.76 if h>w else .94)-len(lines)*f.size*1.32  # vertical: above the bottom 20% UI band
    for line in lines:
        tw=d.textlength(line,font=f)
        d.rounded_rectangle(((w-tw)/2-8,y-3,(w+tw)/2+8,y+f.size+5),radius=4,fill='#173131')
        d.text((w/2,y),line,font=f,anchor='mt',fill='#fbf4df')
        y+=f.size*1.32
    return frame


def render_video(scenes,path,format,master=False):
    """Write an atomic, silent H.264 storyboard preview. Each scene lasts its specified duration."""
    if format not in ('Shorts','Belgesel'):
        raise ValueError('Format Shorts veya Belgesel olmalı.')
    if not isinstance(scenes,list) or not 1<=len(scenes)<=80:
        raise ValueError('Önizleme 1–80 sahne içermeli.')
    fps=24 if master else 12
    durations=[]
    for scene in scenes:
        try:
            seconds=float(scene['seconds'])
        except (TypeError,ValueError,KeyError):
            raise ValueError('Her sahne sayısal bir süre içermeli.') from None
        if not math.isfinite(seconds) or not .1<=seconds<=300:
            raise ValueError('Sahne süresi 0,1–300 saniye arasında olmalı.')
        durations.append(seconds)
    if sum(durations)>900:
        raise ValueError('Tek önizleme en fazla 15 dakika olabilir.')
    ffmpeg=shutil.which('ffmpeg')
    if not ffmpeg:
        raise RuntimeError('FFmpeg bulunamadı.')
    short,long=(1080,1920) if master else (432,768)
    w,h=(short,long) if format=='Shorts' else (long,short)
    target=Path(path)
    target.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as cache:
        temp=Path(cache)/'preview.mp4'
        with (Path(cache)/'encoder.log').open('w+b') as log:
            cmd=[ffmpeg,'-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{h}',
                 '-r',str(fps),'-i','pipe:0','-an','-c:v','libx264','-preset','veryfast','-crf','22',
                 '-pix_fmt','yuv420p','-movflags','+faststart',str(temp)]
            p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=log,
                               creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            try:
                elapsed=0
                written=0
                for scene,seconds in zip(scenes,durations):
                    elapsed+=seconds
                    count=max(1,round(elapsed*fps)-written)
                    written+=count
                    animated=any(isinstance(o,dict) and 'end' in o for o in scene.get('objects') or []) or scene.get("zoomFrom")!=scene.get("zoomTo") or scene.get("fade","cut")!="cut"
                    # Keep the full spoken text readable by presenting small groups over time.
                    groups=caption_groups(scene,format=="Shorts") or [""]
                    frame=None
                    prev_group=-1
                    for i in range(count):
                        group=min(len(groups)-1,i*len(groups)//count)
                        if animated or group!=prev_group:
                            frame=_caption(still(scene,w,h,i/max(1,count-1)),groups[group]).tobytes()
                        p.stdin.write(frame)
                        prev_group=group
                p.stdin.close()
                if p.wait():
                    log.seek(0)
                    raise RuntimeError('FFmpeg: '+log.read(300).decode(errors='replace'))
            finally:
                if p.poll() is None:
                    p.kill()
                    p.wait()
                p.stdin.close()
        os.replace(temp,target)
    return target
