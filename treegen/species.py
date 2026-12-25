"""Species library: about forty real trees and shrubs built only from the existing nodes.

Shape data (heights, trunk sizes, crown widths, branch angles, colours) come from
published descriptions of each species; how each shape was reached is in ``knowledge/product/species-library.md``.
Our own parameter sets: no other tool's presets were copied.

A species is a small spec: category, bilingual label, researched height, bark and leaf texture families, fallback
colours, a seed and a graph built by one of a few archetype builders (broadleaf chain, conifer, palm, clipped shrub,
multi-stem clump). ``species_document`` turns a spec into a full ``.askrgarden`` document, optionally bound to the
texture families under ``textures_dir``.
"""

from __future__ import annotations

import copy

from .seasons import temperate

CATEGORY_LABELS = {
    "broadleaf": {"en": "Broadleaf", "pt": "Folhosas"},
    "conifer": {"en": "Conifers", "pt": "Coníferas"},
    "palm": {"en": "Palms", "pt": "Palmeiras"},
    "swamp": {"en": "Swamp and dead", "pt": "Pântano e secas"},
    "shrub": {"en": "Shrubs and topiary", "pt": "Arbustos e topiaria"},
    "exotic": {"en": "Exotic shapes", "pt": "Formas exóticas"},
    "fern": {"en": "Ferns", "pt": "Samambaias"},
    "grass": {"en": "Grasses", "pt": "Grama"},
}

INPUT_PORT = {"branches": "parent", "space_colonization": "skeleton", "prune": "skeleton", "bend": "skeleton",
              "radius_rule": "skeleton", "wobble": "skeleton"}
VOLUME_PORT = {"space_colonization": "volume", "prune": "keep_inside"}


def _linear(hex_rgb: str) -> list[float]:
    """sRGB hex (research colours) to a linear RGBA factor."""
    h = hex_rgb.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(round(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4, 4))
    return out + [1.0]


def _curve(*pts, domain: str = "along_parent") -> dict:
    return {"curve": [list(p) for p in pts], "domain": domain}


def _var(value: float, variance: float) -> dict:
    return {"value": value, "variance": variance}


# ---- archetype builders ------------------------------------------------------------------------------------------
# Each returns a graph description: the skeleton chain [(id, type, params)], volumes [(id, params, [target ids])],
# the leaves params (None = leafless), which chain node feeds the leaves and the bark, mesher params, and side
# chains (extra trunks with their own bark mesher, e.g. cypress knees or a palm crownshaft).


def _g(chain, leaves, volumes=(), leaves_from=None, bark=None, foliage=None, side=()) -> dict:
    return {"chain": list(chain), "leaves": leaves, "volumes": list(volumes), "leaves_from": leaves_from,
            "bark": bark or {}, "foliage": foliage or {}, "side": list(side)}


def _merge(defaults: dict, given: dict | None) -> dict:
    out = dict(defaults)
    out.update(given or {})
    return out


def broadleaf(trunk, levels, leaves, radius=None, bend=None, colonize=None, extra=(), bark=None, foliage=None,
              leaves_from=None) -> dict:
    """Decurrent or excurrent broadleaf: trunk, then one ``branches`` node per level (limbs, boughs, twigs...),
    optionally a space-colonized crown, a bend, then the pipe-model radius rule."""
    chain = [("trunk", "trunk", _merge({"wobble": 0.05, "flare": 0.5, "flare_height": 1.0}, trunk))]
    names = ("limbs", "boughs", "twigs", "shoots")
    for i, lv in enumerate(levels):
        lv = dict(lv)
        chain.append((lv.pop("id", names[i]), "branches",
                      _merge({"segments": 8 if i == 0 else 5, "wobble": 0.12}, lv)))
    volumes = []
    if colonize:
        vol, grow = colonize
        chain.append(("grow", "space_colonization", grow))
        volumes.append(("crown", vol, ["grow"]))
    chain += list(extra)
    if bend:
        chain.append(("droop", "bend", bend))
    if radius:
        chain.append(("radius", "radius_rule", _merge({"exponent": 2.3, "min_tip_radius": 0.005}, radius)))
    return _g(chain, leaves, volumes, leaves_from, bark, foliage)


def conifer(trunk, whorls, sprigs, leaves, radius=None, bend=None, bark=None, foliage=None) -> dict:
    """Excurrent conifer: a straight leader with whorled branches whose length follows the crown outline."""
    chain = [("trunk", "trunk", _merge({"wobble": 0.02, "segments": 30, "tip_radius_ratio": 0.03, "flare": 0.4,
                                         "flare_height": 1.2}, trunk)),
             ("whorls", "branches", _merge({"placement": "whorled", "per_whorl": 5, "limit_to_parent_rest": False,
                                            "length_of_parent": 0, "radius_ratio": 0.3, "segments": 7,
                                            "wobble": 0.08}, whorls))]
    if sprigs:
        chain.append(("sprigs", "branches", _merge({"placement": "alternate", "angle": 55, "radius_ratio": 0.5,
                                                    "segments": 3, "up_bend": 0, "min_radius": 0.003}, sprigs)))
    if bend:
        chain.append(("shape", "bend", bend))
    if radius:
        chain.append(("radius", "radius_rule", _merge({"exponent": 2.1, "min_tip_radius": 0.004}, radius)))
    return _g(chain, _merge({"orientation": "face_up", "tip_cluster": 1, "angle": 45}, leaves),
              bark=_merge({"length_resolution": 1.5}, bark),
              foliage=_merge({"card": "cross"}, foliage))


def palm(trunk, fronds, leaves, bend=None, radius=None, crownshaft=None, bark=None, foliage=None) -> dict:
    """Unbranched stem(s) with a spiral rosette of fronds at the tip; each frond carries a row of frond cards."""
    chain = [("trunk", "trunk", _merge({"wobble": 0.03, "segments": 24, "tip_radius_ratio": 0.75, "flare": 0.6,
                                         "flare_height": 0.8}, trunk))]
    if bend:
        chain.append(("curve", "bend", _merge({"select": "level_0"}, bend)))
    chain.append(("fronds", "branches", _merge({"placement": "spiral", "range_start": 0.985, "range_end": 1.0,
                                                "position_jitter": 0, "limit_to_parent_rest": False,
                                                "length_of_parent": 0, "radius_ratio": 0.22,
                                                "tip_radius_ratio": 0.3, "segments": 10, "wobble": 0.03,
                                                "up_bend": 0}, fronds)))
    if radius:
        chain.append(("radius", "radius_rule", _merge({"exponent": 2.3, "min_tip_radius": 0.004}, radius)))
    side = []
    if crownshaft:
        # a second, coincident stem: hair-thin below, wider than the trunk at the top, meshed in its own colour
        shaft_trunk = {k: trunk[k] for k in ("length", "base_radius") if k in trunk}
        side.append({"chain": [("shaft", "trunk", _merge({"wobble": 0, "flare": 0, "segments": 24,
                                                          "tip_radius_ratio": 1.0}, shaft_trunk)),
                               ("shaft_shape", "radius_rule", {"min_tip_radius": 0.001, "taper": crownshaft["taper"],
                                                               "scale": crownshaft["scale"]})],
                     "material": ("crownshaft", crownshaft["color"])})
    return _g(chain, _merge({"placement": "random", "range_start": 0.12, "range_end": 0.98, "angle": 0,
                             "orientation": "face_up", "tilt": 8, "tip_cluster": 0}, leaves),
              bark=_merge({"radial_segments_min": 3, "radial_segments_max": 14}, bark),
              foliage=_merge({"crown_amount": 0.3}, foliage), side=side)


def clipped(shape, size, center, stems, grow, leaves, profile=None, prune=None, bark=None, foliage=None) -> dict:
    """Topiary: short stems, a crown grown by space colonization inside a volume, then pruned to the same volume."""
    vol = {"shape": shape, "size": size, "center": center}
    if profile:
        vol["profile"] = profile
    chain = [("stems", "trunk", _merge({"wobble": 0.05, "flare": 0, "segments": 8, "tip_radius_ratio": 0.4},
                                        stems)),
             ("grow", "space_colonization", _merge({"bias_strength": 0.05, "start_at": 0.2, "tip_radius": 0.003,
                                                    "max_iterations": 600}, grow)),
             ("clip", "prune", _merge({"inside_fraction": 0.85}, prune)),
             ("radius", "radius_rule", {"exponent": 2.4, "min_tip_radius": 0.003})]
    return _g(chain, _merge({"select": "not_trunk", "range_start": 0.4, "tip_cluster": 2, "orientation": "face_out",
                             "angle": 50}, leaves), [("shape", vol, ["grow", "clip"])],
              bark=_merge({"radial_segments_min": 3, "radial_segments_max": 6}, bark),
              foliage=_merge({"crown_amount": 0.85}, foliage))


# ---- species specs -----------------------------------------------------------------------------------------------


def _sp(category, en, pt, height, bark, bark_hex, leaf, leaf_hex, seed, graph, tile=1.0, leaf_rough=0.6,
        translucency=0.35, lods=None) -> dict:
    """``lods``: detail per LOD (None = the tree_output default 1, 0.5, 0.2)."""
    return {"category": category, "label": {"en": en, "pt": pt}, "height_m": height, "bark": bark, "leaf": leaf,
            "bark_color": _linear(bark_hex), "leaf_color": _linear(leaf_hex) if leaf_hex else None, "seed": seed,
            "graph": graph, "tile_size_m": tile, "leaf_roughness": leaf_rough, "translucency": translucency,
            "lods": lods}


def _tr(length, radius, tip, **kw) -> dict:
    """Trunk params: height (m), base radius (m), tip radius ratio."""
    return {"length": length, "base_radius": radius, "tip_radius_ratio": tip, **kw}


def _lv(count, start, end, angle, length=0.0, lop=0.0, rr=0.5, up=15.0, grav=10.0, free=False, **kw) -> dict:
    """One ``branches`` level: count per parent, range on the parent, angle, absolute + relative length, radius
    ratio, bend up / gravity; ``free`` lifts the "shorter near the parent tip" limit."""
    d = {"count": count, "range_start": start, "range_end": end, "angle": angle, "length": length,
         "length_of_parent": lop, "radius_ratio": rr, "up_bend": up, "gravity": grav, **kw}
    if free:
        d["limit_to_parent_rest"] = False
    return d


def _lf(count, size, **kw) -> dict:
    """Leaves: count per stem, card size (m)."""
    return {"count": count, "size": size, **kw}


def _vol(shape, size, center, **kw) -> dict:
    return {"shape": shape, "size": list(size), "center": list(center), **kw}


def _grow(attractors, step, influence=9.0, kill=1.8, start_at=0.4, **kw) -> dict:
    return {"attractors": attractors, "step": step, "influence_radius": influence, "kill_radius": kill,
            "start_at": start_at, **kw}


V, C = _var, _curve
# the foot of an old tree: roots that stand out, and a trunk that is not a pipe
FOOT = {"root_flare": 2.6, "root_flare_ridges": 3, "root_flare_pinch": 0.75,
        "root_flare_height": 0.2, "trunk_relief": 0.2}
SHRUB_LODS = [1.0, 0.6, 0.35]  # clipped shapes stay crisp at the lowest LOD

SPECIES: dict[str, dict] = {
    # ---- broadleaf ---------------------------------------------------------------------------------------------
    "english_oak": _sp(
        "broadleaf", "English oak", "Carvalho-inglês", 22, "bark_oak", "#5E5448", "twig_oak", "#4C7A2E", 1101,
        broadleaf(_tr(V(7.5, 0.5), 0.65, 0.45, wobble=0.08, flare=0.6, flare_height=1.5),
                  [_lv(V(9, 1), 0.36, 1.0, C((0, 86), (1, 28)), V(13, 2), rr=0.8, up=60, grav=30, free=True,
                       placement="random", tip_radius_ratio=0.3, wobble=0.25, wobble_frequency=0.35, segments=12),
                   _lv(V(8, 2), 0.2, 0.98, 50, lop=C((0, 0.5), (1, 0.25)), rr=0.55, up=20, grav=15,
                       tip_radius_ratio=0.25, wobble=0.2),
                   _lv(V(7, 2), 0.15, 1.0, 45, lop=C((0, 0.4), (1, 0.2)), up=10, placement="alternate",
                       segments=4)],
                  _lf(V(11, 3), V(0.95, 0.15), range_start=0.3, tip_cluster=3),
                  bark=FOOT),
        tile=0.9),
    "mango": _sp(
        "broadleaf", "Mango", "Mangueira", 25, "bark_oak", "#4A4038", "twig_mango", "#2F6B2A", 1102,
        broadleaf(_tr(5, 0.55, 0.55, wobble=0.08, flare=0.3),
                  [_lv(5, 0.7, 1.0, C((0, 45), (1, 35)), V(6, 1), rr=0.75, up=15, grav=5, free=True,
                       tip_radius_ratio=0.4)],
                  _lf(0, V(1.25, 0.2), select="not_trunk", density=7, range_start=0.3, tip_cluster=3),
                  colonize=(_vol("ellipsoid", (10, 10.5, 10), (0, 14.3, 0)),
                            _grow(1800, 0.8, 9, 1.8, 0.3, bias_strength=0.1, tip_radius=0.012)), bark=FOOT)),
    "strangler_fig": _sp(
        "broadleaf", "Strangler fig", "Figueira mata-pau", 20, "bark_smooth_grey", "#8C857A", "twig_fig", "#3B7A34",
        1103,
        broadleaf(_tr(5, 0.8, 0.6, wobble=0.1, flare=0.9, flare_height=2.2),
                  [_lv(V(5, 1), 0.6, 1.0, C((0, 72), (1, 55)), V(13, 2), rr=0.65, up=15, grav=10, free=True,
                       placement="random", tip_radius_ratio=0.35, wobble=0.15, segments=12)],
                  _lf(0, V(1.2, 0.2), select="not_trunk", density=6, range_start=0.4, tip_cluster=3),
                  colonize=(_vol("ellipsoid", (17, 4.5, 17), (0, 12.5, 0)),
                            _grow(3000, 0.8, 10, 2.0, 0.25, bias_strength=0.05, tip_radius=0.012)),
                  extra=[("roots", "branches", _lv(4, 0.3, 0.9, 100, V(6, 1.2), rr=0.2, up=0, grav=180, free=True,
                                                   select="level_1", tip_radius_ratio=0.6, wobble=0.05))],
                  leaves_from="grow",
                  bark={"root_flare": 5.5, "root_flare_ridges": 4, "root_flare_pinch": 0.9, "root_flare_height": 0.45,
                        "trunk_relief": 0.4, "trunk_relief_lumps": 5})),
    "baobab": _sp(
        "broadleaf", "Baobab", "Baobá", 18, "bark_baobab", "#8A7566", "twig_kapok", "#5F8F3A", 1104,
        broadleaf(_tr(10, 2.5, 0.75, wobble=0.04, flare=0.1, flare_height=1.5, segments=24,
                      radius_profile=[[0, 1.0], [0.2, 1.06], [0.5, 1.1], [0.8, 0.86], [1, 0.55]]),
                  [_lv(V(13, 2), 0.84, 1.0, C((0.84, 82), (1, 25)), V(8, 1.5), rr=0.34, up=30, grav=0, free=True,
                       placement="random", tip_radius_ratio=0.2, wobble=0.25, wobble_frequency=0.5, segments=6),
                   _lv(5, 0.3, 1.0, 45, lop=0.4, rr=0.4, up=25, grav=0, wobble=0.3),
                   _lv(5, 0.2, 1.0, 40, lop=0.5, up=10, grav=5, segments=3)],
                  _lf(6, V(0.85, 0.15), range_start=0.4, tip_cluster=4),
                  bark={"root_flare": 0.8, "root_flare_ridges": 4, "root_flare_height": 0.2, "trunk_relief": 0.16,
                        "trunk_relief_lumps": 7}),
        tile=1.5),
    "jacaranda": _sp(
        "broadleaf", "Blue jacaranda", "Jacarandá-mimoso", 12, "bark_oak", "#7C6F63", "twig_jacaranda", "#8F6BC9",
        1105,
        broadleaf(_tr(4.6, 0.28, 0.6, lean_angle=6, wobble=0.12, flare=0.4),
                  [_lv(5, 0.7, 1.0, C((0, 38), (1, 28)), V(7.5, 1), rr=0.75, up=10, grav=30, free=True,
                       tip_radius_ratio=0.3, wobble=0.25, segments=10),
                   _lv(7, 0.25, 1.0, 50, lop=C((0, 0.5), (1, 0.3)), up=15, grav=15, placement="opposite"),
                   _lv(8, 0.2, 1.0, 45, lop=0.4, up=5, grav=15, segments=4)],
                  _lf(6, V(0.8, 0.13), tip_cluster=3), bark=FOOT)),
    "yellow_ipe": _sp(
        "broadleaf", "Yellow ipe", "Ipê-amarelo", 8, "bark_oak", "#7A7468", "twig_ipe", "#F2C21A", 1106,
        broadleaf(_tr(4, 0.2, 0.5, wobble=0.06),
                  [_lv(6, 0.55, 1.0, C((0, 62), (1, 42)), V(4.6, 0.6), rr=0.7, up=25, grav=5, free=True,
                       placement="opposite", tip_radius_ratio=0.3, wobble=0.2, segments=7),
                   _lv(6, 0.3, 1.0, 45, lop=0.45, up=20, grav=0, placement="opposite", wobble=0.25),
                   _lv(4, 0.3, 1.0, 40, lop=0.4, up=15, grav=0, segments=3)],
                  _lf(4, V(0.62, 0.1), range_start=0.45, tip_cluster=5), bark=FOOT)),
    "acacia_umbrella": _sp(
        "broadleaf", "Umbrella thorn acacia", "Acácia-guarda-chuva", 9, "bark_oak", "#4B4038", "twig_acacia",
        "#7C9A3C", 1107,
        broadleaf(_tr(3.2, 0.25, 0.6, lean_angle=4, wobble=0.08),
                  [_lv(5, 0.8, 1.0, C((0, 35), (1, 30)), 6.5, rr=0.8, up=0, grav=35, free=True,
                       placement="alternate", tip_radius_ratio=0.3, wobble=0.15, segments=10)],
                  _lf(0, V(0.75, 0.12), select="not_trunk", density=9, range_start=0.3, orientation="face_up",
                      tilt=15, tip_cluster=2),
                  colonize=(_vol("cylinder", (7.2, 2.2, 7.2), (0, 6.4, 0)),
                            _grow(1800, 0.45, 10, 1.8, 0.5, bias_strength=0.0, tip_radius=0.006)), bark=FOOT)),
    "maple_autumn": _sp(
        "broadleaf", "Autumn maple", "Bordo de outono", 28, "bark_oak", "#6B5F55", "twig_maple_autumn", "#C8401E",
        1108,
        broadleaf(_tr(25, 0.45, 0.05, wobble=0.04),
                  [_lv(20, 0.2, 0.97, C((0, 62), (1, 30)), lop=C((0, 0.42), (0.4, 0.40), (1, 0.12)), up=30, grav=8,
                       placement="opposite", tip_radius_ratio=0.2, wobble=0.15),
                   _lv(6, 0.2, 1.0, 45, lop=0.45, up=20, grav=8, placement="opposite"),
                   _lv(5, 0.2, 1.0, 40, lop=0.4, up=10, placement="opposite", segments=3)],
                  _lf(8, V(0.95, 0.15), tip_cluster=2), bark=FOOT)),
    "cherry_blossom": _sp(
        "broadleaf", "Japanese cherry blossom", "Cerejeira-japonesa", 8, "bark_birch", "#6B3B2E",
        "twig_cherry", "#F6C8D8", 1109,
        broadleaf(_tr(2.7, 0.2, 0.6, lean_angle=5, wobble=0.1, flare=0.4),
                  [_lv(5, 0.7, 1.0, C((0, 50), (1, 35)), V(5, 0.6), rr=0.7, up=25, grav=25, free=True,
                       tip_radius_ratio=0.3, wobble=0.2),
                   _lv(7, 0.2, 1.0, 45, lop=C((0, 0.5), (1, 0.3)), up=15, grav=20),
                   _lv(8, 0.2, 1.0, 40, lop=0.35, up=5, grav=15, segments=4)],
                  _lf(11, V(0.55, 0.09), range_start=0.1, tip_cluster=2), bark=FOOT)),
    "weeping_willow": _sp(
        "broadleaf", "Weeping willow", "Salgueiro-chorão", 22, "bark_oak", "#6A5E50", "strand_willow", "#8DB04A", 1110,
        broadleaf(_tr(7.5, 0.45, 0.55, lean_angle=8, wobble=0.1, flare=0.5),
                  [_lv(5, 0.7, 1.0, C((0, 28), (1, 15)), V(11, 1.5), rr=0.7, up=20, grav=26, free=True,
                       tip_radius_ratio=0.25, wobble=0.15, segments=10),
                   _lv(9, 0.25, 1.0, 45, lop=0.35, up=15, grav=10),
                   _lv(9, 0.15, 1.0, 50, V(9, 2), rr=0.4, up=0, grav=120, free=True, tip_radius_ratio=0.3,
                       wobble=0.05, segments=10)],
                  _lf(0, V(0.95, 0.15), density=2.2, range_start=0.05, orientation="follow_stem", angle=14,
                      tip_cluster=1), bark={**FOOT, "length_resolution": 1.2, "radial_falloff": 0.9},
                  bend={"direction": "gravity", "strength": 120})),
    "lombardy_poplar": _sp(
        "broadleaf", "Lombardy poplar", "Choupo-lombardo", 25, "bark_oak", "#6E665C", "twig_birch", "#5F8A3A", 1111,
        broadleaf(_tr(24, 0.45, 0.04, wobble=0.02, flare=0.3),
                  [_lv(64, 0.05, 0.98, C((0, 24), (1, 12)), C((0, 4.2), (0.6, 3.6), (1, 1.2)), rr=0.3, up=10,
                       grav=0, free=True, tip_radius_ratio=0.2, wobble=0.1, segments=5),
                   _lv(6, 0.2, 1.0, 30, lop=0.4, up=10, grav=0, segments=3)],
                  _lf(9, V(0.75, 0.12), tip_cluster=2), bark=FOOT)),
    "silver_birch": _sp(
        "broadleaf", "Silver birch", "Bétula", 20, "bark_birch", "#E8E4DC", "twig_birch", "#5B8F35", 1112,
        broadleaf(_tr(18.5, 0.17, 0.06, lean_angle=3, wobble=0.05, flare=0.3),
                  [_lv(20, 0.28, 0.97, C((0, 60), (1, 30)), lop=C((0, 0.3), (0.6, 0.22), (1, 0.08)), rr=0.45,
                       up=25, grav=10),
                   _lv(10, 0.25, 1.0, 35, lop=C((0, 0.7), (1, 0.4)), rr=0.45, up=0, grav=70, free=True, segments=6)],
                  _lf(15, V(0.5, 0.09), tip_cluster=2, orientation="face_out", tilt=35)), tile=0.7),
    "olive": _sp(
        "broadleaf", "Olive", "Oliveira", 7, "bark_olive", "#7A756C", "twig_olive", "#6A7F4A", 1113,
        broadleaf(_tr(2.5, 0.32, 0.6, wobble=0.3, wobble_frequency=0.6, lean_angle=8, flare=1.0, flare_height=0.8),
                  [_lv(5, 0.6, 1.0, C((0, 45), (1, 35)), V(3.8, 0.6), rr=0.7, up=25, grav=10, free=True,
                       tip_radius_ratio=0.3, wobble=0.35, wobble_frequency=0.5, segments=10),
                   _lv(7, 0.2, 1.0, 45, lop=0.5, up=15, grav=15, wobble=0.25),
                   _lv(8, 0.2, 1.0, 40, lop=0.4, up=5, grav=20, segments=3)],
                  _lf(11, V(0.45, 0.08), tip_cluster=2),
                  bark={"root_flare": 2.6, "root_flare_ridges": 3, "root_flare_pinch": 0.75, "root_flare_height": 0.4,
                        "trunk_relief": 0.5, "trunk_relief_lumps": 4}), tile=0.6),
    "beech": _sp(
        "broadleaf", "European beech", "Faia-europeia", 30, "bark_smooth_grey", "#8E8A82", "twig_beech", "#4A8030",
        1114,
        broadleaf(_tr(27, 0.6, 0.08, wobble=0.03, flare=0.5, flare_height=1.8),
                  [_lv(18, 0.2, 0.95, C((0, 75), (1, 35)), lop=C((0, 0.5), (0.5, 0.42), (1, 0.12)), rr=0.5,
                       up=25, grav=12, tip_radius_ratio=0.2, wobble=0.15, segments=10, limit_to_parent_rest=False),
                   _lv(8, 0.15, 1.0, 55, lop=0.45, up=5, grav=10, placement="alternate"),
                   _lv(8, 0.2, 1.0, 60, lop=0.35, up=0, grav=5, placement="alternate", segments=3)],
                  _lf(9, V(1.05, 0.16), orientation="face_up", tilt=22, tip_cluster=2), bark={**FOOT, "length_resolution": 1.5, "radial_falloff": 0.8})),
    "rubber_tree_kapok": _sp(
        "broadleaf", "Kapok", "Sumaúma", 50, "bark_smooth_grey", "#8A8E74", "twig_kapok", "#3E7A30", 1115,
        broadleaf(_tr(43, 1.0, 0.3, flare=0.6, flare_height=9, wobble=0.02, segments=30),
                  [_lv(16, 0.62, 0.98, C((0, 86), (1, 70)), C((0, 23), (1, 14)), rr=0.4, up=18, grav=6, free=True,
                       placement="whorled", per_whorl=4, tip_radius_ratio=0.25, wobble=0.12, segments=12),
                   _lv(6, 0.3, 1.0, 50, lop=0.4, up=30, grav=5),
                   _lv(6, 0.2, 1.0, 45, lop=0.35, up=10, segments=3)],
                  _lf(12, V(1.6, 0.22), orientation="face_up", tip_cluster=3),
                  bark={"root_flare": 12, "root_flare_ridges": 3, "root_flare_pinch": 1.0, "root_flare_height": 0.24,
                        "radial_segments_max": 36, "radial_falloff": 0.8, "length_resolution": 1.5}), tile=1.5),
    "embauba": _sp(
        "broadleaf", "Embauba (trumpet tree)", "Embaúba", 12, "bark_smooth_grey", "#8C8F7A", "twig_embauba",
        "#4F8A3A", 1116,
        broadleaf(_tr(9, 0.13, 0.45, wobble=0.03, flare=0.3),
                  [_lv(10, 0.5, 0.92, C((0, 72), (1, 50)), V(3.2, 0.4), rr=0.6, up=55, grav=0, free=True,
                       placement="whorled", per_whorl=4, tip_radius_ratio=0.5, wobble=0.05),
                   _lv(2, 0.9, 1.0, 35, V(0.9, 0.2), rr=0.7, up=20, grav=0, free=True, placement="opposite",
                       tip_radius_ratio=0.6, segments=3)],
                  _lf(0, V(1.15, 0.15), select="all", orientation="face_up", angle=65, tip_cluster=7))),
    "jabuticaba": _sp(
        "broadleaf", "Jabuticaba", "Jabuticabeira", 8, "bark_eucalyptus", "#8A7B6A", "twig_mango", "#3F7A38", 1117,
        broadleaf(_tr(V(6.5, 0.6), 0.09, 0.35, count=5, spread=0.15, spread_angle=9, wobble=0.1, flare=0),
                  [_lv(10, 0.3, 1.0, 45, lop=C((0, 0.4), (1, 0.2)), rr=0.55, up=20, grav=5, placement="opposite"),
                   _lv(8, 0.2, 1.0, 40, lop=0.45, up=5, grav=10, segments=3)],
                  _lf(10, V(0.42, 0.07), tip_cluster=2)), tile=0.5),
    "eucalyptus": _sp(
        "broadleaf", "Eucalyptus", "Eucalipto", 45, "bark_eucalyptus", "#C9BFA5", "twig_eucalyptus", "#6F8F5A",
        1118,
        broadleaf(_tr(41, 0.45, 0.05, wobble=0.03, lean_angle=2, flare=0.4),
                  [_lv(15, 0.5, 0.98, C((0, 50), (1, 25)), lop=C((0, 0.28), (1, 0.1)), rr=0.4, up=20, grav=15,
                       placement="alternate", tip_radius_ratio=0.2, wobble=0.25),
                   _lv(8, 0.15, 1.0, 45, lop=0.45, up=5, grav=25, wobble=0.25),
                   _lv(6, 0.2, 1.0, 40, lop=0.5, up=0, grav=50, segments=4)],
                  _lf(9, V(1.05, 0.16), orientation="follow_stem", angle=20, tip_cluster=2), bark=FOOT), tile=1.2),
    # ---- conifer -----------------------------------------------------------------------------------------------
    "norway_spruce": _sp(
        "conifer", "Norway spruce", "Abeto-vermelho", 40, "bark_conifer", "#7A5C48", "twig_spruce", "#2F5A36", 1201,
        conifer(_tr(39.5, 0.55, 0.03, flare=0.45),
                {"count": 100, "range_start": 0.03, "range_end": 0.99, "angle": C((0, 95), (0.7, 75), (1, 50)),
                 "length": C((0, 6.4), (0.5, 4.0), (1, 0.4)), "gravity": 30, "up_bend": 20, "radius_ratio": 0.25},
                {"count": 3, "range_start": 0.2, "angle": 60, "length_of_parent": C((0, 0.4), (1, 0.2)),
                 "gravity": 70},
                _lf(0, V(1.55, 0.22), select="not_trunk", density=4.2, range_start=0.05, angle=40, tilt=20,
                    tip_cluster=1)), tile=1.2),
    "scots_pine": _sp(
        "conifer", "Scots pine", "Pinheiro-silvestre", 25, "bark_pine", "#A0583A", "twig_pine", "#4A6F48", 1202,
        conifer(_tr(22.5, 0.4, 0.05, wobble=0.06, lean_angle=3),
                {"per_whorl": 4, "count": 28, "range_start": 0.52, "range_end": 0.99,
                 "angle": C((0, 80), (1, 55)), "length": C((0, 5.5), (0.6, 4.5), (1, 2.5)), "gravity": 12,
                 "up_bend": 35, "radius_ratio": 0.35, "wobble": 0.25, "placement": "random"},
                {"count": 8, "range_start": 0.35, "angle": 50, "length_of_parent": 0.35, "up_bend": 30},
                _lf(5, V(1.05, 0.15), range_start=0.3, tip_cluster=5))),
    "italian_stone_pine": _sp(
        "conifer", "Italian stone pine", "Pinheiro-manso", 18, "bark_pine", "#A66A40", "twig_pine", "#4F7A45", 1203,
        broadleaf(_tr(10.5, 0.4, 0.55, lean_angle=3, wobble=0.05),
                  [_lv(9, 0.8, 1.0, C((0, 35), (1, 22)), V(7, 1), rr=0.7, up=0, grav=25, free=True,
                       tip_radius_ratio=0.4, wobble=0.15, segments=10)],
                  _lf(0, V(0.95, 0.15), select="not_trunk", density=5, range_start=0.5, orientation="face_up",
                      tip_cluster=3),
                  colonize=(_vol("ellipsoid", (7, 1.9, 7), (0, 15.6, 0)),
                            _grow(2200, 0.5, 10, 1.8, 0.45, bias_strength=0.1, tip_radius=0.008)),
                  foliage={"card": "cross"}, bark=FOOT)),
    "italian_cypress": _sp(
        "conifer", "Italian cypress", "Cipreste-italiano", 20, "bark_conifer", "#6B5E52", "twig_scale", "#2A4D2E",
        1204,
        conifer(_tr(19.6, 0.25, 0.05, flare=0.2),
                {"placement": "spiral", "count": 110, "range_start": 0.01, "range_end": 0.99,
                 "angle": C((0, 22), (1, 8)), "length": C((0, 1.2), (0.25, 1.9), (0.65, 1.5), (1, 0.3)), "up_bend": 5,
                 "gravity": 0, "radius_ratio": 0.35, "segments": 3, "wobble": 0.05},
                None,
                _lf(0, V(1.0, 0.15), density=11, range_start=0.0, orientation="face_out", angle=25, tip_cluster=2))),
    "giant_sequoia": _sp(
        "conifer", "Giant sequoia", "Sequoia-gigante", 75, "bark_redwood", "#8A4A32", "twig_scale", "#4A7A4C",
        1205,
        conifer(_tr(71, 2.6, 0.08, flare=0.25, flare_height=6),
                {"placement": "random", "count": 75, "range_start": 0.36, "range_end": 0.98,
                 "angle": C((0, 75), (1, 40)), "length": C((0, 11), (0.6, 8), (1, 3)), "radius_ratio": 0.25,
                 "tip_radius_ratio": 0.25, "up_bend": 50, "gravity": 10, "wobble": 0.25},
                {"placement": "random", "count": 8, "angle": 45, "length_of_parent": 0.35, "up_bend": 20,
                 "gravity": 15},
                _lf(0, V(2.5, 0.35), select="not_trunk", density=2.4, range_start=0.2, tip_cluster=2),
                bark={"root_flare": 2.0, "root_flare_ridges": 5, "root_flare_pinch": 0.7, "root_flare_height": 0.12,
                      "trunk_relief": 0.2, "trunk_relief_lumps": 9}), tile=2.0),
    "araucaria": _sp(
        "conifer", "Parana pine (araucaria)", "Araucária", 35, "bark_conifer", "#5C4A3E", "twig_araucaria",
        "#3C6A3A", 1206,
        conifer(_tr(31.5, 0.45, 0.1),
                {"per_whorl": 6, "count": 30, "range_start": 0.74, "range_end": 0.99, "angle": C((0.74, 95), (1, 55)),
                 "length": C((0.74, 8.5), (1, 3)), "radius_ratio": 0.3, "tip_radius_ratio": 0.4, "up_bend": 0,
                 "gravity": 4, "segments": 12, "wobble": 0.05, "position_jitter": 0.1},
                {"placement": "random", "count": 7, "range_start": 0.72, "range_end": 1.0, "angle": 38,
                 "length": V(1.6, 0.3), "length_of_parent": 0, "limit_to_parent_rest": False, "up_bend": 50,
                 "gravity": 0, "radius_ratio": 0.4, "segments": 3},
                _lf(0, V(1.5, 0.2), select="newest_level", density=5.0, range_start=0.1, angle=30,
                    orientation="follow_stem", tip_cluster=5),
                bend={"direction": "up", "strength": C((0, 0), (0.5, 10), (1, 85), domain="along_stem"),
                      "select": "level_1"})),
    "cedar_of_lebanon": _sp(
        "conifer", "Cedar of Lebanon", "Cedro-do-líbano", 30, "bark_conifer", "#4F453C", "twig_cedar", "#3F6B4A",
        1207,
        conifer(_tr(29, 0.7, 0.1, flare=0.5, wobble=0.04),
                {"per_whorl": 3, "count": 30, "range_start": 0.16, "range_end": 0.99, "angle": C((0, 85), (1, 70)),
                 "length": C((0, 12), (0.5, 9.5), (0.85, 6), (1, 1.5)), "radius_ratio": 0.4, "tip_radius_ratio": 0.2,
                 "up_bend": 8, "gravity": 8, "wobble": 0.12, "segments": 10},
                {"count": 14, "range_start": 0.15, "angle": 65, "length_of_parent": C((0, 0.3), (1, 0.15)),
                 "gravity": 5},
                _lf(0, V(1.35, 0.2), select="not_trunk", density=3.2, range_start=0.15, tilt=10, tip_cluster=1)),
        tile=1.2),
    "larch": _sp(
        "conifer", "European larch", "Lariço", 30, "bark_conifer", "#6A5A4A", "twig_larch", "#5B8F45", 1208,
        conifer(_tr(29.5, 0.45, 0.03, flare=0.35),
                {"placement": "random", "count": 75, "range_start": 0.2, "range_end": 0.99,
                 "angle": C((0, 85), (1, 50)), "length": C((0, 5.6), (0.5, 3.6), (1, 0.5)), "radius_ratio": 0.25,
                 "gravity": 25, "up_bend": 20},
                {"count": 3, "range_start": 0.25, "angle": 50, "length_of_parent": 0.4, "gravity": 75},
                _lf(0, V(1.25, 0.18), select="not_trunk", density=4.0, range_start=0.1, tip_cluster=1))),
    # ---- palm --------------------------------------------------------------------------------------------------
    "coconut_palm": _sp(
        "palm", "Coconut palm", "Coqueiro", 20, "bark_palm", "#8E8575", "frond_palm", "#5F9A32", 1301,
        palm(_tr(16.5, 0.17, 0.8, lean_angle=20, lean_direction=30, flare=0.9, flare_height=1.0, wobble=0.04,
                 segments=30),
             {"count": 30, "angle": C((0.985, 75), (1, 20)), "length": V(5, 0.5),
              "gravity": C((0.985, 110), (1, 30)), "radius_ratio": 0.2, "segments": 14},
             _lf(9, C((0, 1.25), (0.5, 1.3), (1, 0.4))), bend={"direction": "up", "strength": 30}), tile=0.8),
    "royal_palm": _sp(
        "palm", "Royal palm", "Palmeira-imperial", 22, "bark_palm", "#BDB6A8", "frond_palm", "#4F8F30", 1302,
        palm(_tr(19, 0.22, 0.8, flare=0.35, flare_height=2.0, wobble=0.0, segments=30),
             {"count": 26, "angle": C((0.985, 70), (1, 20)), "length": V(3.8, 0.3),
              "gravity": C((0.985, 95), (1, 15)), "radius_ratio": 0.25, "segments": 14},
             _lf(8, C((0, 1.05), (0.5, 1.1), (1, 0.35))),
             radius={"taper": C((0, 1.0), (0.35, 1.12), (0.6, 0.92), (1, 0.9), domain="along_stem"), "flare": 0.3},
             crownshaft={"taper": C((0, 0.05), (0.885, 0.05), (0.895, 1.12), (1, 1.0), domain="along_stem"),
                         "scale": 1.0, "color": "#7FB04A"}), tile=0.8),
    "date_palm_small": _sp(
        "palm", "Dwarf palm clump", "Palmeira-anã", 2.5, "bark_palm", "#7A5B3E", "frond_palm", "#5C8A4A", 1303,
        palm(_tr(V(1.0, 0.3), 0.08, 0.8, count=3, spread=0.15, spread_angle=12, wobble=0.05, flare=0.2),
             {"count": 26, "angle": C((0.985, 65), (1, 15)), "length": V(0.9, 0.12),
              "gravity": C((0.985, 45), (1, 5)), "radius_ratio": 0.2},
             _lf(6, C((0, 0.3), (0.5, 0.33), (1, 0.12)))), tile=0.4),
    # ---- swamp -------------------------------------------------------------------------------------------------
    "bald_cypress": _sp(
        "swamp", "Bald cypress", "Cipreste-calvo", 30, "bark_swamp", "#7A5B48", "twig_cypress_swamp", "#5B8F3E", 1401,
        {**conifer(_tr(29, 0.5, 0.05, flare=0.7, flare_height=3.0),
                   {"placement": "spiral", "count": 55, "range_start": 0.3, "range_end": 0.98,
                    "angle": C((0, 78), (1, 45)), "length": C((0, 5), (0.5, 3.8), (1, 0.6)), "radius_ratio": 0.3,
                    "up_bend": 25, "gravity": 10, "wobble": 0.15},
                   {"count": 4, "angle": 60, "length_of_parent": 0.3, "gravity": 15},
                   _lf(0, V(1.55, 0.2), select="not_trunk", density=4.0, range_start=0.1, tip_cluster=1),
                   bark={"root_flare": 5.5, "root_flare_ridges": 5, "root_flare_pinch": 0.85, "root_flare_height": 0.14}),
         "side": [{"chain": [("knees", "trunk", _tr(V(0.8, 0.3), 0.1, 0.25, count=9, spread=3.0, spread_angle=3,
                                                    wobble=0.1, flare=0.3, segments=4, lean_direction=17))]}]}),
    "mangrove": _sp(
        "swamp", "Red mangrove", "Mangue-vermelho", 6, "bark_swamp", "#6B5A4C", "twig_fig", "#3F7A38", 1402,
        broadleaf(_tr(2.8, 0.12, 0.5, lean_angle=5, wobble=0.12, flare=0),
                  [_lv(6, 0.45, 1.0, C((0, 58), (1, 44)), V(2.7, 0.4), rr=0.7, up=10, grav=20, free=True,
                       placement="opposite", wobble=0.2),
                   _lv(6, 0.2, 1.0, 45, lop=0.45, up=10, grav=10),
                   _lv(6, 0.2, 1.0, 40, lop=0.35, up=5, segments=3)],
                  _lf(8, V(0.45, 0.08), tip_cluster=3),
                  extra=[("roots", "branches", _lv(16, 0.15, 0.6, 100, V(2.4, 0.4), rr=0.45, up=0, grav=50,
                                                   free=True, select="level_0", tip_radius_ratio=0.6, wobble=0.1))],
                  leaves_from="twigs"), tile=0.5),
    "dead_snag": _sp(
        "swamp", "Dead snag", "Árvore seca", 12, "bark_dead", "#9A958A", None, None, 1403,
        broadleaf(_tr(12, 0.28, 0.45, lean_angle=4, wobble=0.08, flare=0.7, flare_height=1.2),
                  [_lv(V(9, 1), 0.3, 0.92, C((0, 62), (1, 40)), V(3.3, 1), rr=0.55, up=10, grav=25, free=True,
                       placement="random", tip_radius_ratio=0.45, wobble=0.35, wobble_frequency=0.8, segments=6),
                   _lv(5, 0.25, 1.0, 45, lop=0.45, tip_radius_ratio=0.4, wobble=0.4, segments=3)],
                  None, bark={"root_flare": 3.2, "root_flare_ridges": 3, "root_flare_pinch": 0.8,
                              "root_flare_height": 0.12, "trunk_relief": 0.3})),
    # ---- shrub -------------------------------------------------------------------------------------------------
    "round_boxwood_ball": _sp(
        "shrub", "Boxwood ball", "Buxinho esférico", 1.0, "bark_shrub", "#8A7E68", "twig_boxwood", "#2F6B35", 1501,
        clipped("ellipsoid", [0.5, 0.44, 0.5], [0, 0.46, 0],
                _tr(V(0.35, 0.05), 0.025, 0.4, count=5, spread=0.04, spread_angle=15),
                _grow(2500, 0.045, 8, 1.5, 0.2),
                _lf(0, V(0.1, 0.015), density=70, range_start=0.0, tip_cluster=3, angle=60),
                prune={"inside_fraction": 1.0}), tile=0.3, lods=SHRUB_LODS),
    "square_hedge_block": _sp(
        "shrub", "Clipped hedge block", "Sebe aparada", 1.2, "bark_shrub", "#7A6E5E", "twig_boxwood", "#3A7A3A",
        1502,
        clipped("box", [1.5, 0.5, 0.3], [0, 0.55, 0],
                _tr(0.35, 0.03, 0.4, count=2, spread=0.9, spread_angle=0),
                _grow(4500, 0.065, 8, 1.5, 0.0),
                _lf(0, V(0.12, 0.018), density=55, range_start=0.0, tip_cluster=3, angle=60),
                prune={"inside_fraction": 1.0}), tile=0.3, lods=SHRUB_LODS),
    "cone_topiary": _sp(
        "shrub", "Cone topiary", "Topiária cônica", 1.8, "bark_shrub", "#7A6E5E", "twig_boxwood", "#2F6B35", 1503,
        clipped("cone", [0.46, 1.75, 0.46], [0, 0.12, 0],
                _tr(1.15, 0.035, 0.3),
                _grow(3500, 0.04, 8, 1.5, 0.05),
                _lf(0, V(0.1, 0.015), density=70, range_start=0.0, tip_cluster=3, angle=60)),
        tile=0.3, lods=SHRUB_LODS),
    "spiral_or_cloud_topiary": _sp(
        "shrub", "Cloud topiary", "Topiária em nuvens", 2.5, "bark_shrub", "#7A6A5A", "twig_boxwood", "#3A6B3A",
        1504,
        clipped("profile", [0.75, 2.5, 0.75], [0, 0, 0],
                _tr(2.35, 0.06, 0.35, lean_angle=3, wobble=0.06, wobble_frequency=0.6, segments=16, flare=0.3),
                _grow(2500, 0.045, 8, 1.5, 0.2),
                _lf(0, V(0.1, 0.015), density=60, range_start=0.0, tip_cluster=3, angle=60),
                profile=[[0, 0], [0.28, 0], [0.3, 0.5], [0.36, 0.7], [0.42, 0.5], [0.44, 0], [0.51, 0],
                         [0.53, 0.42], [0.58, 0.58], [0.63, 0.42], [0.65, 0], [0.71, 0], [0.73, 0.32],
                         [0.77, 0.45], [0.81, 0.32], [0.83, 0], [0.87, 0], [0.89, 0.22], [0.93, 0.3],
                         [0.97, 0.22], [0.99, 0]],
                prune={"inside_fraction": 0.8}), tile=0.3, lods=SHRUB_LODS),
    "wild_bush": _sp(
        "shrub", "Wild bush", "Arbusto silvestre", 2.0, "bark_shrub", "#6B5A48", "twig_bush", "#4F8A38", 1505,
        broadleaf(_tr(V(1.9, 0.35), 0.022, 0.25, count=9, spread=0.1, spread_angle=22, wobble=0.15, flare=0,
                      segments=8),
                  [_lv(8, 0.2, 0.95, 45, lop=C((0, 0.4), (1, 0.2)), rr=0.6, up=15, grav=10, segments=5),
                   _lv(5, 0.2, 1.0, 40, lop=0.4, segments=3)],
                  _lf(7, V(0.3, 0.05), tip_cluster=2),
                  bend={"direction": "gravity", "strength": 30, "select": "level_0"}), tile=0.3),
    "bamboo_clump": _sp(
        "shrub", "Bamboo clump", "Touceira de bambu", 8, "bark_bamboo", "#7FA040", "twig_bamboo", "#6FA03A", 1506,
        broadleaf(_tr(0.25, 0.04, 0.9, count=12, spread=0.35, spread_angle=12, wobble=0, flare=0, segments=2),
                  [_lv(3, 0.9, 1.0, 8, V(6.6, 1.1), rr=0.95, up=6, grav=0, free=True, placement="spiral",
                       tip_radius_ratio=0.5, wobble=0.02, segments=14),
                   _lv(14, 0.45, 1.0, 45, V(0.9, 0.2), rr=0.3, up=10, grav=25, free=True, placement="alternate",
                       tip_radius_ratio=0.3, segments=3)],
                  _lf(6, V(0.42, 0.07), orientation="follow_stem", angle=40, tip_cluster=2),
                  bend={"direction": "gravity", "strength": C((0, 0), (0.6, 2), (1, 22), domain="along_stem"),
                        "select": "level_1"}), tile=0.5),
    # ---- exotic ------------------------------------------------------------------------------------------------
    "dragon_tree": _sp(
        "exotic", "Dragon tree", "Dragoeiro", 12, "bark_smooth_grey", "#A8A298", "leaf_sword", "#5F8A6A", 1601,
        broadleaf(_tr(4.8, 0.7, 0.7, flare=0.2, flare_height=1.2, wobble=0.05, segments=8),
                  [_lv(3, 0.98, 1.0, 32, 2.3, rr=0.8, up=15, grav=0, free=True, placement="whorled", per_whorl=3,
                       tip_radius_ratio=0.75, wobble=0.04, segments=4, position_jitter=0),
                   _lv(2, 0.98, 1.0, 30, 1.9, rr=0.82, up=15, grav=0, free=True, placement="opposite",
                       tip_radius_ratio=0.75, wobble=0.04, segments=4, position_jitter=0),
                   _lv(2, 0.98, 1.0, 30, 1.6, rr=0.82, up=15, grav=0, free=True, placement="opposite",
                       tip_radius_ratio=0.75, wobble=0.04, segments=4, position_jitter=0),
                   _lv(2, 0.98, 1.0, 28, 1.3, rr=0.82, up=15, grav=0, free=True, placement="opposite",
                       tip_radius_ratio=0.75, wobble=0.04, segments=4, position_jitter=0)],
                  _lf(0, V(1.0, 0.12), orientation="follow_stem", tilt=10, tip_cluster=30),
                  bark={"root_flare": 1.6, "root_flare_ridges": 4, "root_flare_height": 0.3, "trunk_relief": 0.25}), tile=0.8),
    "banana_plant": _sp(
        "exotic", "Banana plant", "Bananeira", 5, "bark_palm", "#6F8F4A", "leaf_banana", "#5BA33A", 1602,
        palm(_tr(V(2.6, 0.8), 0.14, 0.7, count=3, spread=0.3, spread_angle=7, flare=0.3, flare_height=0.5,
                 wobble=0.03),
             {"count": 11, "range_start": 0.97, "angle": C((0.97, 65), (1, 25)), "length": V(0.9, 0.15),
              "gravity": C((0.97, 40), (1, 10)), "radius_ratio": 0.3, "segments": 5},
             _lf(1, V(2.5, 0.3), range_start=0.8, range_end=0.8, tilt=12), foliage={"subdiv_y": 6, "subdiv_x": 2, "curl": -0.75, "fold": 0.35, "shape_jitter": 0.35}), tile=0.5),
    "joshua_tree": _sp(
        "exotic", "Joshua tree", "Árvore-de-josué", 7, "bark_palm", "#7A6A55", "leaf_sword", "#7A8A4A", 1603,
        broadleaf(_tr(2.9, 0.22, 0.6, lean_angle=6, wobble=0.15, wobble_frequency=0.5, flare=0.4),
                  [_lv(4, 0.7, 1.0, 45, V(1.9, 0.4), rr=0.75, up=20, grav=0, free=True, placement="random",
                       tip_radius_ratio=0.7, wobble=0.3, segments=6),
                   _lv(2, 0.85, 1.0, 38, V(1.3, 0.3), rr=0.8, up=25, grav=0, free=True, placement="opposite",
                       tip_radius_ratio=0.7, wobble=0.3, segments=5),
                   _lv(2, 0.9, 1.0, 35, V(0.9, 0.2), rr=0.85, up=20, grav=0, free=True, placement="opposite",
                       tip_radius_ratio=0.75, wobble=0.3, segments=4)],
                  _lf(2, V(0.5, 0.07), range_start=0.6, orientation="follow_stem", tilt=10, tip_cluster=30), bark=FOOT),
        tile=0.5),
}


# ---- documents ---------------------------------------------------------------------------------------------------


def cutouts_of(picture: str, nodes: list[dict]) -> list:
    """The cutouts of a leaf picture; none when the leaves are cards with rows or columns of their own, which bend."""
    from .leaf_outlines import OUTLINES

    cards = [n["params"] for n in nodes if n["id"] == "foliage"]
    if any(p.get("subdiv_x", 1) > 1 or p.get("subdiv_y", 1) > 1 or p.get("card") == "custom" for p in cards):
        return []
    return [{"outline": copy.deepcopy(o)} for o in OUTLINES.get(picture, [])]


# pictures with four twigs each (scripts/make_leaf_twigs.py)
TWIGS = ("twig_", "strand_", "frond_")
TWIG_ATLAS = [[0.0, 0.0, 0.5, 0.5], [0.5, 0.0, 1.0, 0.5], [0.0, 0.5, 0.5, 1.0], [0.5, 0.5, 1.0, 1.0]]


def _bind(nodes: list[dict], spec: dict, textures_dir: str) -> None:
    from .nodes.base import REGISTRY

    td = textures_dir.rstrip("/")
    for n in nodes:
        p = n["params"]
        if n["id"] == "bark_mat":
            b = spec["bark"]
            p.update(pbrgen_manifest=f"{td}/{b}/{b}_manifest.json",
                     base_color_factor=BARK_TINT.get(spec["id"], [1.0, 1.0, 1.0, 1.0]),
                     roughness_factor=1.0)
        elif n["id"] == "leaf_mat" and spec["leaf"]:
            f = spec["leaf"]
            p.update(base_color={"path": f"{td}/{f}/{f}_basecolor.png", "color_space": "srgb", "channel": "rgba"},
                     normal={"path": f"{td}/{f}/{f}_normal.png", "color_space": "linear", "channel": "rgb",
                             "normal_convention": "opengl"},
                     base_color_factor=LEAF_TINT.get(spec["id"], [1.0, 1.0, 1.0, 1.0]), alpha_mode="mask",
                     alpha_cutoff=0.5, atlas=TWIG_ATLAS if f.startswith(TWIGS) else [[0.0, 0.0, 1.0, 1.0]],
                     cutouts=cutouts_of(f, nodes))
        elif n["id"] == "leaves" and spec["leaf"].startswith(TWIGS):
            p["atlas_variants"] = [1.0, 1.0, 1.0, 1.0]
        else:
            continue
        n["params"] = REGISTRY[n["type"]].full_params(p)


def species_document(species_id: str, name: str | None = None, textures_dir: str | None = None) -> dict:
    """A full project document for ``species_id``; with ``textures_dir`` (relative to the project file) the bark
    binds ``<dir>/<bark>/<bark>_manifest.json`` and the leaves ``<dir>/<leaf>/<leaf>_basecolor.png`` plus
    ``<leaf>_normal.png`` (OpenGL convention)."""
    from .presets import _edges, _layout, _meshing_edges, _node  # here: presets imports this module
    from .project import new_document

    if species_id not in SPECIES:
        raise ValueError(f"unknown species {species_id!r}")
    spec = SPECIES[species_id]
    g = copy.deepcopy(spec["graph"])
    name = name or spec["label"]["en"]
    nodes, pairs = [], []
    row = []
    for i, (nid, ntype, params) in enumerate(g["chain"]):
        nodes.append(_node(nid, ntype, **params))
        row.append(nid)
        if i:
            pairs.append((f"{g['chain'][i - 1][0]}.skeleton", f"{nid}.{INPUT_PORT[ntype]}"))
    types = {nid: t for nid, t, _ in g["chain"]}
    above = {}
    for vid, vparams, targets in g["volumes"]:
        nodes.append(_node(vid, "volume_shape", **vparams))
        for t in targets:
            pairs.append((f"{vid}.volume", f"{t}.{VOLUME_PORT[types[t]]}"))
        above[vid] = row.index(targets[0])
    last = row[-1]
    leaves_from = g["leaves_from"] or last
    nodes.append(_node("bark_mat", "pbr_material", name="bark", base_color_factor=spec["bark_color"],
                       roughness_factor=0.9, tile_size_m=spec["tile_size_m"]))
    nodes.append(_node("bark", "bark_mesher", **_merge({"radial_segments_min": 3, "radial_segments_max": 20, "weld": 1.5},
                                                         g["bark"])))
    meshing = ["bark_mat", "bark"]
    if g["leaves"] is not None:
        nodes.append(_node("leaves", "leaves", **g["leaves"]))
        nodes.append(_node("leaf_mat", "pbr_material", name="leaves", base_color_factor=spec["leaf_color"],
                           roughness_factor=spec["leaf_roughness"], alpha_mode="mask", double_sided=True,
                           translucency_factor=spec["translucency"], seasons=LEAF_SEASONS.get(species_id, {})))
        nodes.append(_node("foliage", "leaf_mesher", **g["foliage"]))
        meshing += ["leaf_mat", "foliage"]
        tail = _meshing_edges(last, "leaves")
        if leaves_from != last:
            tail[0] = (f"{leaves_from}.skeleton", "leaves.skeleton")
        pairs += tail
        row.append("leaves")
    else:
        pairs += [(f"{last}.skeleton", "bark.skeleton"), ("bark_mat.material", "bark.material"),
                  ("bark.mesh", "out.meshes")]
    side_row = []
    for k, sc in enumerate(g["side"]):
        prev = None
        for nid, ntype, params in sc["chain"]:
            nodes.append(_node(nid, ntype, **params))
            side_row.append(nid)
            if prev:
                pairs.append((f"{prev}.skeleton", f"{nid}.{INPUT_PORT[ntype]}"))
            prev = nid
        mesher, mat = f"side_bark{k}", "bark_mat"
        if sc.get("material"):
            mat = f"side_mat{k}"
            mname, mhex = sc["material"]
            nodes.append(_node(mat, "pbr_material", name=mname, base_color_factor=_linear(mhex),
                               roughness_factor=0.7))
            side_row.append(mat)
        nodes.append(_node(mesher, "bark_mesher", **_merge({"radial_segments_min": 3, "radial_segments_max": 10},
                                                             sc.get("bark"))))
        side_row.append(mesher)
        pairs += [(f"{prev}.skeleton", f"{mesher}.skeleton"), (f"{mat}.material", f"{mesher}.material"),
                  (f"{mesher}.mesh", "out.meshes")]
    out = {"lods": spec["lods"]} if spec["lods"] else {}
    nodes.append(_node("out", "tree_output", name=species_id, species=species_id, **out))
    meshing.append("out")
    editor = _layout(row, meshing)
    for vid, x in above.items():
        editor["positions"][vid] = [x * 190, -200]
    for x, nid in enumerate(side_row):
        editor["positions"][nid] = [x * 190, 380]
    doc = new_document(name, spec["seed"], nodes, _edges(*pairs), editor, layout=f"species:{species_id}")
    if textures_dir:
        _bind(doc["graph"]["nodes"], spec, textures_dir)
    return doc


# Tints for pictures that are too pale for the species (the sword-leaf picture is grey-blue).
LEAF_TINT = {"dragon_tree": [0.36, 0.6, 0.28, 1.0], "joshua_tree": [0.48, 0.6, 0.26, 1.0]}
# Bark pictures are shared: the tint gives each species its own colour (linear factors).
BARK_TINT = {
    "english_oak": [0.92, 0.82, 0.68, 1.0], "mango": [0.72, 0.64, 0.52, 1.0], "strangler_fig": [0.42, 0.39, 0.32, 1.0],
    "baobab": [0.50, 0.47, 0.38, 1.0], "maple_autumn": [0.95, 0.86, 0.74, 1.0],
    "cherry_blossom": [0.20, 0.12, 0.10, 1.0], "beech": [0.42, 0.42, 0.38, 1.0],
    "rubber_tree_kapok": [0.46, 0.46, 0.36, 1.0], "embauba": [0.48, 0.47, 0.38, 1.0],
    "scots_pine": [0.55, 0.62, 0.72, 1.0], "italian_stone_pine": [0.50, 0.58, 0.68, 1.0],
    "giant_sequoia": [0.42, 0.46, 0.50, 1.0], "norway_spruce": [1.0, 0.90, 0.80, 1.0],
    "dragon_tree": [0.50, 0.46, 0.38, 1.0], "coconut_palm": [0.85, 0.78, 0.66, 1.0],
    "banana_plant": [0.55, 0.68, 0.34, 1.0], "joshua_tree": [0.80, 0.70, 0.56, 1.0],
    "date_palm_small": [0.72, 0.58, 0.44, 1.0], "bald_cypress": [0.95, 0.82, 0.70, 1.0],
}

# Species that lose their leaves; the others look the same all year.
_YELLOW, _RUSSET, _COPPER = [0.6, 0.36, 0.02], [0.42, 0.13, 0.02], [0.45, 0.17, 0.03]
_SUMMER = {"color": [0.09, 0.22, 0.025], "amount": 0.9}  # for leaves whose picture is of another season
LEAF_SEASONS = {
    "english_oak": temperate(_RUSSET), "beech": temperate(_COPPER), "silver_birch": temperate(_YELLOW),
    "lombardy_poplar": temperate(_YELLOW), "weeping_willow": temperate([0.5, 0.4, 0.04]), "wild_bush": temperate(),
    "maple_autumn": {**temperate(summer=_SUMMER), "autumn": {"keep": 0.85}},
    "cherry_blossom": temperate([0.6, 0.12, 0.02], spring=None, summer=_SUMMER),
    "larch": temperate([0.6, 0.32, 0.03]), "bald_cypress": temperate([0.4, 0.13, 0.03]),
    "baobab": {"winter": {"keep": 0}}, "jacaranda": {"winter": {"keep": 0.3}},
}

# Lower LODs drop the thinnest stems (detail^lod_stem_power of them), but leaves stay: species whose leaves sit on
# few, thin stems (rosettes, fronds, clipped shells) keep more stems so no leaf cluster floats in the air.
LOD_STEM_POWER = {"dragon_tree": 0.2, "joshua_tree": 0.2, "banana_plant": 0.2, "coconut_palm": 0.2,
                  "royal_palm": 0.2, "date_palm_small": 0.2, "embauba": 0.2, "araucaria": 0.2, "yellow_ipe": 0.4,
                  "round_boxwood_ball": 0.5, "square_hedge_block": 0.5, "cone_topiary": 0.5,
                  "spiral_or_cloud_topiary": 0.5}
for _sid, _power in LOD_STEM_POWER.items():
    SPECIES[_sid]["graph"]["bark"]["lod_stem_power"] = _power

for _sid, _spec in SPECIES.items():
    _spec["id"] = _sid

SPECIES_CATEGORIES = {sid: s["category"] for sid, s in SPECIES.items()}
