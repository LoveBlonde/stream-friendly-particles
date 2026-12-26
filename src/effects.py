"""Draws the effects over the captured scene frames and encodes the result."""
import ctypes, functools, json, os, subprocess
import cv2
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H, FPS = 1280, 720, 60
KIND = {'snow': 0, 'rain': 1, 'confetti': 2}
FIELDS = ('speed', 'size', 'softness', 'alpha', 'streak', 'drift', 'tumble', 'floor_px')
_lib = ctypes.CDLL(os.path.join(ROOT, 'src', 'particles.so'))

# "normal" and "heavy" are the untouched effects.
EFFECT = {
    'snow': dict(n=9000, box=(26, 14, 26), speed=1.3, size=.02, softness=.3, alpha=.95, streak=0, drift=.25, tumble=1, floor_px=0),
    'rain': dict(n=5000, box=(26, 14, 24), speed=11, size=.012, softness=.3, alpha=.55, streak=.035, drift=.05, tumble=1, floor_px=0),
    'confetti': dict(n=2600, box=(26, 14, 24), speed=1.6, size=.05, softness=0, alpha=1, streak=0, drift=.1, tumble=1, floor_px=0),
}
HEAVY = {'snow': dict(n=30000, speed=2.6, drift=.8), 'rain': dict(n=16000, alpha=.6), 'confetti': dict(n=9000)}
# Redesigns, chosen by hand. For rain, floor_px is half the width of a streak.
REDESIGN = {
    'mild': {'snow': dict(floor_px=1.7, softness=.5), 'rain': dict(floor_px=1.0, softness=.6, streak=.05, alpha=.45),
             'confetti': dict(floor_px=2.6, softness=.4)},
    'medium': {'snow': dict(floor_px=2.3, softness=.7), 'rain': dict(floor_px=1.3, softness=.8, streak=.07, alpha=.4),
               'confetti': dict(floor_px=3.3, softness=.6)},
}


def settings(kind, load='normal', redesign=None):
    p = dict(EFFECT[kind])
    if load == 'heavy':
        p.update(HEAVY[kind])
    if redesign:
        p.update(REDESIGN[redesign][kind])
    return p


@functools.lru_cache(400)
def _scene(kind, i):
    base = os.path.join(ROOT, 'scene', 'frames', kind, f'{i:04d}')
    view = np.array(json.load(open(base + '.json')), np.float32)
    m = view.reshape(4, 4).T
    cam = (-m[:3, :3].T @ m[:3, 3]).astype(np.float32)
    return cv2.imread(base + '.jpg'), np.fromfile(base + '.dep', np.uint8), view, cam


def frame(kind, i, p):
    """Frame i with effect p (None = no effect). Returns image, covered fraction, particles drawn."""
    image, depth, view, cam = _scene(kind, i)
    if p is None:
        return image, 0., 0
    rnd = np.random.default_rng(5).random((int(p['n']), 7)).astype(np.float32)
    q = np.array([*p['box'], *(p[f] for f in FIELDS)], np.float32)
    out, stats = image.astype(np.float32), np.zeros(2, np.float32)
    ptr = lambda a: a.ctypes.data_as(ctypes.c_void_p)
    _lib.draw(KIND[kind], len(rnd), ptr(rnd), ptr(q), ptr(view), ptr(cam), ctypes.c_float(i / FPS), ptr(out), ptr(depth), ptr(stats))
    return out.clip(0, 255).astype(np.uint8), float(stats[0]), int(stats[1])


def encode(kind, p, path, args, frames):
    """Encodes with ffmpeg. Returns Mbit/s, covered fraction, particles drawn."""
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS),
           '-i', '-', '-pix_fmt', 'yuv420p', *args.split(), path]
    ff, cover, drawn = subprocess.Popen(cmd, stdin=subprocess.PIPE), [], []
    for i in range(frames):
        image, c, d = frame(kind, i, p)
        ff.stdin.write(image.tobytes())
        cover.append(c)
        drawn.append(d)
    ff.stdin.close()
    if ff.wait():
        raise RuntimeError('ffmpeg failed')
    return os.path.getsize(path) * 8 * FPS / frames / 1e6, float(np.mean(cover)), float(np.mean(drawn))
