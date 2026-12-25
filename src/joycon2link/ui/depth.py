"""Procedural controller models. Project sections at physical heights in a common camera."""
from functools import lru_cache
from math import cos, sin, pi
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QLinearGradient, QPainterPath,
                           QPen, QPolygonF, QRadialGradient, QTransform)
from .view_model import rotate_vec
from .pad_art import outline_for, control_anchors, HOT


def oval(x, y, r, ry=None):
    path = QPainterPath()
    path.addEllipse(QPointF(x, y), r, ry or r)
    return path


def box(x, y, w, h, radius):
    path = QPainterPath()
    path.addRoundedRect(QRectF(x-w/2, y-h/2, w, h), radius, radius)
    return path


def ramp(y, height, colors):
    g = QLinearGradient(0, y, 0, y+height)
    for i, color in enumerate(colors):
        g.setColorAt(i/(len(colors)-1), QColor(color))
    return g


def glow(x, y, radius, colors):
    g = QRadialGradient(x, y, radius)
    for i, color in enumerate(colors):
        g.setColorAt(i/(len(colors)-1), QColor(color))
    return g


@lru_cache(maxsize=24)
def perimeter(kind):
    path = outline_for(kind)
    length = path.length()
    return tuple(path.pointAtPercent(path.percentAtLength(i * length / 128))
                 for i in range(128))


@lru_cache(maxsize=1)
def circle():
    return tuple(QPointF(cos(i*pi/16), sin(i*pi/16)) for i in range(32))


class Model:
    def __init__(self, p, kind, rect, state, quat, solid, orbit, light=False):
        self.p, self.kind, self.state, self.solid = p, kind, state, solid
        self.joy = kind.startswith("joycon")
        self.sony = kind in ("ds4", "dualsense")
        self.sense = kind == "dualsense"
        self.ink = QColor("#453168" if light else "#d1c7ff")
        self.highlight = QColor("#7545e8") if light and not solid else HOT
        self.detail = p.worldTransform().m11() ** 2 + p.worldTransform().m12() ** 2 > 1.5
        self.w, self.h = rect.width(), rect.height()
        self.anchors = control_anchors(kind)
        self.base = p.worldTransform()
        self.planes = {}
        normal = rotate_vec(quat, (0, 0, 1))
        self.pitch = max(-.65, min(.65, -.18 + normal[1]*.38 + orbit[1]))
        self.yaw = max(-.74, min(.74, -.08 + normal[0]*.46 + orbit[0]))
        self.cx, self.cy = self.w/2, self.h/2
        self.corners = QPolygonF([rect.topLeft(), rect.topRight(), rect.bottomRight(), rect.bottomLeft()])
        self.scale = .91
        if self.solid:
            # Fit the tilted volume once. Use a common scale for every section.
            for z in (-28, 20):
                for point in self.corners:
                    x, y = self._project(point, z)
                    self.scale = min(self.scale, self.cx/max(1, abs(x)), self.cy/max(1, abs(y)))

    def _project(self, q, z):
        x, y = q.x()-self.cx, q.y()-self.cy
        y, d = y*cos(self.pitch)-z*sin(self.pitch), y*sin(self.pitch)+z*cos(self.pitch)
        x, d = x*cos(self.yaw)+d*sin(self.yaw), d*cos(self.yaw)-x*sin(self.yaw)
        scale = 1100/(1100-d)
        return x*scale, y*scale

    def plane(self, z):
        if not self.solid:
            return
        if z not in self.planes:
            out = QPolygonF()
            for q in self.corners:
                x, y = self._project(q, z)
                out.append(QPointF(self.cx+x*self.scale, self.cy+y*self.scale))
            t = QTransform()
            QTransform.quadToQuad(self.corners, out, t)
            self.planes[z] = t * self.base
        self.p.setWorldTransform(self.planes[z])

    def draw(self, path, z, paint, edge="#a4b7ca", width=.85, active=False):
        self.plane(z)
        if self.solid:
            self.p.fillPath(path, HOT if active else QColor(paint) if isinstance(paint, str) else paint)
        elif active:
            self.p.fillPath(path, self.highlight)
        if edge:
            ink = self.highlight if active or edge == HOT else QColor(edge) if self.solid else self.ink
            self.p.strokePath(path, QPen(ink, width if self.solid else max(width, 1.05)))

    def label(self, x, y, name, size, active=False):
        p = self.p
        path = QPainterPath()
        ink = self.ink if not self.solid else QColor("#eef3ff")
        if self.solid and self.sense and name in ("▲","▶","▼","◀"):
            ink = QColor("#626478")
        if self.solid and self.kind == "xbox":
            ink = QColor({"A":"#89d150","B":"#fa5357","Y":"#ffd741","X":"#50baff"}.get(name,"#eef3ff"))
        if active:
            ink = QColor("#11252c" if self.solid or self.highlight == HOT else "#ffffff")
        if name == "⌂":
            path.addPolygon(QPolygonF([QPointF(a,b) for a,b in
                ((-4,0),(0,-4),(4,0),(3,0),(3,3),(1,3),(1,1),(-1,1),(-1,3),(-3,3),(-3,0))]))
        elif name in ("▲","▶","▼","◀"):
            path.addPolygon(QPolygonF([QPointF(0,-2.5),QPointF(3,2),QPointF(-3,2)]))
            path = QTransform().rotate("▲▶▼◀".index(name)*90).map(path)
        elif name == "●":
            path = oval(0,0,3)
        else:
            strokes = {
                "A": (((-3,4),(0,-4),(3,4)),((-2,1),(2,1))),
                "B": (((-3,-4),(1,-4),(3,-2),(1,0),(-3,0),(1,0),(3,2),(1,4),(-3,4),(-3,-4)),),
                "X": (((-3,-4),(3,4)),((-3,4),(3,-4))),
                "Y": (((-3,-4),(0,0),(3,-4)),((0,0),(0,4))),
                "C": (((3,-3),(1,-4),(-2,-4),(-3,-2),(-3,2),(-2,4),(1,4),(3,3)),),
                "−": (((-4,0),(4,0)),),
                "menu": (((-4,-3),(4,-3)),((-4,0),(4,0)),((-4,3),(4,3))),
                "view": (((-3,0),(-3,-3),(2,-3)),((-1,-1),(4,-1),(4,3),(-1,3),(-1,-1))),
                "+": (((-4,0),(4,0)),((0,-4),(0,4))),
            }
            for segment in strokes[name]:
                path.moveTo(*segment[0])
                for pair in segment[1:]:
                    path.lineTo(*pair)
            t = QTransform().translate(x,y).scale(size/11,size/11)
            p.strokePath(t.map(path),QPen(ink,
                                        1.25,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
            return
        center = path.boundingRect().center()
        p.fillPath(path.translated(x-center.x(),y-center.y()),ink)

    def loft(self, points, rings):
        """Connect projected cross-sections with lit faces, back to front."""
        painter = self.p
        faces = []
        previous = None
        winding = 1 if sum(a.x()*b.y()-b.x()*a.y()
                           for a, b in zip(points, points[1:]+points[:1])) > 0 else -1
        for z, x, y, radius, value in rings:
            self.plane(z)
            ring = [self.planes[z].map(QPointF(x+q.x()*radius, y+q.y()*radius))
                    for q in points]
            if previous is not None:
                for i, c in enumerate(ring):
                    a, b, d = previous[i-1], previous[i], ring[i-1]
                    dx, dy = c.x()-d.x(), c.y()-d.y()
                    if winding * (dx*(d.y()-a.y())-dy*(d.x()-a.x())) <= 0:
                        continue
                    length = max(.001, (dx*dx+dy*dy)**.5)
                    light = .74 + .42*winding*(dx-.45*dy)/length
                    shade = int(value*light)
                    q = points[i]
                    depth = ((y+q.y()*radius-self.cy)*sin(self.pitch)+z*cos(self.pitch))*cos(self.yaw)
                    depth -= (x+q.x()*radius-self.cx)*sin(self.yaw)
                    faces.append((depth, QColor(shade, shade+3, shade+10), QPolygonF([a,b,c,d])))
            previous = ring
        painter.save()
        painter.resetTransform()
        for _, color, face in sorted(faces, key=lambda item: item[0]):
            painter.setPen(QPen(color, .75))
            painter.setBrush(color)
            painter.drawPolygon(face)
        painter.restore()

    def shell(self):
        p, k, w = self.p, self.kind, self.w
        shell = outline_for(k)
        if self.solid:
            rings = [(-28, .91, 16), (-24, .97, 49), (-19, .996, 66),
                     (-11, 1, 35), (-8, .996, 17), (-5, 1, 89), (0, 1, 61)]
            cap = QTransform().translate(self.cx*.09, self.cy*.09).scale(.91, .91)
            self.draw(cap.map(shell), -28, "#11141b", None)
            self.loft(perimeter(k), [(z, self.cx*(1-r), self.cy*(1-r), r, v)
                                     for z, r, v in rings])
        palette = {
            "ds4": ("#f7f9ff","#a6a9af","#676a71","#32353c","#17191f","#0b0d10"),
            "dualsense": ("#fdfefe","#e0e3ea","#d0d3dc","#d1d5e1","#bfc4d4","#787c89"),
            "joycon1-l": ("#45e6ff","#0baecf","#036984"),
            "joycon1-r": ("#ff8171","#f0423c","#a32126"),
            "gamecube": ("#9f9ad7","#5c61aa","#40428c","#2e326b"),
            "pro2": ("#454950","#292b30","#1f2126","#121317"),
            "xbox": ("#625f68","#383740","#23222a","#101019"),
        }
        colors = palette.get(k, ("#898e98","#474e5c","#303541","#1d2028","#11141a"))
        self.draw(shell, 0, ramp(10,self.h-15,colors), "#a4adbb", 1.3)
        if self.solid:
            p.save()
            p.setClipPath(shell)
            for x in ([28] if self.joy else [40,w-40]):
                p.fillPath(shell,glow(x,23,78,("#92ffffff","#22ffffff","#00ffffff")))
                p.fillPath(shell,glow(x,167,70,("#55000000","#00000000")))
            if k in ("ds4","gamecube","generic","pro"):
                for sign in (1,-1):
                    p.save()
                    if sign == -1:
                        p.translate(w,0)
                        p.scale(-1,1)
                    g = QLinearGradient(8,112,77,130)
                    for v, col in ((0,"#95000000"),(.12,"#40ffffff"),(.24,"#13ffffff"),
                                   (.55,"#00000000"),(.86,"#75000000"),(1,"#00000000")):
                        g.setColorAt(v,QColor(col))
                    p.fillRect(QRectF(0,0,124,self.h),g)
                    p.restore()
            p.restore()
        if k == "dualsense":
            path = QPainterPath(QPointF(100,27))
            path.lineTo(230,27)
            path.quadTo(219,74,227,83)
            path.cubicTo(257,112,278,151,295,209)
            path.lineTo(35,209)
            path.cubicTo(52,151,73,112,103,83)
            path.quadTo(111,74,100,27)
            self.draw(path.intersected(shell),1,ramp(30,110,["#414953","#090b10"]),"#737e90")
        if k in ("pro","pro2"):
            face = QPainterPath(QPointF(37,58))
            face.cubicTo(48,5,262,5,273,58)
            face.cubicTo(279,90,243,133,218,133)
            face.lineTo(92,133)
            face.cubicTo(67,133,31,90,37,58)
            self.draw(face,1,glow(158,28,128,["#494e57","#34363b","#1a1b20"]),"#15161a",.65)
        if k == "gamecube":
            for x, y, r in ((72,86,52), (248,86,52), (112,151,36), (208,151,36)):
                self.draw(oval(x,y,r),1,glow(x,y-20,r*1.6,["#676ab8","#43498e","#292c63"]),"#3e407c")
        if not self.joy:
            for side, x in enumerate((60,w-60)):
                key = ("L","R")[side]
                value = (self.state.trigger_l,self.state.trigger_r)[side]
                if k == "gamecube":
                    self.draw(box(x,35,44,12,6),-6,ramp(29,12,["#fafbff","#828094"]),
                              "#5a5973",active=key in self.state.pressed or value > 0)
                    if side:
                        self.draw(box(x,41,46,7,3),1,"#594987",active="ZR" in self.state.pressed)
                    continue
                top = 20 if self.sense else 17 if k == "pro2" else 12
                bumper_y = top + 4
                travel = min(1., max(0., value))
                # Pull the trigger toward its pivot independently of the bumper.
                if self.solid:
                    top += 3.5 * travel
                shoulder = ramp(top-8,15,["#12141a","#60646f","#090b10"])
                if k == "pro2":
                    shoulder = ramp(top-8,15,["#fff","#d7d7de","#a4a4ab"])
                self.draw(box(x,top,46,15,7),-6+travel*4,shoulder,
                          "#87909c",active=bool(value))
                self.draw(box(x,bumper_y,48,7,3),1,"#15171c","#929cab",active=key in self.state.pressed)
                if value:
                    self.draw(box(x,top-2,42*value,3,1),2,HOT,None,active=True)
                if k == "ds4":
                    self.draw(oval(x,65,41),1,glow(x,42,68,["#67686f","#32333b","#17191e"]),"#9399a4",.65)
            if self.sony:
                self.touch()
        else:
            self.rail()

    def touch(self):
        x = self.cx
        pad = box(x,46,104,56,8)
        if self.sense:
            pad = QPainterPath(QPointF(x-55,21))
            pad.lineTo(x+55,21)
            pad.quadTo(x+65,21,x+62,31)
            pad.lineTo(x+53,75)
            pad.quadTo(x+51,83,x+43,83)
            pad.lineTo(x-43,83)
            pad.quadTo(x-51,83,x-53,75)
            pad.lineTo(x-62,31)
            pad.quadTo(x-65,21,x-55,21)
            self.draw(pad,2,ramp(21,62,["#ffffff","#e3e4ed","#cfd3df"]),
                      QColor(*self.state.lightbar),1.8,"CAPTURE" in self.state.pressed)
            self.draw(box(x,127,12,3,1.5),2,"#646773","#919497",.5)
        else:
            self.draw(pad,2,ramp(18,56,["#6e7582","#191b20","#101116","#08090c"]),
                      "#b2bac8",1.2,"CAPTURE" in self.state.pressed)
            self.draw(box(x,20,92,1.6,.8),3,QColor(*self.state.lightbar),"#63bfff",.5)
        for row in range(3):
            for hole in range(6-row):
                self.draw(oval(x+(hole-(5-row)/2)*5,(89 if self.sense else 80)+row*4,1.5),2,"#08090b","#86909c",.38)
        for u,v in self.state.touches:
            # Keep the entire marker inside the rounded edge, on the
            # touch surface itself so orbiting cannot shift it off the pad.
            half_width = 54 - 8*v if self.sense else 46
            y = 27 + 50*v if self.sense else 24 + 44*v
            self.draw(oval(x+(2*u-1)*half_width, y, 3), 2, HOT, None, active=True)

    def rail(self):
        left = self.kind.endswith("-l")
        suffix = "_L" if left else "_R"
        x = self.anchors["sl"][0]
        accent = "#50d9ff" if left else "#ff7250"
        self.draw(box(x,self.cy+2,9,self.h-34,3),2,accent if "2" in self.kind else "#20242b",accent)
        for key in ("sl","sr"):
            self.draw(box(*self.anchors[key],7,32,3),4,"#20252d","#a9b3c2",
                      active=key.upper()+suffix in self.state.pressed)
        for i in range(4):
            self.draw(oval(x,self.cy-8+i*6,1.3),4,"#172129","#dce6ef",.4)
        shoulder = "L" if left else "R"
        self.draw(box(46 if left else 54,14,44,11,5),-4,"#242732","#8993a1",
                  active="Z"+shoulder in self.state.pressed)
        self.draw(box(46 if left else 54,19,46,6,3),2,"#101217","#8793a3",
                  active=shoulder in self.state.pressed)

    def button(self, x, y, r, key, glyph, direction=None):
        down = key in self.state.pressed
        if direction is not None and not self.joy and not self.sony:
            shape = QTransform().translate(x,y).rotate(direction*90).map(box(0,0,2*r,2*r,2))
        elif direction is not None and not self.joy:
            path = QPainterPath(QPointF(0, r))
            path.lineTo(-r, .18*r)
            path.lineTo(-r, -.6*r)
            path.quadTo(-r, -r, 0, -r)
            path.quadTo(r, -r, r, -.6*r)
            path.lineTo(r, .18*r)
            path.closeSubpath()
            shape = QTransform().translate(x,y).rotate(direction*90).map(path)
        elif self.sony and key in ("MINUS","PLUS"):
            shape = box(x,y,9,17,4)
        elif key in ("CAPTURE","CHAT"):
            shape = box(x,y,2*r,2*r,2.5)
        elif self.kind == "gamecube" and key in ("X", "Y"):
            shape = QTransform().translate(x,y).rotate(-12 if key == "X" else 12).map(
                box(0,0,15 if key == "X" else 29,29 if key == "X" else 15,7))
        else:
            shape = oval(x,y,r)
        pale = self.sense and key != "HOME"
        if self.solid:
            self.draw(shape.translated(0,1.2),2,"#181824","#757886" if pale else "#0c0d10",2.3)
            # Circular keycaps sit above the socket and sink on a press.
            if direction is None and key in ("A", "B", "X", "Y") and not (
                    self.kind == "gamecube" and key in ("X", "Y")):
                height = 3 if down else 7
                self.loft(circle(), [(2, x, y, r*.96, 23),
                                     (height-.5, x, y, r, 140 if pale else 54),
                                     (height, x, y, r, 182 if pale else 82)])
        colors = ["#fefeff","#e6e7f1","#c4c7d7","#edf0fb"] if pale else ["#707480","#242731","#08090c","#181a20"]
        if self.kind == "gamecube" and key in ("A","B","X","Y"):
            colors = {"A":["#53ebc2","#168d75","#006644"],
                      "B":["#ff9b9b","#ed4350","#a91525"]}.get(key,["#d2d3db","#686873","#50515f"])
        self.draw(shape,3 if down else 7,glow(x-r*.27,y-r*.72,1.65*r,colors), "#b3bccb",.8,down)
        if not glyph:
            return
        if glyph in ("○","△","□","×"):
            colors = {"○":"#ff969c","△":"#73ead4","□":"#f2a6d3","×":"#a4c8ff"}
            p = self.p
            color = QColor(colors[glyph] if self.kind=="ds4" else "#525667") if self.solid else self.ink
            if down:
                color = QColor("#11252c" if self.solid or self.highlight == HOT else "#ffffff")
            p.setPen(QPen(color,1.5))
            p.setBrush(Qt.NoBrush)
            if glyph=="○":
                p.drawEllipse(QPointF(x,y),6,6)
            elif glyph=="□":
                p.drawRect(QRectF(x-5,y-5,10,10))
            elif glyph=="△":
                p.drawPolygon(QPolygonF([QPointF(x,y-6),QPointF(x+6,y+4.5),QPointF(x-6,y+4.5)]))
            else:
                for sign in (-1,1):
                    p.drawLine(QPointF(x-5,y+5*sign),QPointF(x+5,y-5*sign))
        else:
            self.label(x,y,glyph,int(r*1.18),down)

    def stick(self, anchor, left):
        x,y = self.anchors[anchor]
        s = self.state.left if left else self.state.right
        down = ("STICK_L" if left else "STICK_R") in self.state.pressed
        r = 21 if self.joy or self.kind in ("gamecube","pro2") else 24
        edge = "#86909e"
        if "joycon2" in self.kind:
            edge = "#47daff" if left else "#ff6945"
        self.draw(oval(x,y,r+3),2,ramp(y-r,r*2,["#9ba1ac","#444853","#101115"]),edge)
        self.draw(oval(x,y,r),3,glow(x,y+8,r,["#414654","#050609"]),"#151821" if self.solid else edge)
        dx, dy = s.offset(7.)
        x += dx
        y -= dy
        r *= .78
        h = 13 if down else 18
        if self.solid:
            bx, by = self.anchors[anchor]
            self.loft(circle(), [(3, bx, by, r*.67, 20), (h-5, x, y, r*.77, 38),
                                 (h-3, x, y, r, 68), (h, x, y, r, 42)])
        self.draw(oval(x,y,r),h,ramp(y-r,r*2,["#777d89","#21252c","#15171e","#08090b"]),
                  HOT if down or not s.in_deadzone else edge,1.3)
        self.draw(oval(x,y,r*.74),h+1,glow(x,y+r*.75,r*1.6,["#4d515b","#292c32","#111215"]),
                  "#696e79",.65,down)
        if self.kind == "gamecube" and left:
            self.draw(oval(x,y,r),h+1,ramp(y-r,r*2,["#fff","#d5d6dd","#9d9da8"]),"#727580",.65,down)
            for inset in (4,8):
                self.draw(oval(x,y,r-inset),h+1,"#00ffffff","#91929a",.6)
        if self.kind == "gamecube" and not left:
            self.draw(oval(x,y,r*.78),h+1,ramp(y-r,r*2,["#fff49a","#f8bb14","#b57406"]),
                      "#bf7a12",.65,down)
            self.label(x,y,"C",12,down)
        if self.solid and self.detail:
            for i in range(36):
                u = i*pi/18
                self.p.fillPath(oval(x+r*.88*cos(u),y+r*.88*sin(u),.46),QColor("#65000000"))

    def render(self):
        self.p.save()
        self.shell()
        a = self.anchors
        for key, mark in (("minus","−"),("plus","+"),("home","⌂"),("capture","●"),("chat","C")):
            if key in a:
                if self.kind == "xbox":
                    mark = {"minus": "view", "plus": "menu", "home": "X"}.get(key,mark)
                if self.kind == "gamecube":
                    mark = ""
                self.button(*a[key], 7 if key=="home" else 6,key.upper(),
                            "" if self.sony and key in ("minus","plus") else mark)
        for name in ("cluster","face","glyphs","dpad"):
            if name not in a:
                continue
            x,y = a[name]
            if self.kind == "gamecube" and name == "face":
                for key, dx, dy, radius in (("A",0,0,17), ("B",-26,13,10), ("Y",-10,-25,9), ("X",26,-4,9)):
                    self.button(x+dx,y+dy,radius,key,key)
                continue
            arrows = name=="dpad" or (self.joy and self.kind.endswith("-l"))
            gap = 19 if self.joy else 15 if arrows else 24
            cross = arrows and not self.sony and not self.joy
            if cross:
                gap = 14
                self.draw(box(x,y,14,14,1),5,"#27292d","#404247")
                if self.kind == "xbox":
                    self.draw(oval(x,y,23),3,"#31333a","#16171b",1.5)
            keys = ("UP","RIGHT","DOWN","LEFT") if arrows else ("X","B","A","Y") if self.sony else ("X","A","B","Y")
            marks = ("▲","▶","▼","◀") if arrows else ("△","○","×","□") if self.sony else keys
            if self.kind == "xbox" and not arrows:
                keys = marks = ("Y", "B", "A", "X")
            for i,(dx,dy) in enumerate(((0,-1),(1,0),(0,1),(-1,0))):
                self.button(x+gap*dx,y+gap*dy,7 if cross else 8 if self.joy else 10 if arrows else 11,
                            keys[i],marks[i],i if arrows else None)
        if self.joy:
            self.stick("stick",self.kind.endswith("-l"))
        else:
            self.stick("left_stick", True)
            self.stick("right_stick", False)
        self.p.restore()
