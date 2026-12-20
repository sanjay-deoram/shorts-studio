"""Optional half-split pointer treatments. All timing is in clip seconds."""
import math
from PIL import Image, ImageDraw


def ink(h):
    pad = round(h * .35)
    size = h + 2 * pad
    im = Image.new("RGBA", (4 * size, 4 * size))
    points = [(0, 0), (0, 28), (7, 21), (12, 32), (17, 30), (12, 19), (22, 19)]
    path = [(4 * pad + x * h / 8, 4 * pad + y * h / 8) for x, y in points]
    draw = ImageDraw.Draw(im)
    draw.polygon(path, fill="#12131a")
    draw.line(path + path[:1], fill="white", width=max(2, round(h / 4)), joint="curve")
    return im.resize((size, size), Image.LANCZOS), pad


def envelope(t, start, end, fade):
    u = max(0, min(1, (t - start) / fade, (end - t) / fade))
    return u * u * (3 - 2 * u)


def effects(frame, spec, t, position, scale, camera):
    """Draw under the cursor and return camera (zoom, center x, center y)."""
    z, cx, cy = camera
    for event in spec.get("cursor_effects", []):
        start, end = event["t"], event["to"]
        if not start <= t < end:
            continue
        kind = event["type"]
        fade = min(event.get("fade", .55 if kind == "punch" else .2), (end - start) / 2)
        a = envelope(t, start, end, fade)
        x, y = position(t)
        if kind == "punch":
            tx, ty = event.get("at", position(start + fade))
            z += (event.get("zoom", 1.56) - z) * a
            cx, cy = cx + (tx - cx) * a, cy + (ty - cy) * a
        elif kind == "spotlight":
            r = max(1, round(event.get("radius", 164) * scale))
            alpha = round(185 * a)
            mask = Image.new("L", frame.size, alpha)
            gradient = Image.radial_gradient("L").resize((2*r, 2*r))
            gradient = gradient.point(lambda p: alpha * max(0, min(1, (p - 41) / 140)))
            mask.paste(gradient, (round(x * scale) - r, round(y * scale) - r))
            frame.paste((8, 8, 18, 255), (0, 0, *frame.size), mask)
        elif kind == "trail":
            overlay = Image.new("RGBA", frame.size)
            draw = ImageDraw.Draw(overlay)
            for i in range(11, 0, -1):
                px, py = position(max(start, t - i * .026))
                opacity = a * (1 - i / 12) * min(1, math.hypot(x-px, y-py) / 38)
                r = (8 - i * .55) * scale
                px, py = px * scale, py * scale
                draw.ellipse((px-r, py-r, px+r, py+r), fill=(190, 175, 255, round(199 * opacity)))
            frame.alpha_composite(overlay)
        else:
            raise ValueError(f"Unknown cursor effect {kind!r}")
    return z, cx, cy


def card_camera(event, width, height, fps):
    """Pan and zoom the finished card and wallpaper together, before stacking."""
    if not event:
        return ""
    start, end = event["t"], event["to"]
    x, y = event.get("at", [.5, .5])
    zoom = event.get("zoom", 1.5)
    fade = min(event.get("fade", .65), (end - start) / 2)
    if fade <= 0 or zoom < 1 or not (0 <= x <= 1 and 0 <= y <= 1):
        raise ValueError("Invalid card_punch timing, zoom or normalized target")
    u = f"clip(min(on/{fps}-{start},{end}-on/{fps})/{fade},0,1)"
    # Double resolution to reduce zoompan's integer crop rounding.
    return (f",scale=iw*2:ih*2,format=yuv444p,zoompan=z='1+{zoom-1}*(1-cos(PI*{u}))/2':"
            f"x='(iw-iw/zoom)*{x}':y='(ih-ih/zoom)*{y}':d=1:s={width}x{height}:fps={fps}")
