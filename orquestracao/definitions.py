"""Orquestração do brasilciv com Dagster.

Grafo de assets (o mesmo de `python -m pipeline_br build` + `python -m pipeline_br dbt build`):

  pipeline/<passo>   um asset por passo de pipeline_br/steps.py, cada um rodado como processo separado (igual ao
                     CLI). A ordem de steps.py é a especificação de dependência: cada passo depende do anterior,
                     então um passo novo acrescentado lá entra aqui sem editar este arquivo.
  web/<tabela>       carga dos JSON de web/data/ no DuckDB do dbt (pipeline_br/dbt_carga.py), depois do último passo.
  modelos dbt        staging → intermediate → marts via dagster-dbt (lidos do manifest do projeto dbt/), ligados às
                     tabelas web/<tabela> pelas sources do dbt.
  qualidade          python -m pipeline_br check (inclui os contratos Pandera), depois do último passo.

Schedule mensal: dia 3, 07:17 UTC (uma hora depois do workflow data.yml do GitHub Actions).

Uso:
  dagster definitions validate -m orquestracao.definitions
  dagster asset materialize -m orquestracao.definitions --select 'web/*'
  dagster dev -m orquestracao.definitions          (interface web em http://localhost:3000)
"""


import json
import os
import subprocess
import sys
from pathlib import Path

import dagster as dg
from dagster_dbt import DagsterDbtTranslator, DbtCliResource, DbtProject, dbt_assets

ROOT = Path(__file__).resolve().parent.parent
PIPE = ROOT / "pipeline_br"
DBT_DIR = ROOT / "dbt"
sys.path.insert(0, str(PIPE))

import dbt_carga  # noqa: E402
from steps import STEPS  # noqa: E402

os.environ.setdefault("BRASILCIV_DUCKDB", str(dbt_carga.DB))
os.environ.setdefault("DO_NOT_TRACK", "1")

TABELAS_WEB = ["municipios", "municipios_campos", "cidades", "cidades_municipios", "ufs", "fontes", "lentes",
               "recursos", "recursos_tipos", "hexes"]
TABELAS_BRUTO = ["raw_pib_municipal", "raw_siga", "raw_usina_hex", "raw_rm", "raw_municipio_hex"]  # as usadas pelo dbt
COM_BRUTOS = dbt_carga.tem_brutos()  # raw/ e o cache geográfico presentes (máquina com o pipeline completo)


# --- passos do pipeline ----------------------------------------------------------------------------------------

def _asset_do_passo(step, anterior: dg.AssetKey | None) -> dg.AssetsDefinition:
    @dg.asset(
        key=dg.AssetKey(["pipeline", step.name]),
        deps=[anterior] if anterior else [],
        group_name="pipeline",
        description=f"{step.description} (pipeline_br/{step.script})",
        kinds={"python"},
        metadata={"script": f"pipeline_br/{step.script}", "produz": ", ".join(f"web/data/{p}" for p in step.produces) or "-"},
    )
    def _passo(context: dg.AssetExecutionContext) -> dg.MaterializeResult:
        r = subprocess.run([sys.executable, "-W", "ignore", str(PIPE / step.script)], cwd=ROOT, capture_output=True, text=True)
        context.log.info(r.stdout[-4000:])
        if r.returncode:
            raise dg.Failure(f"passo {step.name} falhou (código {r.returncode})", metadata={"stderr": r.stderr[-4000:]})
        return dg.MaterializeResult(metadata={"arquivos": [p for p in step.produces]})

    return _passo


ASSETS_PIPELINE = []
_ant = None
for _s in STEPS:
    ASSETS_PIPELINE.append(_asset_do_passo(_s, _ant))
    _ant = dg.AssetKey(["pipeline", _s.name])
ULTIMO_PASSO = _ant


# --- carga do DuckDB do dbt --------------------------------------------------------------------------------------

@dg.multi_asset(
    specs=[dg.AssetSpec(["web", t], deps=[ULTIMO_PASSO], group_name="carga", kinds={"duckdb"},
                        description=f"Tabela web.{t} (cópia de web/data/ sem regra de negócio)") for t in TABELAS_WEB]
    + [dg.AssetSpec(["bruto", t], deps=[ULTIMO_PASSO], group_name="carga", kinds={"duckdb"},
                    description=f"Tabela bruto.{t} (raw/ via warehouse.register_raw)") for t in (TABELAS_BRUTO if COM_BRUTOS else [])],
    name="carga_web",
)
def carga_web(context: dg.AssetExecutionContext):
    """Recria data/warehouse/dbt.duckdb com o esquema `web` (e `bruto`, se raw/ existir)."""
    brutos = dbt_carga.carregar(log=context.log.info, brutos=COM_BRUTOS)
    for esquema, tabelas in (("web", TABELAS_WEB), ("bruto", TABELAS_BRUTO if COM_BRUTOS else [])):
        for t in tabelas:
            yield dg.MaterializeResult(asset_key=dg.AssetKey([esquema, t]), metadata={"com_brutos": brutos})


# --- dbt ---------------------------------------------------------------------------------------------------------

# O manifest do Dagster é gerado aqui (dbt parse em dbt/target/dagster/) com a mesma variável com_brutos que o
# build vai usar: com raw/ presente entram também os modelos do esquema bruto.
VARS = json.dumps({"com_brutos": COM_BRUTOS})
PROJETO = DbtProject(project_dir=DBT_DIR, profiles_dir=DBT_DIR, target_path=Path("target") / "dagster")
_env = {**os.environ, "DBT_PROFILES_DIR": str(DBT_DIR)}
if not (DBT_DIR / "dbt_packages" / "dbt_utils").exists():
    subprocess.run([dbt_carga.dbt_exe(), "deps", "--quiet"], cwd=DBT_DIR, check=True, env=_env)
subprocess.run([dbt_carga.dbt_exe(), "parse", "--quiet", "--target-path", str(PROJETO.target_path), "--vars", VARS],
               cwd=DBT_DIR, check=True, env=_env)


class Tradutor(DagsterDbtTranslator):
    def get_asset_spec(self, manifest, unique_id, project):
        spec = super().get_asset_spec(manifest, unique_id, project)
        node = (manifest.get("nodes", {}).get(unique_id) or manifest.get("sources", {}).get(unique_id) or {})
        camada = (node.get("fqn") or ["", "outros"])[1] if node.get("resource_type") == "model" else node.get("resource_type", "dbt")
        return spec.replace_attributes(group_name=f"dbt_{camada}")


@dbt_assets(manifest=PROJETO.manifest_path, project=PROJETO, dagster_dbt_translator=Tradutor())
def modelos_dbt(context: dg.AssetExecutionContext, dbt: DbtCliResource):
    # cautious: num subconjunto, só roda testes cujos pais foram todos selecionados
    yield from dbt.cli(["build", "--vars", VARS, "--indirect-selection", "cautious"], context=context).stream()


# --- qualidade ---------------------------------------------------------------------------------------------------

@dg.asset(key=dg.AssetKey(["qualidade"]), deps=[ULTIMO_PASSO], group_name="qualidade", kinds={"python"},
          description="python -m pipeline_br check: fontes, web/data (contratos Pandera inclusos) e warehouse.")
def qualidade(context: dg.AssetExecutionContext) -> dg.MaterializeResult:
    r = subprocess.run([sys.executable, "-m", "pipeline_br", "check"], cwd=ROOT, capture_output=True, text=True)
    resumo = next((ln for ln in r.stdout.splitlines() if ln.startswith("== resumo")), "")
    context.log.info(r.stdout[-6000:])
    if r.returncode:
        raise dg.Failure(f"check com FAIL: {resumo}")
    return dg.MaterializeResult(metadata={"resumo": resumo})


# --- jobs e schedule ---------------------------------------------------------------------------------------------

job_completo = dg.define_asset_job("atualizacao_completa", selection=dg.AssetSelection.all(),
                                   description="Todos os passos do pipeline, a carga, os modelos dbt e a qualidade.")
job_dbt = dg.define_asset_job("so_dbt", selection=dg.AssetSelection.groups("carga") | dg.AssetSelection.assets(modelos_dbt),
                              description="Só a carga de web/data e os modelos dbt (rápido, sem refazer o pipeline).")

mensal = dg.ScheduleDefinition(name="mensal", job=job_completo, cron_schedule="17 7 3 * *", execution_timezone="UTC",
                               description="Dia 3 de cada mês, depois da coleta mensal do GitHub Actions (data.yml).")

defs = dg.Definitions(
    assets=[*ASSETS_PIPELINE, carga_web, modelos_dbt, qualidade],
    jobs=[job_completo, job_dbt],
    schedules=[mensal],
    resources={"dbt": DbtCliResource(project_dir=PROJETO, profiles_dir=str(DBT_DIR))},
)
