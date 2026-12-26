# stream-friendly-particles

[한국어](README.ko.md) · [Compare it yourself](https://loveblonde.github.io/stream-friendly-particles/)

Snow, rain and confetti make game streams blocky: thousands of tiny moving dots are close to the worst case for a video encoder.
This project changes **how the game draws the effect** instead of changing the encoder, and cuts the data a video needs at the same encoder quality: **about 56% for snow, 40% for confetti and 17 to 27% for rain with H.264**, and as much or more with VP9.
[See the clips and their sizes side by side.](https://loveblonde.github.io/stream-friendly-particles/)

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

The savings do not come from a worse encode. In the 4-second clips of the demo page (H.264, CRF 28), every redesigned clip is both smaller and closer to its own source frames (SSIM) than the untouched one: [results/clips.csv](results/clips.csv).
There the heavy effects save 51% (snow), 35% (confetti) and 26% (rain). Normal rain is the weakest case, at 3%.

## Picture quality

At the same 2.7 Mbit/s, the redesigned rain was preferred over the untouched effect in an informal blind test with one viewer. For snow the untouched look was preferred, and confetti was mixed.
So the main gain is data: the same scene needs much less bitrate. That matters most where bandwidth is tight, such as mobile streaming and cloud gaming.

## Limits

- Three simple test scenes, not real games. No game engine plugin yet.
- The look test had one viewer.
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

`src/clips.py` remakes the "same quality" clips. It needs 240 frames per scene (`node capture.js $s 0 240`).

## License

[MIT](LICENSE)
