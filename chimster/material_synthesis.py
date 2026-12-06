"""Deterministic, neutral material-map candidates from a diffuse image.

Adapted from the owner's Foundry diffuse-to-map algorithm; uses Chimster's
existing Pillow dependency and normal generator instead of adding NumPy.
No game-native channel packing or inferred physical material properties.
"""
from dataclasses import dataclass
import math

from PIL import Image, ImageFilter
from .textures import normal_map

MAP_NAMES = ("height", "normal", "roughness", "metallic", "occlusion",
             "emissive_candidate", "light_candidate")


@dataclass(frozen=True)
class MapSettings:
    strength: float = 3.0
    detail: float = .65
    radius: float = 8.
    invert_height: bool = False
    roughness: float = .65
    roughness_variation: float = .2
    metallic: float = 0.
    emission_threshold: float = .85
    emission_softness: float = .1
    tileable: bool = False

    def validate(self):
        for name, low, high in (
            ("strength", 0, 32), ("detail", 0, 1), ("radius", .5, 32),
            ("roughness", 0, 1), ("roughness_variation", 0, 1),
            ("metallic", 0, 1), ("emission_threshold", 0, 1),
            ("emission_softness", .01, 1),
        ):
            value = getattr(self, name)
            if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
                raise ValueError("Invalid material setting: " + name)
        if type(self.invert_height) is not bool or type(self.tileable) is not bool:
            raise ValueError("Expected boolean material options")


def _clamp(x):
    return max(0., min(1., x))


def _byte(x):
    return round(255 * _clamp(x))


def _blur(image, radius, tileable):
    if not tileable:
        return image.filter(ImageFilter.GaussianBlur(radius))
    w, h = image.size
    pad = math.ceil(radius * 4)
    padded = Image.new("L", (w + 2 * pad, h + 2 * pad))
    for y in range(pad % h - h, padded.height, h):
        for x in range(pad % w - w, padded.width, w):
            padded.paste(image, (x, y))
    return padded.filter(ImageFilter.GaussianBlur(radius)).crop((pad, pad, pad+w, pad+h))


def synthesize(image, settings=MapSettings()):
    """Return aligned PNG-ready estimates; metallic is an authored constant.

    The normal map uses neutral OpenGL/+Y convention. Emission and height
    are visual candidates, not measurements; review before native mapping.
    """
    settings.validate()
    w, h = image.size
    if not (2 <= w <= 1024 and 2 <= h <= 1024):
        raise ValueError("Use a source 2–1024 pixels on each axis")
    rgb = image.convert("RGB").tobytes()
    linear = [(v/255/12.92 if v/255 <= .04045 else ((v/255+.055)/1.055)**2.4) for v in range(256)]
    lum = bytes(_byte(.2126*linear[r]+.7152*linear[g]+.0722*linear[b])
                for r,g,b in zip(rgb[::3],rgb[1::3],rgb[2::3]))
    coarse = _blur(Image.frombytes("L",(w,h),lum), settings.radius, settings.tileable).tobytes()
    height = bytearray()
    rough = bytearray()
    for l,c in zip(lum,coarse):
        relief = _clamp(.5+(l-c)*2/255)
        value = (1-settings.detail)*l/255+settings.detail*relief
        height.append(_byte(1-value if settings.invert_height else value))
        rough.append(_byte(settings.roughness+settings.roughness_variation*(abs(l-c)*4/255-.25)))
    height_image = Image.frombytes("L",(w,h),bytes(height))
    local = _blur(height_image, settings.radius, settings.tileable).tobytes()
    ao = bytes(_byte(1-min(.85,max(0,(c-v)*2/255))) for c,v in zip(local,height))
    light = bytearray()
    emissive = bytearray()
    for r,g,b in zip(rgb[::3],rgb[1::3],rgb[2::3]):
        amount = _clamp((max(r,g,b)/255-settings.emission_threshold)/settings.emission_softness)
        light.append(_byte(amount))
        emissive.extend((round(r*amount),round(g*amount),round(b*amount)))
    normal = normal_map(w,h,bytes(height),settings.strength,"opengl",settings.tileable)
    return {
        "height": height_image,
        "normal": Image.frombytes("RGBA",(w,h),normal).convert("RGB"),
        "roughness": Image.frombytes("L",(w,h),bytes(rough)),
        "metallic": Image.new("L",(w,h),_byte(settings.metallic)),
        "occlusion": Image.frombytes("L",(w,h),ao),
        "emissive_candidate": Image.frombytes("RGB",(w,h),bytes(emissive)),
        "light_candidate": Image.frombytes("L",(w,h),bytes(light)),
    }
