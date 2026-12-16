"""F0-03: o cenário do experimento desenhado pelo Canvas, numa janela de verdade.

Mede o tempo por quadro com 3 andares, 40 tokens e a névoa refeita a cada quadro,
pela placa de vídeo e pela CPU, e compara com o critério do ADR-0011.

Dentro desta pasta: uv run python canvas_bench.py
"""

import os
import platform
import time

os.environ["SPIKE_REAL_WINDOW"] = "1"

import pygame as pg
import spike as S

from zehenya.engine.canvas import Canvas

CRITERION_MS = 12.0  # ADR-0011: 95% dos quadros em até 12 ms
FRAMES, WARMUP = 400, 30
DARK = {1: 0.68, 2: 0.5}  # brilho dos andares de baixo (docs/14 §3)
UPPER_ALPHA = 85  # andar de cima translúcido, 33%
SHOTS = os.environ.get("BENCH_SHOTS")  # pasta para salvar uma imagem de cada caso


def token_list(hero):
    others = [
        dict(f=i % 3, p=(1100 + i * 30, 600 + i * 25), r=34, c=(120, 70, 52), n="L", e=i % 2, hp=0.5)
        for i in range(39)
    ]
    return [dict(f=None, p=hero, r=34, c=(84, 108, 131), n="I", sel=True), *others]


def token_image(cv, tk):
    r = tk["r"]
    surface = pg.Surface((r * 4, r * 4), pg.SRCALPHA)
    S.token(surface, 2 * r, 2 * r, r, tk["c"], tk["n"], 1, tk.get("e"), tk.get("sel"), tk.get("hp"))
    return cv.load(surface)


def fog(cv, image, bright, ambient):
    """Mesma névoa do experimento: máscara pequena na CPU, multiplicada pela placa."""
    blurred = pg.transform.box_blur(bright, 2)
    blurred.fill((ambient, ambient * 0.9, ambient * 0.85), special_flags=pg.BLEND_RGB_MAX)
    cv.update(image, blurred)
    cv.draw(image, multiply=True)


def frame(cv, floors, fogs, tokens, images, focus, hero):
    W, H = S.W, S.H
    cam = (min(max(hero[0], W / 2), S.MW - W / 2), min(max(hero[1], H / 2), S.MH - H / 2))
    reach = 15 * S.PX
    own = S.vis(hero, reach, S.walls[focus])
    low = {d: S.vis(hero, reach * 1.2, S.walls[focus - d]) for d in range(1, focus + 1)}
    cv.clear(S.COURO)

    def view(k):  # parte do mapa que cabe na tela com o tamanho k
        return (cam[0] - W / 2 / k, cam[1] - H / 2 / k, W / k, H / k)

    def draw_tokens(floor, d, k):
        for tk, img in zip(tokens, images, strict=True):
            if tk["f"] != floor or not S.seen(hero, focus, tk["p"], floor, own, low):
                continue
            x, y = S.proj(tk["p"], d, cam)
            size = tk["r"] * 4 * k
            shade = int(255 * k**3)
            cv.draw(img, (x - size / 2, y - size / 2, size, size), tint=(shade, shade, shade))

    for d in range(focus, 0, -1):
        floor, k = focus - d, S.sc[d]
        tint = tuple(int(255 * DARK[d] * c) for c in (0.92, 0.97, 1.0))
        cv.draw(floors[floor], src=view(k), tint=tint)
        draw_tokens(floor, d, k)
        mask = S.mask(low[d], d, cam)
        ow, oh = W / S.Q / k * S.EYE, H / S.Q / k * S.EYE
        cx = (hero[0] + S.EYE * (cam[0] - hero[0])) / S.Q
        cy = (hero[1] + S.EYE * (cam[1] - hero[1])) / S.Q
        crop = pg.Surface((int(ow), int(oh)))
        crop.blit(S.OPEN[floor + 1], (0, 0), (cx - ow / 2, cy - oh / 2, ow, oh))
        mask.blit(pg.transform.smoothscale(crop, mask.get_size()), (0, 0), special_flags=pg.BLEND_RGB_MULT)
        fog(cv, fogs[d], mask, 70)

    cv.draw(floors[focus], src=view(1))
    if focus < 2:
        cv.draw(floors[focus + 1], src=view(S.sc[-1]), alpha=UPPER_ALPHA)
    fog(cv, fogs[0], S.mask(own, 0, cam), 26)
    draw_tokens(focus, 0, 1)


def run(label, size, use_gpu, focus):
    S.W, S.H = size
    cv = Canvas(f"F0-03 · {label}", size, use_gpu=use_gpu)
    floors = [cv.load(f) for f in S.FL]
    small = pg.Surface((size[0] // S.Q, size[1] // S.Q))
    fogs = {d: cv.load(small) for d in range(3)}
    times = []
    for n in range(FRAMES + WARMUP):
        pg.event.pump()  # sem isto o Windows marca a janela como travada
        hero = (1715 - n, 735 + n)
        tokens = token_list(hero)
        tokens[0]["f"] = focus
        if n == 0:
            images = [token_image(cv, tk) for tk in tokens]
        start = time.perf_counter()
        frame(cv, floors, fogs, tokens, images, focus, hero)
        if n == WARMUP and SHOTS:
            pg.image.save(cv.snapshot(), f"{SHOTS}/{label.replace(' ', '_')}_{focus}.png")
        cv.present()
        times.append((time.perf_counter() - start) * 1000)
    cv.close()
    times = sorted(times[WARMUP:])
    p50, p95 = times[len(times) // 2], times[int(len(times) * 0.95)]
    verdict = "passa" if p95 <= CRITERION_MS else "não passa"
    print(f"{label:<22} andares={focus + 1}  mediana {p50:5.1f} ms  95% {p95:5.1f} ms  {verdict}")


print("CPU:", platform.processor(), "|", platform.platform())
for focus in (0, 1, 2):
    run("placa de vídeo 1080p", (1920, 1080), True, focus)
run("CPU 1080p", (1920, 1080), False, 2)
run("CPU 720p", (1280, 720), False, 2)
pg.quit()
