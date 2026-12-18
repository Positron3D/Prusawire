"""Positron logo 'printed' upside down: bed on top, nozzle pointing up,
part grows downward in thick layers while the nozzle sweeps back and forth."""
import io, math, sys
import numpy as np
import cairosvg, cairocffi as cairo
from PIL import Image

W, H = int(sys.argv[1]) if len(sys.argv) > 1 else 800, int(sys.argv[2]) if len(sys.argv) > 2 else 480
OUT = sys.argv[3] if len(sys.argv) > 3 else 'positron_boot.gif'
S = H / 480.0                     # scale everything off a 480px-tall design
ORANGE = np.array([0xDE, 0x94, 0x01], np.float32)

MARK = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="20 10 680 680">
<g fill="#fff">
<polygon points="126 452.7 126 249.4 24.3 351 126 452.7"/>
<polygon points="594 249.4 594 452.7 695.7 351 594 249.4"/>
<polygon points="360 686.7 486 560.7 234 560.7 360 686.7"/>
<path d="M396.9,77.8h0c4.9,5.9,10.9,12.1,20.3,14.9,8.3,2.5,15.9,1.2,20.3,0-25.8-25.8-51.6-51.5-77.5-77.3h0c-25.8,25.8-51.6,51.5-77.5,77.3,4.5,1.2,12,2.5,20.3,0,9.4-2.8,15.3-8.9,20.3-14.9h0l-17.2,29.2c-1.3,2.3-3.8,3.7-6.5,3.7h-155.5v432h432V110.7h-155.6c-2.6,0-5-1.4-6.3-3.6l-17.3-29.3h.2ZM360,52.8l34.2,57.9h-68.5l34.2-57.9h0ZM558,128.7v396H162V128.7h131.1l-122.1,207h0l15.7,10.1,126.3-213.6c1.3-2.2,3.6-3.5,6.1-3.5h81.7c2.5,0,4.8,1.3,6.1,3.5l126.3,213.7,15.7-10.1h0l-122.1-207h131.2Z"/>
</g></svg>'''

# ---- layout -------------------------------------------------------------
LOGO = int(300 * S)                         # logo size in px
LX, LY = (W - LOGO) // 2, int(52 * S)       # logo top-left (just under the bed)
LAYER = max(6, int(round(13 * S)))          # thick layers
BED_Y0, BED_Y1 = int(30 * S), LY            # bed plate (on top - upside down)
SPEED = 34 * S                              # nozzle px per frame while printing
HOLD = 45                                   # frames to hold the finished logo

png = cairosvg.svg2png(bytestring=MARK.encode(), output_width=LOGO, output_height=LOGO)
mask = np.asarray(Image.open(io.BytesIO(png)).convert('RGBA'))[..., 3].astype(np.float32) / 255.0
mask = np.clip((mask - 0.25) / 0.5, 0, 1)

# ---- layers as extruded beads: each run in a layer is a rounded "stadium"
GAP = max(1, int(round(1.5 * S)))
def bead_mask(src):
    surf = cairo.ImageSurface(cairo.FORMAT_A8, LOGO, LOGO)
    ctx = cairo.Context(surf)
    ctx.set_source_rgba(0, 0, 0, 1)
    h = LAYER - GAP; r = h / 2
    for i in range(math.ceil(LOGO / LAYER)):
        y0, y1 = i * LAYER, min(LOGO, (i + 1) * LAYER)
        cov = src[y0:y1].mean(axis=0) > 0.45
        x = 0
        while x < LOGO:
            if cov[x]:
                x0 = x
                while x < LOGO and cov[x]: x += 1
                x1 = x
                w = max(x1 - x0, 1.5 * h)
                cx = (x0 + x1) / 2
                xa, xb = cx - w / 2, cx + w / 2
                ctx.new_sub_path()
                ctx.arc(xb - r, y0 + r, r, -math.pi / 2, math.pi / 2)
                ctx.arc(xa + r, y0 + r, r, math.pi / 2, 1.5 * math.pi)
                ctx.close_path(); ctx.fill()
            else:
                x += 1
    stride = surf.get_stride()
    a = np.ndarray((LOGO, stride), np.uint8, surf.get_data())[:, :LOGO]
    return a.astype(np.float32) / 255.0
mask = bead_mask(mask)
# soft shading across each bead (lighter top, darker bottom) - reads as round plastic
yy = np.arange(LOGO)[:, None]
t = (yy % LAYER) / max(1, LAYER - GAP)
shade = 1.08 - 0.30 * np.clip(t, 0, 1) ** 1.5
logo_rgb = np.clip(ORANGE[None, None, :] * shade[..., None], 0, 255) * np.ones((1, LOGO, 1))
logo_rgb = logo_rgb.astype(np.float32)

layers = []
for i in range(math.ceil(LOGO / LAYER)):
    y0, y1 = i * LAYER, min(LOGO, (i + 1) * LAYER)
    cols = np.where(mask[y0:y1].max(axis=0) > 0.05)[0]
    if len(cols):
        layers.append((y0, y1, cols.min(), cols.max()))

# ---- flat line-icon scene (upside down: bed on top, nozzle points up) ---
LINE = (0.91, 0.91, 0.92)
OR = (0xDE / 255, 0x94 / 255, 0x01 / 255)
def rrect(ctx, x, y, w, h, r):
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0); ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi); ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()
def stroke(ctx, w):
    ctx.set_source_rgb(*LINE); ctx.set_line_width(w); ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.stroke()
def draw_scene(ctx, nx, tip_y, glow, ly):
    lw = 7 * S
    # bed bar - the logo hangs from it; the bed lifts as layers go down
    rrect(ctx, LX - 70 * S, ly - 22 * S, LOGO + 140 * S, 18 * S, 4 * S)
    stroke(ctx, lw)
    if nx is None:
        return
    x, y = nx, tip_y + lw / 2
    s = S * 1.4
    # Positron-style 90 degree hotend: nozzle points up, heatbreak + heatsink
    # run sideways, filament comes in horizontally from the right.
    # nozzle cone + hex
    ctx.move_to(x - 9 * s, y + 13 * s); ctx.line_to(x, y); ctx.line_to(x + 9 * s, y + 13 * s)
    stroke(ctx, lw)
    rrect(ctx, x - 13 * s, y + 13 * s, 26 * s, 8 * s, 2 * s); stroke(ctx, lw)
    # heater block (with sock edge)
    rrect(ctx, x - 24 * s, y + 21 * s, 48 * s, 30 * s, 5 * s); stroke(ctx, lw)
    # horizontal heatbreak
    ctx.move_to(x + 24 * s, y + 31 * s); ctx.line_to(x + 40 * s, y + 31 * s)
    ctx.move_to(x + 24 * s, y + 41 * s); ctx.line_to(x + 40 * s, y + 41 * s)
    stroke(ctx, lw * 0.8)
    # finned heatsink
    hx, hy, hw, hh = x + 40 * s, y + 16 * s, 62 * s, 40 * s
    rrect(ctx, hx, hy, hw, hh, 4 * s); stroke(ctx, lw)
    for k in range(1, 5):
        fx = hx + hw * k / 5
        ctx.move_to(fx, hy + 7 * s); ctx.line_to(fx, hy + hh - 7 * s)
    stroke(ctx, lw * 0.6)
    # PTFE tube out to the right with orange filament inside
    tx = hx + hw
    ctx.move_to(tx, y + 31 * s); ctx.line_to(W + 10, y + 31 * s)
    ctx.move_to(tx, y + 41 * s); ctx.line_to(W + 10, y + 41 * s)
    stroke(ctx, lw * 0.6)
    ctx.rectangle(tx, y + 34 * s, W + 10 - tx, 4 * s); ctx.set_source_rgb(*OR); ctx.fill()
    # fresh plastic spot at the tip while printing
    if glow > 0.5:
        ctx.arc(x, tip_y - 1 * s, 4 * s, 0, 2 * math.pi); ctx.set_source_rgb(1, .78, .35); ctx.fill()

mini_png = cairosvg.svg2png(bytestring=MARK.replace('#fff', '#DE9401').encode(), output_width=int(32 * S), output_height=int(32 * S))
MINI = cairo.ImageSurface.create_from_png(io.BytesIO(mini_png))

def frame(done_rows, cur, rev_x, nx, tip_y, glow, ly=None):
    ly = int(round(ly))
    big = np.zeros((H + 2 * LOGO, W, 3), np.float32)
    # finished layers
    a = np.zeros((LOGO, LOGO), np.float32)
    a[:done_rows] = mask[:done_rows]
    if cur is not None:
        y0, y1, lo, hi_, direction = cur
        xs = np.arange(LOGO)[None, :]
        rev = (xs <= rev_x) if direction > 0 else (xs >= rev_x)
        a[y0:y1] = mask[y0:y1] * rev
    region = big[ly + LOGO:ly + 2 * LOGO, LX:LX + LOGO]
    col = logo_rgb.copy()
    if cur is not None:                                    # fresh plastic glows near the nozzle
        y0, y1 = cur[0], cur[1]
        d = np.abs(np.arange(LOGO) - rev_x)[None, :]
        heat = np.exp(-(d / (40 * S)) ** 2)[..., None] * 0.35
        pass
    region[:] = region * (1 - a[..., None]) + col * a[..., None]
    img = big[LOGO:LOGO + H]
    surf = cairo.ImageSurface.create_for_data(bytearray(W * H * 4), cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    draw_scene(ctx, nx, tip_y, glow, ly)
    buf = np.ndarray((H, W, 4), np.uint8, surf.get_data())
    ov = buf[..., [2, 1, 0]].astype(np.float32); oa = buf[..., 3:4].astype(np.float32) / 255
    img = img * (1 - oa) + ov            # cairo is premultiplied
    return np.clip(img, 0, 255).astype(np.uint8)

frames = []
TIP = H - int(140 * S)               # fixed nozzle tip height (nozzle only moves in X)
direction = 1
prev_x = LX + layers[0][2] - 30 * S
prev_ly = TIP - layers[0][1] + LAYER  # bed starts one layer lower, then lifts into place
for li, (y0, y1, lo, hi_) in enumerate(layers):
    ly = TIP - y1                    # bottom of this layer sits on the nozzle tip
    start, end = (lo, hi_) if direction > 0 else (hi_, lo)
    for k in range(4):               # bed lifts one layer while the nozzle repositions
        f = (k + 1) / 4
        nx = prev_x + (LX + start - prev_x) * f
        frames.append(frame(y0, None, 0, nx, TIP, 0, prev_ly + (ly - prev_ly) * f))
    n = max(2, int(abs(end - start) / SPEED))
    for k in range(n + 1):
        rx = start + (end - start) * k / n
        frames.append(frame(y0, (y0, y1, lo, hi_, direction), rx, LX + rx, TIP, 1.0, ly))
    prev_x, prev_ly = LX + end, ly
    direction *= -1
# finished: bed lifts the part clear, nozzle parks in the middle
end_ly = prev_ly
for k in range(14):
    f = (k + 1) / 14
    frames.append(frame(LOGO, None, 0, prev_x + (W / 2 - prev_x) * f, TIP, 0, end_ly - 10 * S * f))
for k in range(HOLD):
    frames.append(frame(LOGO, None, 0, W / 2, TIP, 0, end_ly - 10 * S))

print('frames', len(frames), 'layers', len(layers), 'size', W, H)
import os
if len(sys.argv) > 4:
    # PNG frame sequence for the Plymouth boot splash (every STEP-th frame)
    fdir, step = sys.argv[4], int(sys.argv[5]) if len(sys.argv) > 5 else 2
    os.makedirs(fdir, exist_ok=True)
    keep = frames[::step]
    for i, f in enumerate(keep):
        Image.fromarray(f).save(os.path.join(fdir, 'frame-%d.png' % i))
    open(os.path.join(fdir, 'count'), 'w').write(str(len(keep)))
    print('wrote', len(keep), 'frames to', fdir)
    sys.exit(0)
# GIF with one shared palette (no flicker)
pal_src = Image.fromarray(np.concatenate([frames[len(frames) // 2], frames[-1], frames[len(frames) // 4]], 0))
pal = pal_src.quantize(colors=96, method=Image.Quantize.MEDIANCUT)
gif = [Image.fromarray(f).quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
gif[0].save(OUT, save_all=True, append_images=gif[1:], duration=40, loop=0, disposal=1)
os.makedirs('frames', exist_ok=True)
Image.fromarray(frames[len(frames) // 2]).save('frames/mid.png'); Image.fromarray(frames[30]).save('frames/early.png')
Image.fromarray(frames[-1]).save('frames/final.png')
np.save('frames/count.npy', np.array([len(frames)]))
