"""Procedural anime effects for still drawings: fire, water, steam, smoke, embers, sizzle, drips, splashes,
ripples, heat haze, gloss shimmer, sparkles, speed lines and impact frames.

Used by cel_render.py. Every effect works on a float32 RGB frame (H x W x 3, 0-255) and is placed with fractions
of the frame, so the same spec works at any size:

  region  [x0, y0, x1, y1]   area the effect lives in (default: the whole frame)
  at      [x, y]             one point (splash, ripple, sparkle)
  points  [[x, y], ...]      several points (drip, sparkle)
  t       [start, end]       seconds inside the shot when it runs (default: the whole shot)
  strength                   0-2, default 1
  fade    [[t, k], ...]      strength multiplier over time, e.g. [[0, 0], [0.4, 1]]: a fire that catches
  over                       true: drawn above the cel layers; false: on the background drawing

`python fx.py --help` lists the effects and their options.
"""
import math

try:  # so that --help works before the packages are installed
    import cv2
    import numpy as np
except ImportError:
    cv2 = np = None

# effect name -> (drawn over the cel layers by default, short description, extra options)
EFFECTS = {
    "fire": (False, "toon flames in flat bands, rising and flickering, plus a glow; also animates fire already "
                    "drawn in the region", "light (0-0.4, warm flicker on the whole frame, default 0.12), "
                                           "style ('toon' or 'soft')"),
    "water": (False, "flowing water: the drawing ripples along a direction, with glints", "dir [dx, dy], speed, "
                                                                                       "glints (true)"),
    "heat_haze": (False, "hot air wobble above a fire or a hot stone", "-"),
    "shimmer": (False, "a gloss highlight sweeping across sauce, oil or a glossy surface", "period (s), angle (deg)"),
    "ripple": (False, "rings spreading on water from a point at time t[0]", "at [x, y]"),
    "sizzle": (False, "oil bubbles and tiny pops on a hot surface", "density"),
    "steam": (True, "soft white puffs rising out of the region", "density"),
    "smoke": (True, "grey smoke rising out of the region", "density"),
    "embers": (True, "glowing sparks rising from a fire", "density"),
    "drip": (True, "drops sliding down and falling from points", "points, period (s), length, color [r, g, b]"),
    "splash": (True, "a burst of droplets from a point at time t[0]", "at [x, y], count, color [r, g, b]"),
    "sparkle": (True, "anime four-point star glints on a glossy spot", "points, period (s)"),
    "speedlines": (True, "anime radial speed lines around a focus", "at [x, y] (focus)"),
    "impact": (True, "impact frame: two frames of white or inverted picture at time t[0]", "style ('white' or "
                                                                                           "'invert')"),
}


def smoothstep(e0, e1, x):
    x = np.clip((x - e0) / max(e1 - e0, 1e-6), 0.0, 1.0)
    return x * x * (3 - 2 * x)


def tile_noise(rng, h, w, cell):
    """Smooth value noise, 0-1, that tiles (rolls without a seam)."""
    gh, gw = max(2, math.ceil(h / cell)), max(2, math.ceil(w / cell))
    g = rng.random((gh, gw)).astype(np.float32)
    gp = np.pad(g, 2, mode="wrap")
    up = cv2.resize(gp, ((gw + 4) * cell, (gh + 4) * cell), interpolation=cv2.INTER_CUBIC)
    return up[2 * cell:(gh + 2) * cell, 2 * cell:(gw + 2) * cell]


def scroll(tex, dx, dy, out_h, out_w):
    """tex moved by (dx, dy) pixels with wrap-around, cut or tiled to out_h x out_w."""
    m = np.float32([[1, 0, dx], [0, 1, dy]])
    moved = cv2.warpAffine(tex, m, (tex.shape[1], tex.shape[0]), flags=cv2.INTER_LINEAR,
                           borderMode=cv2.BORDER_WRAP)
    reps = (math.ceil(out_h / tex.shape[0]), math.ceil(out_w / tex.shape[1]))
    return np.tile(moved, reps)[:out_h, :out_w]


def feather_box(h, w, edge=0.18):
    """1 inside, fading to 0 at the borders of an h x w box."""
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    fy = smoothstep(0, edge, y) * smoothstep(0, edge, 1 - y)
    fx = smoothstep(0, edge, x) * smoothstep(0, edge, 1 - x)
    return fy * fx


class Effect:
    def __init__(self, spec, W, H, fps, dur, seed):
        self.s = spec
        self.kind = spec["type"]
        self.W, self.H, self.fps, self.dur = W, H, fps, dur
        self.strength = self.base = float(spec.get("strength", 1.0))
        self.fade = sorted(spec.get("fade", []))
        self.over = bool(spec.get("over", EFFECTS[self.kind][0]))
        t = spec.get("t", [0.0, dur + 1.0])
        self.t0, self.t1 = float(t[0]), float(t[1]) if len(t) > 1 else dur + 1.0
        r = spec.get("region", [0, 0, 1, 1])
        self.x0, self.y0 = int(r[0] * W), int(r[1] * H)
        self.x1, self.y1 = max(self.x0 + 4, int(r[2] * W)), max(self.y0 + 4, int(r[3] * H))
        self.rw, self.rh = self.x1 - self.x0, self.y1 - self.y0
        self.rng = np.random.default_rng(seed)
        self.unit = min(W, H) / 1080.0  # sizes are tuned at 1080 wide
        getattr(self, "init_" + self.kind, lambda: None)()

    def px(self, p):
        return int(p[0] * self.W), int(p[1] * self.H)

    def apply(self, img, t):
        if not self.t0 <= t <= self.t1:
            return img
        if self.fade:
            k = self.fade[-1][1] if t >= self.fade[-1][0] else self.fade[0][1]
            for a, b in zip(self.fade, self.fade[1:]):
                if a[0] <= t < b[0]:
                    k = a[1] + (b[1] - a[1]) * (t - a[0]) / max(b[0] - a[0], 1e-6)
                    break
            if k <= 0.001:
                return img
            self.strength = self.base * k
        return getattr(self, "do_" + self.kind)(img, t - self.t0, t)

    # ---------- fire ----------
    def init_fire(self):
        s = 0.5  # flames are computed at half size and scaled up
        self.fs = s
        h, w = max(8, int(self.rh * s)), max(8, int(self.rw * s))
        self.fh, self.fw = h, w
        self.n1 = tile_noise(self.rng, h, w, max(4, int(w / 6)))
        self.n2 = tile_noise(self.rng, h, w, max(3, int(w / 14)))
        self.n3 = tile_noise(self.rng, h, w, max(4, int(w / 5)))
        y = np.linspace(0, 1, h, dtype=np.float32)[:, None]
        x = np.linspace(0, 1, w, dtype=np.float32)[None, :]
        self.fy, self.fx = np.broadcast_to(y, (h, w)), np.broadcast_to(x, (h, w))
        self.phase = self.rng.random() * 10

    def flame_field(self, t):
        h, w = self.fh, self.fw
        a = scroll(self.n1, 0, -t * h * 1.6, h, w)
        b = scroll(self.n2, 0, -t * h * 2.6, h, w)
        sway = scroll(self.n3, 0, -t * h * 0.7, h, w) - 0.5
        x = self.fx + sway * 0.18 * (1 - self.fy)
        hx = np.abs(x - 0.5) * 2 / (0.25 + 0.75 * self.fy)
        shape = np.clip(1 - hx * hx, 0, 1) * self.fy ** 0.7
        return shape * 1.35 - (0.6 * a + 0.4 * b) * 0.85

    def do_fire(self, img, lt, t):
        f = self.flame_field(lt) * self.strength
        if self.s.get("style", "toon") == "toon":
            bands = [(0.12, (225, 62, 28)), (0.30, (255, 138, 36)), (0.46, (255, 206, 84)), (0.64, (255, 248, 210))]
            col = np.zeros((self.fh, self.fw, 3), np.float32)
            alpha = np.zeros((self.fh, self.fw), np.float32)
            for thr, c in bands:
                m = f > thr
                col[m] = c
                alpha[m] = 1.0
            alpha = cv2.GaussianBlur(alpha, (0, 0), 0.8)
            col = cv2.GaussianBlur(col, (0, 0), 0.6)
        else:
            v = np.clip(f, 0, 1)
            col = np.stack([255 * np.ones_like(v), 80 + 175 * v, 30 + 200 * v ** 2], -1).astype(np.float32)
            alpha = smoothstep(0.05, 0.5, v)
        glow = cv2.GaussianBlur(np.clip(f, 0, 1), (0, 0), self.fw * 0.06)
        size = (self.rw, self.rh)
        col = cv2.resize(col, size, interpolation=cv2.INTER_LINEAR)
        alpha = cv2.resize(alpha, size, interpolation=cv2.INTER_LINEAR)[..., None]
        glow = cv2.resize(glow, size, interpolation=cv2.INTER_LINEAR)[..., None]
        out = img.copy()
        reg = out[self.y0:self.y1, self.x0:self.x1]
        # the drawn fire underneath wobbles upward too
        reg = self.displace(reg, lt, amp=4 * self.unit, up=True)
        reg = reg + glow * np.float32([255, 140, 50]) * 0.45 * self.strength
        reg = reg * (1 - alpha * 0.92) + col * alpha * 0.92
        out[self.y0:self.y1, self.x0:self.x1] = reg
        light = float(self.s.get("light", 0.12))
        if light > 0:
            fl = (math.sin(t * 13 + self.phase) * 0.5 + math.sin(t * 7.3 + 2 * self.phase) * 0.35
                  + math.sin(t * 23.1) * 0.15)
            k = light * (0.6 + 0.4 * fl)
            out *= np.float32([1 + k, 1 + k * 0.55, 1 + k * 0.1])
        return out

    def displace(self, reg, lt, amp, up=False, direction=(0.0, -1.0), speed=1.0):
        """Wobble a region of the picture with scrolling noise (feathered at the edges)."""
        h, w = reg.shape[:2]
        if not hasattr(self, "_dn"):
            self._dn = (tile_noise(self.rng, max(8, h // 2), max(8, w // 2), max(3, w // 24)),
                        tile_noise(self.rng, max(8, h // 2), max(8, w // 2), max(3, w // 24)))
        hh, ww = self._dn[0].shape
        dx, dy = (0.0, -1.0) if up else direction
        sp = lt * speed * hh * 0.8
        nx = scroll(self._dn[0], dx * sp, dy * sp, hh, ww)
        ny = scroll(self._dn[1], dx * sp, dy * sp, hh, ww)
        nx = cv2.resize(nx, (w, h)) - 0.5
        ny = cv2.resize(ny, (w, h)) - 0.5
        fe = feather_box(h, w)
        xx, yy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
        mx = xx + nx * 2 * amp * fe
        my = yy + ny * 2 * amp * fe
        return cv2.remap(reg, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

    # ---------- water, haze, shimmer, ripple ----------
    def do_water(self, img, lt, t):
        d = self.s.get("dir", [0, 1])
        n = math.hypot(d[0], d[1]) or 1.0
        out = img.copy()
        reg = out[self.y0:self.y1, self.x0:self.x1]
        reg = self.displace(reg, lt, amp=7 * self.unit * self.strength, direction=(d[0] / n, d[1] / n),
                            speed=float(self.s.get("speed", 1.0)))
        if self.s.get("glints", True):
            if not hasattr(self, "_gl"):  # thin streaks across the flow, like painted water highlights
                g = tile_noise(self.rng, max(8, self.rh // 2), max(8, self.rw // 8), max(2, self.rw // 200))
                self._gl = cv2.resize(g, (max(8, self.rw // 2), max(8, self.rh // 2)))
            hh, ww = self._gl.shape
            sp = lt * float(self.s.get("speed", 1.0)) * hh * 0.8
            g = scroll(self._gl, d[0] / n * sp, d[1] / n * sp, hh, ww)
            g = cv2.resize(g, (self.rw, self.rh))
            flick = 0.04 * math.sin(lt * 9)
            m = smoothstep(0.86 + flick, 0.90 + flick, g) * feather_box(self.rh, self.rw)
            reg = reg + m[..., None] * (255 - reg) * 0.6 * min(1.0, self.strength)
        out[self.y0:self.y1, self.x0:self.x1] = reg
        return out

    def do_heat_haze(self, img, lt, t):
        out = img.copy()
        reg = out[self.y0:self.y1, self.x0:self.x1]
        out[self.y0:self.y1, self.x0:self.x1] = self.displace(reg, lt, amp=3 * self.unit * self.strength, up=True,
                                                              speed=1.5)
        return out

    def do_shimmer(self, img, lt, t):
        period = float(self.s.get("period", 1.2))
        ang = math.radians(float(self.s.get("angle", 30)))
        p = (lt % period) / period
        h, w = self.rh, self.rw
        xx, yy = np.meshgrid(np.linspace(0, 1, w, dtype=np.float32), np.linspace(0, 1, h, dtype=np.float32))
        u = xx * math.cos(ang) + yy * math.sin(ang)
        lo, hi = min(0.0, math.sin(ang)), math.cos(ang) + max(0.0, math.sin(ang))
        pos = lo - 0.2 + (hi - lo + 0.4) * p
        band = np.exp(-((u - pos) / 0.06) ** 2) * feather_box(h, w, 0.1)
        out = img.copy()
        reg = out[self.y0:self.y1, self.x0:self.x1]
        lum = reg.mean(axis=2, keepdims=True) / 255.0
        # only shine where the drawing is already fairly bright (sauce, glaze), not on shadows
        k = band[..., None] * smoothstep(0.25, 0.6, lum) * 0.55 * self.strength
        out[self.y0:self.y1, self.x0:self.x1] = reg + (255 - reg) * k
        return out

    def do_ripple(self, img, lt, t):
        cx, cy = self.px(self.s.get("at", [0.5, 0.5]))
        out = img
        for ring in range(3):
            rt = lt - ring * 0.18
            if rt <= 0:
                continue
            r = rt * 260 * self.unit
            fade = max(0.0, 1 - rt / 1.2)
            if fade <= 0:
                continue
            over = np.zeros_like(out)
            axes = (int(r), int(r * 0.35))
            cv2.ellipse(over, (cx, cy), axes, 0, 0, 360, (255, 255, 255), max(1, int(3 * self.unit)), cv2.LINE_AA)
            over = cv2.GaussianBlur(over, (0, 0), 1.2)
            out = out + over * 0.6 * fade * self.strength
        return out

    # ---------- particles ----------
    def init_particles(self, n, life, rise):
        r = self.rng
        self.p_phase = r.random(n)
        self.p_x = r.uniform(0.1, 0.9, n)
        self.p_life = life * r.uniform(0.7, 1.3, n)
        self.p_rise = rise * r.uniform(0.7, 1.3, n)
        self.p_wig = r.uniform(0.5, 1.5, n)
        self.p_seed = r.random(n) * 10

    def init_steam(self):
        self.init_particles(int(22 * float(self.s.get("density", 1.0))), 1.8, 0.9)

    def init_smoke(self):
        self.init_particles(int(18 * float(self.s.get("density", 1.0))), 2.2, 0.8)

    def init_embers(self):
        self.init_particles(int(26 * float(self.s.get("density", 1.0))), 1.4, 1.4)

    def puffs(self, img, lt, color, opacity):
        H, W = img.shape[:2]
        layer = np.zeros((H // 4, W // 4), np.float32)
        u = 0.25
        for i in range(len(self.p_x)):
            age = ((lt / self.p_life[i]) + self.p_phase[i]) % 1.0
            x = self.x0 + self.p_x[i] * self.rw + math.sin(age * 4 * self.p_wig[i] + self.p_seed[i]) * 0.08 * self.rw
            y = self.y1 - age * self.p_rise[i] * (self.rh + 0.25 * self.H)
            rad = (0.025 + 0.07 * age) * self.W * self.strength ** 0.5
            a = 0.6 * math.sin(math.pi * age) ** 1.5
            cv2.circle(layer, (int(x * u), int(y * u)), max(1, int(rad * u)), a, -1, cv2.LINE_AA)
        layer = cv2.GaussianBlur(layer, (0, 0), self.W * u * 0.025)
        # curl the puffs into wisps with rising noise
        if not hasattr(self, "_wn"):
            hh, ww = layer.shape
            self._wn = (tile_noise(self.rng, hh, ww, max(3, ww // 10)), tile_noise(self.rng, hh, ww, max(3, ww // 10)))
        hh, ww = layer.shape
        nx = scroll(self._wn[0], 0, -lt * hh * 0.25, hh, ww) - 0.5
        ny = scroll(self._wn[1], 0, -lt * hh * 0.25, hh, ww) - 0.5
        xx, yy = np.meshgrid(np.arange(ww, dtype=np.float32), np.arange(hh, dtype=np.float32))
        layer = cv2.remap(layer, xx + nx * ww * 0.12, yy + ny * ww * 0.08, cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_CONSTANT)
        layer = cv2.resize(np.clip(layer, 0, 1), (W, H))[..., None] * opacity * min(1.5, self.strength)
        return img * (1 - layer) + np.float32(color) * layer

    def do_steam(self, img, lt, t):
        return self.puffs(img, lt, (255, 252, 246), 0.45)

    def do_smoke(self, img, lt, t):
        return self.puffs(img, lt, (120, 116, 112), 0.55)

    def do_embers(self, img, lt, t):
        H, W = img.shape[:2]
        over = np.zeros((H, W), np.float32)
        for i in range(len(self.p_x)):
            age = ((lt / self.p_life[i]) + self.p_phase[i]) % 1.0
            x = self.x0 + self.p_x[i] * self.rw + math.sin(age * 9 * self.p_wig[i] + self.p_seed[i]) * 0.05 * self.rw
            y = self.y1 - age * self.p_rise[i] * (self.rh + 0.2 * self.H)
            a = (1 - age) * (0.6 + 0.4 * math.sin(lt * 30 + self.p_seed[i]))
            cv2.circle(over, (int(x), int(y)), max(1, int(3.5 * self.unit)), a, -1, cv2.LINE_AA)
        glow = cv2.GaussianBlur(over, (0, 0), 6 * self.unit)
        k = (np.clip(over, 0, 1) + glow * 1.5)[..., None] * self.strength
        return img + k * np.float32([255, 170, 60])

    def do_sizzle(self, img, lt, t):
        q = int(lt * 15)  # new bubbles 15 times a second
        r = np.random.default_rng(int(self.p_seed0()) + q)
        n = int(22 * float(self.s.get("density", 1.0)))
        over = np.zeros(img.shape[:2], np.float32)
        for _ in range(n):
            x = int(self.x0 + r.random() * self.rw)
            y = int(self.y0 + r.random() * self.rh)
            rad = max(1, int(r.uniform(2, 7) * self.unit))
            if r.random() < 0.6:
                cv2.circle(over, (x, y), rad, 1.0, max(1, int(1.5 * self.unit)), cv2.LINE_AA)
            else:
                cv2.circle(over, (x, y), max(1, rad // 2), 1.0, -1, cv2.LINE_AA)
        k = (over * 0.75 * self.strength)[..., None]
        return img * (1 - k) + np.float32([255, 248, 225]) * k

    def p_seed0(self):
        if not hasattr(self, "_s0"):
            self._s0 = int(self.rng.integers(1, 10 ** 6))
        return self._s0

    # ---------- drops ----------
    def drop(self, over, x, y, length, rad, color):
        """A falling drop: a stretched body with a dark outline and a white highlight (toon)."""
        c = tuple(float(v) for v in color)
        dark = tuple(v * 0.55 for v in c)
        axes = (max(1, int(rad)), max(1, int(rad + length)))
        cv2.ellipse(over, (int(x), int(y)), (axes[0] + 2, axes[1] + 2), 0, 0, 360, dark + (1.0,), -1, cv2.LINE_AA)
        cv2.ellipse(over, (int(x), int(y)), axes, 0, 0, 360, c + (1.0,), -1, cv2.LINE_AA)
        cv2.circle(over, (int(x - rad * 0.35), int(y - axes[1] * 0.35)), max(1, int(rad * 0.3)),
                   (255.0, 255.0, 255.0, 1.0), -1, cv2.LINE_AA)

    def color_at(self, img, x, y):
        x = min(max(int(x), 0), img.shape[1] - 1)
        y = min(max(int(y), 0), img.shape[0] - 1)
        return img[y, x]

    def composite(self, img, over):
        a = over[..., 3:4]
        return img * (1 - a) + over[..., :3] * a

    def do_drip(self, img, lt, t):
        period = float(self.s.get("period", 0.9))
        length = float(self.s.get("length", 0.12)) * self.H
        over = np.zeros(img.shape[:2] + (4,), np.float32)
        for k, p in enumerate(self.s.get("points", [[0.5, 0.5]])):
            x, y = self.px(p)
            col = self.s.get("color") or self.color_at(img, x, y)
            ph = ((lt + k * 0.37) % period) / period
            rad = 7 * self.unit * self.strength
            if ph < 0.45:  # the drop swells
                s = ph / 0.45
                self.drop(over, x, y + rad * s, rad * 0.6 * s, rad * (0.4 + 0.6 * s), col)
            else:  # it falls and stretches
                s = (ph - 0.45) / 0.55
                self.drop(over, x, y + rad + length * s * s, rad * (0.6 + 1.8 * s), rad, col)
        return self.composite(img, over)

    def init_splash(self):
        n = int(self.s.get("count", 14))
        self.sp_v = self.rng.uniform(-1, 1, (n, 2)) * [0.9, 0.5] + [0, -1.0]
        self.sp_r = self.rng.uniform(6, 16, n)

    def do_splash(self, img, lt, t):
        if lt > 0.7:
            return img
        x0, y0 = self.px(self.s.get("at", [0.5, 0.5]))
        col = self.s.get("color") or (235, 245, 255)
        over = np.zeros(img.shape[:2] + (4,), np.float32)
        g = 2.6 * self.H
        for (vx, vy), r in zip(self.sp_v, self.sp_r):
            x = x0 + vx * lt * 0.55 * self.H * self.strength
            y = y0 + vy * lt * 0.55 * self.H * self.strength + 0.5 * g * lt * lt
            rad = r * self.unit * (1 - lt / 0.9)
            self.drop(over, x, y, rad * 0.8, max(1.0, rad), col)
        return self.composite(img, over)

    # ---------- anime accents ----------
    def star(self, over, x, y, size, rot):
        pts = []
        for k in range(8):
            ang = rot + k * math.pi / 4
            r = size if k % 2 == 0 else size * 0.18
            pts.append((x + r * math.cos(ang), y + r * math.sin(ang)))
        cv2.fillPoly(over, [np.int32(pts)], 1.0, cv2.LINE_AA)

    def do_sparkle(self, img, lt, t):
        period = float(self.s.get("period", 0.8))
        over = np.zeros(img.shape[:2], np.float32)
        for k, p in enumerate(self.s.get("points", [self.s.get("at", [0.5, 0.5])])):
            ph = ((lt + k * period * 0.45) % period) / period
            if ph > 0.5:
                continue
            s = math.sin(math.pi * ph / 0.5)
            x, y = self.px(p)
            self.star(over, x, y, 38 * self.unit * s * self.strength, ph * 2.0)
        glow = cv2.GaussianBlur(over, (0, 0), 10 * self.unit)
        k = np.clip(over + glow * 0.8, 0, 1)[..., None]
        return img * (1 - k) + np.float32([255, 253, 240]) * k

    def do_speedlines(self, img, lt, t):
        cx, cy = self.px(self.s.get("at", [0.5, 0.5]))
        r = np.random.default_rng(int(lt * self.fps / 2) + self.p_seed0())  # new lines every 2 frames
        over = np.zeros(img.shape[:2], np.float32)
        R = math.hypot(self.W, self.H)
        for _ in range(int(70 * self.strength)):
            ang = r.random() * 2 * math.pi
            r0 = R * r.uniform(0.28, 0.42)
            wdt = r.uniform(0.004, 0.012)
            p1 = (cx + R * math.cos(ang - wdt), cy + R * math.sin(ang - wdt))
            p2 = (cx + R * math.cos(ang + wdt), cy + R * math.sin(ang + wdt))
            p0 = (cx + r0 * math.cos(ang), cy + r0 * math.sin(ang))
            cv2.fillPoly(over, [np.int32([p0, p1, p2])], 1.0, cv2.LINE_AA)
        k = over[..., None] * 0.7
        return img * (1 - k) + 255 * k

    def do_impact(self, img, lt, t):
        if lt > 2.5 / self.fps:
            return img
        if self.s.get("style", "white") == "invert":
            g = img.mean(axis=2, keepdims=True)
            return np.repeat(np.where(g > 110, 20.0, 250.0), 3, axis=2).astype(np.float32)
        return img * 0.25 + 255 * 0.75


def make(specs, W, H, fps, dur, seed=0):
    out = []
    for k, s in enumerate(specs or []):
        if s.get("type") not in EFFECTS:
            raise ValueError(f"unknown effect '{s.get('type')}'; known: {', '.join(EFFECTS)}")
        out.append(Effect(s, W, H, fps, dur, seed * 101 + k))
    return out


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="List the anime effects cel_render.py can add to a shot.")
    ap.parse_args()
    print(__doc__)
    for name, (over, desc, opts) in EFFECTS.items():
        print(f"  {name:11s} {desc}.\n  {'':11s} options: {opts}. Default layer: {'over' if over else 'under'}.\n")
