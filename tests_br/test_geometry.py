import pickle
from pathlib import Path

import pytest

from world_br import Albers, MapProj

from pipeline.core.hexgrid import HexGrid

CACHE = Path(__file__).resolve().parents[1] / "pipeline_br" / "_cache" / "world.pkl"
sem_cache = pytest.mark.skipif(not CACHE.exists(), reason="cache do passo world ausente (CI sem raw/)")


def test_albers_roundtrip():
    a = Albers()
    for lon, lat in ((-43.2, -22.9), (-60.0, 3.0), (-35.0, -8.0), (-57.0, -32.0)):
        x, y = a.fwd(lon, lat)
        lo, la = a.inv(x, y)
        assert abs(lo - lon) < 1e-9 and abs(la - lat) < 1e-9


@sem_cache
def test_map_projection_inverse():
    W = pickle.load(open(CACHE, "rb"))
    pj = W["proj"]
    p = MapProj(Albers(**pj["albers"]), pj["min_x"], pj["max_y"], pj["margin"])
    x, y = p(-47.9, -15.8)
    lo, la = p.inverse(x, y)
    assert abs(lo + 47.9) < 1e-9 and abs(la + 15.8) < 1e-9


@sem_cache
def test_brasilia_is_land_in_df():
    W = pickle.load(open(CACHE, "rb"))
    g = HexGrid(**W["grid"])
    pj = W["proj"]
    p = MapProj(Albers(**pj["albers"]), pj["min_x"], pj["max_y"], pj["margin"])
    c = g.cell_at(*map(float, p(-47.93, -15.78)))
    assert W["states"][W["owner"][c]] == "53"
