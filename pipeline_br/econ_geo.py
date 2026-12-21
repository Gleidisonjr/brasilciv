"""Localização de pontos no mapa, com as mesmas regras de econ_br.py, para quem precisa delas fora do build."""

from __future__ import annotations

import pickle
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from pipeline.core.hexgrid import HexGrid  # noqa: E402
from world_br import Albers, MapProj  # noqa: E402


def locate_points(lonlat: list[tuple[float, float]]) -> list[tuple[int, str | None]]:
    """(cell, cod_municipio) de cada ponto: o hex brasileiro que o contém ou, se cair fora, o hex brasileiro
    mais próximo (como econ_br.land_cell_near sem estado preferido)."""
    W = pickle.load(open(HERE / "_cache" / "world.pkl", "rb"))
    grid = HexGrid(**W["grid"])
    pj = W["proj"]
    proj = MapProj(Albers(**pj["albers"]), pj["min_x"], pj["max_y"], pj["margin"])
    owner = W["owner"]
    land = [(c, *grid.center(*grid.col_row(c))) for c in range(grid.size) if owner[c] >= 0]
    out = []
    for lon, lat in lonlat:
        x, y = proj(lon, lat)
        x, y = float(x), float(y)
        c = grid.cell_at(x, y)
        if c < 0 or owner[c] < 0:
            c = min(land, key=lambda t: (t[1] - x) ** 2 + (t[2] - y) ** 2)[0]
        k = W["county"][c]
        out.append((c, W["mun_ids"][k] if k >= 0 else None))
    return out
