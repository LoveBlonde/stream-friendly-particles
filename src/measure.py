"""Bitrate at fixed quality for each effect, untouched and redesigned. Writes results/bitrate.csv."""
import csv, os, sys, tempfile
from concurrent.futures import ProcessPoolExecutor
from effects import ROOT, KIND, settings, encode

FRAMES = 60
CODECS = {'x264': ('-c:v libx264 -preset veryfast -crf 23 -threads 1', '.mp4'),
          'vp9': ('-c:v libvpx-vp9 -deadline realtime -cpu-used 7 -crf 33 -b:v 0 -threads 1', '.webm')}


def run(job):
    codec, kind, load, version = job
    p = None if load == 'none' else settings(kind, load, None if version == 'untouched' else version)
    args, ext = CODECS[codec]
    with tempfile.TemporaryDirectory() as d:
        mbps, cover, drawn = encode(kind, p, os.path.join(d, 'a' + ext), args, FRAMES)
    return codec, kind, load, version, round(mbps, 2), round(100 * cover, 2), round(drawn)


if __name__ == '__main__':
    codecs = sys.argv[1:] or list(CODECS)
    jobs = [(c, k, l, v) for c in codecs for k in KIND
            for l, vs in (('none', ['-']), ('normal', ['untouched', 'mild', 'medium']), ('heavy', ['untouched', 'mild', 'medium'])) for v in vs]
    os.makedirs(os.path.join(ROOT, 'results'), exist_ok=True)
    with ProcessPoolExecutor() as ex, open(os.path.join(ROOT, 'results', 'bitrate.csv'), 'w', newline='') as f:
        out = csv.writer(f)
        out.writerow(['codec', 'effect', 'load', 'version', 'mbps', 'covered_percent', 'particles_drawn'])
        for r in ex.map(run, jobs):
            out.writerow(r)
            print(*r, sep='\t', flush=True)
