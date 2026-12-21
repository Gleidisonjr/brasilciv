"""Ordem dos passos de build. Cada passo é um script em pipeline_br/ rodado como processo separado (isola memória
e imports) e declara o que produz em web/data/. Para acrescentar um passo, adicione uma linha aqui: o CLI, a CI e
o `check` passam a enxergá-lo sem outras mudanças."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Step:
    name: str
    script: str             # arquivo em pipeline_br/
    produces: tuple[str, ...]
    description: str = ""


STEPS: list[Step] = [
    Step("world", "world_br.py", ("world.json",),
         "grade hexagonal, terra/água, relevo, cobertura, municípios por hex, rios"),
    Step("econ", "econ_br.py",
         ("lenses.json", "cities.json", "resources.json", "states.json", "nation.json", "counties.json", "sources.json"),
         "municípios, cidades, estados, país, lentes, usinas e fontes"),
    Step("infra", "infra_br.py", ("infrastructure.json",), "rodovias, ferrovias, portos e aeroportos"),
    # Novos passos (outros agentes/contribuidores): acrescente abaixo, na ordem de dependência.
]
