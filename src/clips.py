"""Makes the "same quality" clips of docs/ and compares each with its own frames before encoding. Writes results/clips.csv."""
import csv, os, re, subprocess, tempfile
from concurrent.futures import ProcessPoolExecutor
from effects import ROOT, KIND, W, H, FPS, settings, encode, frame

FRAMES = 240
ARGS = '-c:v libx264 -preset veryfast -crf 28 -threads 1 -movflags +faststart'
REDESIGNED = {'heavy': 'medium', 'normal': 'mild'}


def ssim(kind, p, path):
    cmd = ['ffmpeg', '-hide_banner', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
           '-i', path, '-lavfi', '[0]format=yuv420p[a];[a][1]ssim', '-f', 'null', '-']
    with tempfile.TemporaryFile() as log:
        ff = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=log)
        for i in range(FRAMES):
            ff.stdin.write(frame(kind, i, p)[0].tobytes())
        ff.stdin.close()
        if ff.wait():
            raise RuntimeError('ffmpeg failed')
        log.seek(0)
        return float(re.search(rb'All:([\d.]+)', log.read())[1])


def run(job):
    kind, load, version = job
    p = settings(kind, load, REDESIGNED[load] if version == 'redesigned' else None)
    path = os.path.join(ROOT, 'docs', f'quality-{kind}-{load}-{version}.mp4')
    mbps = encode(kind, p, path, ARGS, FRAMES)[0]
    return *job, round(mbps, 2), round(ssim(kind, p, path), 3)


if __name__ == '__main__':
    jobs = [(k, l, v) for k in KIND for l in REDESIGNED for v in ('untouched', 'redesigned')]
    with ProcessPoolExecutor() as ex, open(os.path.join(ROOT, 'results', 'clips.csv'), 'w', newline='') as f:
        out = csv.writer(f)
        out.writerow(['effect', 'load', 'version', 'mbps', 'ssim_to_own_source'])
        for r in ex.map(run, jobs):
            out.writerow(r)
            print(*r, sep='\t', flush=True)
