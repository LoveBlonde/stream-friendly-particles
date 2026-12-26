# stream-friendly-particles

[한국어](README.ko.md) · [Compare it yourself](https://loveblonde.github.io/stream-friendly-particles/)

Snow, rain and confetti make game streams blocky: thousands of tiny moving dots are close to the worst case for a video encoder.
This is a small experiment that changes **how the game draws the effect** instead of changing the encoder.

![Heavy effects in a 2.7 Mbit/s stream. Left: untouched. Right: redesigned.](docs/compare.jpg)

*Heavy effects, 720p60 H.264 at 2.7 Mbit/s. Left: untouched. Right: redesigned.*

## The idea

A flake far from the camera covers less than a pixel or two, yet the encoder pays for each one.
So flakes that would be smaller than a limit are merged: most are not drawn, and the rest are drawn at the limit size.
The expected covered area stays the same.

```c
if (size_px < floor_px) {
    keep   = (size_px / floor_px) * (size_px / floor_px);  // covered area is preserved
    alpha *= clamp((keep - u) / (0.25 * keep), 0, 1);      // u: fixed random number per particle
    size_px = floor_px;
}
```

It runs per particle and needs no information from other particles, so it should fit in a vertex shader (not tried here).
The redesigns also soften the edges a little, and draw rain as longer, fainter streaks. See `footprint_floor()` in [src/particles.c](src/particles.c).

## Results

Mbit/s at fixed quality, 720p60, first second of three small 3D scenes made for this test.

| Effect | Load | No effect | Untouched | Mild | Medium | Extra bitrate saved (medium) |
|---|---|---|---|---|---|---|
| Snow | normal | 0.95 | 7.46 | 4.28 | 3.28 | 64% |
| Snow | heavy | 0.95 | 22.31 | 12.97 | 9.50 | 60% |
| Rain | normal | 2.74 | 6.25 | 5.46 | 5.21 | 30% |
| Rain | heavy | 2.74 | 11.53 | 9.21 | 8.38 | 36% |
| Confetti | normal | 1.07 | 5.06 | 3.48 | 3.14 | 48% |
| Confetti | heavy | 1.07 | 12.42 | 7.98 | 7.12 | 47% |

x264 `veryfast`, CRF 23. "Extra bitrate" is what the effect adds on top of the bare scene. VP9 (real-time preset) saves 40 to 68% on the heavy effects.
All numbers: [results/bitrate.csv](results/bitrate.csv).

## Does it look better? Mostly not

Fewer bits did not mean a better picture. In an informal blind test with **one viewer**, at the same bitrate:

| Compared with the untouched effect | Snow | Rain | Confetti |
|---|---|---|---|
| Heavy, medium redesign | untouched | redesigned | no preference |
| Normal, mild redesign | untouched | redesigned | untouched |

An earlier, stronger redesign lost to the untouched effect in all three scenes, but beat simply drawing fewer particles in two of three.
One viewer proves nothing either way, but this is the reason the project stops here. It may still help where bitrate matters more than the exact look, or for rain.

## Limits

- Three simple test scenes, not real games. No game engine plugin.
- Settings were picked by hand, per effect.
- Software encoders only. Hardware encoders (NVENC and others) were not tested.
- Merging small things and enlarging the rest to keep coverage is not new: see Cook et al., [Stochastic simplification of aggregate detail](https://www.researchgate.net/publication/216813648_Stochastic_simplification_of_aggregate_detail) (2007), done there to save rendering time. Adapting game graphics to the network goes back at least to Wang and Dey, [Rendering adaptation for cloud mobile gaming](https://esdat.ucsd.edu/sites/default/files/2017-06/05684144.pdf) (2010).

## Run it

Needs a C compiler, ffmpeg with libx264 and libvpx, Python 3, and Node.js.

```sh
pip install -r requirements.txt
make
cd scene && npm install && npx playwright install chromium
for s in snow rain confetti; do node capture.js $s 0 60; done
cd .. && python3 src/measure.py
```

## License

[MIT](LICENSE)
