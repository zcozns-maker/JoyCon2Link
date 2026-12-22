"""Project the controller's bevels and face from local 3D coordinates."""
from functools import lru_cache
from math import sin, cos
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPolygonF, QTransform
from joycon2link.ui.view_model import rotate_vec


@lru_cache(maxsize=10)
def contour(kind):
    from .pad_art import outline_for
    return tuple((p.x(),p.y()) for p in outline_for(kind).toFillPolygon())


def project_shell(painter, kind, rect, quat, state):
    # Keep the controls readable even when the controller is upside down.
    normal = rotate_vec(quat, (0,0,1))
    pitch = 0.29 + normal[1]*0.36 + (state.trigger_l+state.trigger_r)*0.04
    yaw = -0.13 + normal[0]*0.38 + (state.trigger_r-state.trigger_l)*0.055
    cp,sp,cy,sy = cos(pitch),sin(pitch),cos(yaw),sin(yaw)
    w,h = rect.width(),rect.height()
    cx,cy0 = w/2,h/2
    thickness = min(w,h)*0.135
    lens = max(w,h)*3.5

    def point(x,y,z):
        x,y = x-cx,y-cy0
        yy,zz = y*cp-z*sp, y*sp+z*cp
        xx,zz = x*cy+zz*sy, zz*cy-x*sy
        scale = 0.87*lens/(lens+zz)
        return QPointF(cx+xx*scale,cy0+yy*scale)

    profile = contour(kind)
    painter.setPen(Qt.NoPen)
    for depth,color in ((-1.22,"#10141e"),(-1.02,"#202739"),(-0.87,"#56647b"),
                        (-0.75,"#2d3648"),(-0.32,"#171c28"),(-0.16,"#748196")):
        z = thickness*depth
        ring = QPolygonF([point(x,y,z) for x,y in profile])
        painter.setBrush(QColor(color))
        painter.drawPolygon(ring)
    # A perspective transform maps every control on the face into the same plane.
    corners = [(0,0),(w,0),(w,h),(0,h)]
    src = QPolygonF([QPointF(x,y) for x,y in corners])
    dst = QPolygonF([point(x,y,0) for x,y in corners])
    transform = QTransform()
    if QTransform.quadToQuad(src,dst,transform):
        painter.setWorldTransform(transform,True)

