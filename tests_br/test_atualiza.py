"""Workflow mensal (tools/atualiza.py): coleta ruim não entra, coleta boa entra e dá para voltar atrás."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import atualiza  # noqa: E402


@pytest.fixture
def mesa(tmp_path, monkeypatch):
    """Uma pasta de trabalho com raw_social/dengue.csv e raw_energia/CONSUMO antigo, e artefatos de coleta de mentira."""
    monkeypatch.setattr(atualiza, "ROOT", tmp_path)
    monkeypatch.setattr(atualiza, "ESTADO", tmp_path / "coletas-aplicadas.json")
    monkeypatch.setattr(atualiza, "ANTERIOR", tmp_path / "_anterior")
    (tmp_path / "raw_social").mkdir()
    (tmp_path / "raw_social/dengue.csv").write_text("cod,casos\n" + "1,1\n" * 100)
    (tmp_path / "raw_social/coleta.json").write_text('{"sim": {"ok": true}}')
    return tmp_path


def artefato(mesa, nome, arquivos, ok=True, erro=""):
    d = mesa / "art" / nome / "dados"
    d.mkdir(parents=True)
    for k, v in arquivos.items():
        (d / k).write_text(v)
    (d.parent / "situacao.json").write_text(json.dumps({"id": nome, "ok": ok, "erro": erro, "edicao": "x", "minutos": 1}))


def aplica(mesa, *ids):
    (mesa / "art").mkdir(exist_ok=True)
    sys.argv = ["atualiza.py", "aplicar", str(mesa / "art"), "--esperadas", " ".join(ids)]
    assert atualiza.main() == 0
    return {r["grupo"]: r for r in json.loads((mesa / "coletas-aplicadas.json").read_text())}


def test_catalogo():
    c = atualiza.catalogo()
    assert len({e["id"] for e in c}) == len(c)
    for e in c:
        assert (ROOT / "tools" / e["script"]).exists() and e["destino"].startswith("raw_") and e["arquivos"]
        assert e["meses"] == "todos" or set(e["meses"]) <= set(range(1, 13))
        assert re.fullmatch(r"[a-z0-9-]+", e["id"])
    # RAIS, Tesouro e chuva não rodam todo mês
    todo_mes = {e["grupo"] for e in atualiza.escolher("mensal", 1)}
    assert not todo_mes & {"rais-salarios", "rais-setores", "financas", "receitas", "gasto", "chuva", "temperatura"}


def test_coleta_boa_entra_e_volta(mesa):
    artefato(mesa, "dengue", {"dengue.csv": "cod,casos\n" + "1,2\n" * 95, "coleta.json": '{"dengue": {"ok": true}, "_total": 9}'})
    assert aplica(mesa, "dengue")["dengue"]["ok"]
    assert "1,2" in (mesa / "raw_social/dengue.csv").read_text()
    assert set(json.loads((mesa / "raw_social/coleta.json").read_text())) == {"sim", "dengue", "_total"}
    assert atualiza.desfazer(["raw_social"], "teste") == (["dengue"], {"raw_social"})
    assert "1,1" in (mesa / "raw_social/dengue.csv").read_text()
    assert set(json.loads((mesa / "raw_social/coleta.json").read_text())) == {"sim"}


@pytest.mark.parametrize("arquivos,ok,motivo", [
    ({"dengue.csv": "cod,casos\n1,2\n"}, True, "1 linhas"),                       # download cortado
    ({"dengue.csv": "cod,total\n" + "1,2\n" * 100}, True, "mudou de formato"),
    ({"dengue.csv": ""}, True, "vazio"),
    ({}, True, "não gerou"),
    ({"dengue.csv": "cod,casos\n" + "1,2\n" * 100}, False, "fora do ar"),         # o script avisou que falhou
])
def test_coleta_ruim_nao_entra(mesa, arquivos, ok, motivo):
    artefato(mesa, "dengue", arquivos, ok, "fora do ar")
    r = aplica(mesa, "dengue")["dengue"]
    assert not r["ok"] and motivo in r["erro"]
    assert "1,1" in (mesa / "raw_social/dengue.csv").read_text()


def test_partes_so_entram_juntas(mesa):
    for i in (1, 2, 3):
        artefato(mesa, f"receitas-{i}", {f"receitas_dca_{i - 1}.csv": "cod\n1\n"})
    assert not aplica(mesa, "receitas-1", "receitas-2", "receitas-3", "receitas-4")["receitas"]["ok"]
    assert not (mesa / "raw_receitas").exists()


def test_relatorio_de_coleta_com_numero_solto(tmp_path):
    """O caso que derrubou a execução de 21/12/2026: coleta.json com um número na raiz."""
    (tmp_path / "coleta.json").write_text('{"_queimadas_total": 149131, "queimadas": {"ok": true}, "ti": {"status": "erro", "erro": "x"}}')
    r = atualiza.ler_relatorios(tmp_path)
    assert r["queimadas"]["ok"] and not r["ti"]["ok"] and "_queimadas_total" not in r
