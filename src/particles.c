/* Reference drawer for snow, rain and confetti in a 1280x720 frame.
 * The part that matters is footprint_floor(). Everything else is ordinary
 * particle drawing with depth occlusion.
 * MIT License, see LICENSE. */
#include <math.h>

#define W 1280
#define H 720
#define FOCAL (360.0f / 0.57735027f) /* 60 degree vertical field of view */

enum { SNOW, RAIN, CONFETTI };

typedef struct {
    float box[3];   /* metres, wraps around the camera */
    float speed;    /* metres per second */
    float size;     /* metres */
    float softness; /* edge width as a fraction of the size, at most 1.8 px */
    float alpha;
    float streak;   /* seconds of motion that one raindrop covers */
    float drift;
    float tumble;
    float floor_px; /* smallest size that may be drawn, 0 = off */
} Params;

static inline float clampf(float a, float lo, float hi) { return a < lo ? lo : a > hi ? hi : a; }
static inline float wrapf(float a, float m) { return fmodf(fmodf(a, m) + m, m); }

/* Replace many tiny particles by a few that are floor_px large, so that the
 * expected covered area stays the same.
 *   size_px  projected size; raised to floor_px when smaller
 *   u        a random number in 0..1 that never changes for this particle
 *   dims     2 if both sides grow (snow, confetti), 1 if only the width grows (rain)
 * Returns a weight for alpha: 0 = do not draw. The weight fades in, so
 * particles do not pop while the camera moves. */
static inline float footprint_floor(float *size_px, float floor_px, float u, int dims) {
    if (floor_px <= 0 || *size_px >= floor_px) return 1;
    float r = *size_px / floor_px;
    float keep = dims == 2 ? r * r : r;
    *size_px = floor_px;
    return clampf((keep - u) / (0.25f * keep + 1e-6f), 0, 1);
}

/* rnd    n * 7 numbers in 0..1
 * view   4x4 column-major world-to-camera matrix, cam = camera position
 * frame  W*H*3 float BGR, changed in place
 * depth  640x360 bytes, distance in metres * 4, 255 = sky
 * stats  [0] mean covered fraction of the frame, [1] particles drawn */
void draw(int kind, int n, const float *rnd, const Params *p, const float *view, const float *cam,
          float t, float *frame, const unsigned char *depth, float *stats) {
    static const float COLOURS[6][3] = {{60, 60, 240}, {60, 205, 250}, {240, 170, 50},
                                        {90, 220, 80}, {230, 80, 190}, {245, 245, 245}};
    const float *B = p->box, *V = view;
    double cover = 0;
    int drawn = 0;
    for (int i = 0; i < n; i++) {
        const float *r = rnd + 7 * i;
        float v = p->speed * (.6f + .8f * r[3]), phase = r[4] * 6.283f;
        float x = r[0] * B[0] + p->drift * v * t;
        if (kind != RAIN) x += .0525f * p->speed * sinf(phase + t * 2.2f);
        float y = r[1] * B[1] - v * t, z = r[2] * B[2];
        float ox = cam[0] - B[0] / 2, oy = cam[1] - B[1] * .45f, oz = cam[2] - B[2] + 1;
        x = ox + wrapf(x - ox, B[0]);
        y = oy + wrapf(y - oy, B[1]);
        z = oz + wrapf(z - oz, B[2]);
        float cx = V[0] * x + V[4] * y + V[8] * z + V[12];
        float cy = V[1] * x + V[5] * y + V[9] * z + V[13];
        float cz = -(V[2] * x + V[6] * y + V[10] * z + V[14]);
        if (cz < .8f) continue;

        float k = FOCAL / cz, sx = W / 2 + cx * k, sy = H / 2 - cy * k;
        float s = p->size * (.6f + .8f * r[5]) * k;
        if (kind == RAIN) s = p->size * k * .5f;
        float a = p->alpha * clampf((B[2] - cz) / (B[2] * .25f), 0, 1) * clampf((cz - .8f) / .7f, 0, 1);
        if (kind == SNOW) a *= .55f + .45f * r[6];
        if (kind == RAIN) a *= .4f + .6f * r[6];

        float u = r[6] * 7.13f + r[4] * 3.77f;
        a *= footprint_floor(&s, p->floor_px, u - floorf(u), kind == RAIN ? 1 : 2);
        if (a <= .004f) continue;

        /* particles thinner than a pixel get fainter instead of thinner */
        if (kind == SNOW && s < .6f) { a *= s * s / .36f; s = .6f; }
        if (kind == RAIN && s < .45f) { a *= s / .45f; s = .45f; }

        float edge = .5f + clampf(p->softness * s, 0, 1.8f);
        float hx = s, hy = s, cs = 1, sn = 0, colour[3] = {250, 250, 250};
        if (kind == RAIN) {
            hy = v * p->streak * k * .5f;
            colour[0] = 225; colour[1] = 218; colour[2] = 210;
        } else if (kind == CONFETTI) {
            float turn = phase + t * (2 + 3 * r[3]) * p->tumble;
            float flip = fabsf(cosf(r[6] * 6.283f + t * (3 + 4 * r[4]) * p->tumble));
            cs = cosf(turn); sn = sinf(turn);
            hy = s * .6f * (.12f + .88f * flip);
            const float *c = COLOURS[(int)(r[5] * 5.99f)];
            for (int j = 0; j < 3; j++) colour[j] = c[j] * (.72f + .28f * flip);
        }
        float rx = (kind == CONFETTI ? hx + hy : hx) + edge, ry = (kind == CONFETTI ? hx + hy : hy) + edge + (kind == RAIN ? s : 0);
        int x0 = (int)floorf(sx - rx), x1 = (int)ceilf(sx + rx), y0 = (int)floorf(sy - ry), y1 = (int)ceilf(sy + ry);
        if (x1 < 0 || y1 < 0 || x0 >= W || y0 >= H) continue;
        if (x0 < 0) x0 = 0;
        if (y0 < 0) y0 = 0;
        if (x1 >= W) x1 = W - 1;
        if (y1 >= H) y1 = H - 1;
        drawn++;
        float zb = clampf(cz * 4, 0, 254);
        for (int py = y0; py <= y1; py++)
            for (int px = x0; px <= x1; px++) {
                if (depth[(py >> 1) * (W / 2) + (px >> 1)] < zb) continue;
                float dx = px + .5f - sx, dy = py + .5f - sy, c;
                if (kind == SNOW) {
                    c = clampf((s + edge * .5f - sqrtf(dx * dx + dy * dy)) / edge, 0, 1);
                    c = c * c * (3 - 2 * c);
                } else if (kind == RAIN) {
                    c = clampf((s + edge * .5f - fabsf(dx)) / edge, 0, 1) * clampf(1.15f - fabsf(dy) / (hy + .5f), 0, 1);
                } else {
                    c = clampf((hx + edge * .5f - fabsf(cs * dx + sn * dy)) / edge, 0, 1) *
                        clampf((hy + edge * .5f - fabsf(cs * dy - sn * dx)) / edge, 0, 1);
                }
                c *= a;
                cover += c;
                float *o = frame + 3 * (py * W + px);
                for (int j = 0; j < 3; j++) o[j] += (colour[j] - o[j]) * c;
            }
    }
    stats[0] = (float)(cover / (W * H));
    stats[1] = (float)drawn;
}
