"""Reproducible, local-only phone-photo simulation for every page in a bundle."""

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from random import Random
from subprocess import run

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab import __file__ as reportlab_file


@dataclass(frozen=True)
class Degradation:
    dpi: int
    max_rotation: float
    perspective: float
    blur: float
    shadow: float
    quality: int


LEVELS = {
    'light': Degradation(152, 1.5, 0.017, 0.45, 0.12, 66),
    'heavy': Degradation(128, 4.0, 0.045, 1.05, 0.31, 37),
}


def raster_page(path: Path, number: int, dpi: int) -> Image.Image:
    result = run(['pdftoppm', '-f', str(number), '-l', str(number), '-singlefile', '-r', str(dpi),
                  '-png', str(path)], check=True, capture_output=True)
    with Image.open(BytesIO(result.stdout)) as image:
        return image.convert('RGB')


def _stamp(image: Image.Image, label: str, rng: Random) -> Image.Image:
    sw = int(image.width * 0.205)
    sh = int(sw * 0.47)
    rgba = Image.new('RGBA', (sw, sh))
    draw = ImageDraw.Draw(rgba)
    file = Path(reportlab_file).parent / 'fonts' / 'VeraBd.ttf'
    big, small = (ImageFont.truetype(str(file), int(sw * f)) for f in (0.144, 0.082))
    color = (138, 32, 47, rng.randrange(79, 113))
    if rng.random() < 0.70:
        draw.rounded_rectangle((3, 3, sw - 4, sh - 4), radius=7, outline=color, width=max(3, sw // 50))
        draw.text((sw * 0.50, sh * 0.38), 'RECEIVED', font=big, fill=color, anchor='mm')
        draw.text((sw * 0.50, sh * 0.72), f'{label}  /  CASHLESS DESK', font=small, fill=color, anchor='mm')
    else:
        draw.ellipse((3, 3, sw - 4, sh - 4), outline=color, width=max(3, sw // 46))
        draw.text((sw * 0.50, sh * 0.38), f'{label}  SEAL', font=big, fill=color, anchor='mm')
        draw.text((sw * 0.50, sh * 0.68), 'RECEIVED', font=small, fill=color, anchor='mm')
    stamp = rgba.rotate(rng.uniform(-18, -7), resample=Image.Resampling.BICUBIC, expand=True)
    dst = image.convert('RGBA')
    dst.alpha_composite(stamp, (int(image.width * rng.uniform(0.60, 0.69)),
                               int(image.height * rng.uniform(0.42, 0.59))))
    return dst.convert('RGB')


def _perspective(image: Image.Image, cfg: Degradation, rng: Random) -> Image.Image:
    width, height = image.size
    source = np.array([(0, 0), (width, 0), (width, height), (0, height)], dtype=np.float64)
    center = source.mean(axis=0)
    angle = np.deg2rad(rng.choice((-1, 1)) * rng.uniform(cfg.max_rotation * 0.36, cfg.max_rotation))
    rotation = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
    target = (source - center) @ rotation.T + center
    target += np.array([(rng.uniform(-cfg.perspective, cfg.perspective) * width,
                        rng.uniform(-cfg.perspective, cfg.perspective) * height) for _ in source])
    margin = 0.020 * width
    target += margin - target.min(axis=0)
    shape = tuple(np.ceil(target.max(axis=0) + margin).astype(int))
    # PIL expects the inverse mapping: output corner (x,y) -> original corner (u,v).
    matrix, rhs = [], []
    for (x, y), (u, v) in zip(target, source, strict=True):
        matrix += [[x, y, 1, 0, 0, 0, -x * u, -y * u], [0, 0, 0, x, y, 1, -x * v, -y * v]]
        rhs += [u, v]
    return image.transform(shape, Image.Transform.PERSPECTIVE, np.linalg.solve(matrix, rhs),
                           Image.Resampling.BICUBIC, fillcolor=(76, 73, 73))


def _lighting(image: Image.Image, cfg: Degradation, rng: Random) -> Image.Image:
    w, h = image.size
    x = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    edge = rng.uniform(0.43, 0.81)
    direction = rng.choice((-1, 1))
    shadow = (np.tanh((x + direction * (y - 0.5) * 0.48 - edge) * 16) + 1) / 2
    glare = np.exp(-((x - 0.44) ** 2 + (y - 0.28) ** 2) * 5)
    field = 0.93 + 0.10 * glare - cfg.shadow * (0.72 * shadow + 0.28 * y)
    rgb = np.asarray(image, dtype=np.float32)
    rgb *= field[:, :, None] * np.array([1.017, 1.0, 0.965], dtype=np.float32)
    noise = np.random.default_rng(rng.getrandbits(64)).normal(0, cfg.shadow * 13, (h, w)).astype(np.float32)
    rgb += noise[:, :, None]
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))


def degrade_page(path: Path, number: int, level: str, seed_key: str, label: str, output: Path) -> None:
    cfg = LEVELS[level]
    rng = Random(seed_key)
    page = raster_page(path, number, cfg.dpi)
    page = _stamp(page, label, rng)
    page = _perspective(page, cfg, rng)
    page = _lighting(page, cfg, rng).filter(ImageFilter.GaussianBlur(cfg.blur))
    output.parent.mkdir(parents=True, exist_ok=True)
    page.save(output, format='JPEG', quality=cfg.quality, optimize=True, subsampling=2)


def downsample(path: Path, output: Path):
    with Image.open(path) as image:
        image.thumbnail((1250, 1250), Image.Resampling.LANCZOS)
        output.parent.mkdir(parents=True, exist_ok=True)
        image.save(output, format='JPEG', quality=63, optimize=True, subsampling=2)
