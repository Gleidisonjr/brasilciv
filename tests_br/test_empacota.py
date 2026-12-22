"""Pacote de carregamento do site (pipeline_br/empacota_br.py): sem perda e consistente com web/data/."""
import json
from pathlib import Path

import pytest

import empacota_br as E

WEB = Path(__file__).resolve().parents[1] / "web"


@pytest.mark.parametrize("obj", [
    [[1, 2.5, None, "a"]] * 40,
    [{"a": 1, "b": [1, 2]}] * 40 + [{"a": 2, "b": None}],
    {str(i): [i, i * 0.1, None] for i in range(50)},
    {"x": [[i, -i] for i in range(33)], "y": [1, 2], "z": {"k": [[1, 2], [3]]}},
    [[1, 2]] * 10,  # pequeno: fica como está
    [{"a": 1, "b": 2}] * 35 + [{"b": 2, "a": 1}],  # ordem de chaves diferente: não vira coluna
])
def test_codifica_sem_perda(obj):
    enc = E.codifica(obj)
    assert E.decodifica(json.loads(json.dumps(enc))) == obj


def test_chave_reservada():
    with pytest.raises(ValueError):
        E.codifica({"__col__": 1})


def test_lentes_separadas_e_juntadas():
    doc = json.loads((WEB / "data" / "lenses.json").read_text())
    meta, grupos = E.separa_lentes(doc)
    assert all("values" not in l for l in meta["lenses"])
    assert E.junta_lentes(meta, grupos) == doc


def test_grafo_inclui_modulos_do_mapa():
    g = E.grafo_modulos(WEB)
    assert g[0] == "js/main.js"
    for m in ("js/world.js", "js/render/map.js", "js/app/pack.js", "js/render/snapshot.js", "js/ext/index.js",
              "js/app/urlstate.js"):
        assert m in g
    assert "js/ext/dados/index.js" not in g  # extensões: import() dinâmico, depois do mapa
    assert all((WEB / m).is_file() for m in g)


PACK = WEB / "data" / "pack"


@pytest.mark.skipif(not (PACK / "manifest.json").exists(), reason="pacote não gerado (python pipeline_br/empacota_br.py)")
def test_pacote_igual_aos_json():
    """Cada arquivo do pacote decodifica para o mesmo objeto do JSON original (o check faz o mesmo)."""
    from quality import check_pack
    res = check_pack(WEB / "data")
    assert not [m for lvl, m in res if lvl == "FAIL"], res
