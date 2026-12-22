"""Peças do workflow mensal de dados (.github/workflows/data.yml). O catálogo das coletas é tools/coletas.toml.

    python tools/atualiza.py matriz [--mes 12] [--coletas "mensal" | "tudo" | "id1,id2"]
        lista, em JSON, os trabalhos do mês (o workflow cria um job para cada)
    python tools/atualiza.py coletar <id> <pasta>
        roda uma coleta com limite de tempo e grava <pasta>/situacao.json; termina sempre com sucesso
    python tools/atualiza.py aplicar <pasta dos artefatos>
        confere cada coleta (arquivos esperados, colunas e nº de linhas) e copia para raw_* só as boas
    python tools/atualiza.py relatorio
        escreve pr-body.md, o texto do pull request

Coleta que falha não derruba nada: vira uma linha no relatório e o dado anterior continua. Só usa a biblioteca padrão.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tomllib
import unicodedata
from pathlib import Path

ROOT = Path(os.environ.get("BRASILCIV_ROOT") or Path(__file__).resolve().parents[1])
CATALOGO = Path(__file__).with_name("coletas.toml")
ESTADO = ROOT / "coletas-aplicadas.json"   # o que entrou, para o relatório e para desfazer se o build falhar
ANTERIOR = ROOT / "_anterior"              # cópia dos arquivos substituídos
MEMORIA_KB = 14_000_000                    # abaixo dos 16 GB do servidor: sem isso, um estouro derruba a máquina


# ---------------------------------------------------------------- catálogo
def catalogo() -> list[dict]:
    """Lista de execuções: uma por coleta, ou uma por parte quando a coleta é dividida."""
    out = []
    for c in tomllib.loads(CATALOGO.read_text(encoding="utf-8"))["coleta"]:
        partes = c.get("partes")
        for i, args in enumerate(partes or [c.get("args", "")]):
            e = {k: v for k, v in c.items() if k not in ("partes", "relatorios")}
            e.update(args=args, grupo=c["id"], id=f"{c['id']}-{i + 1}" if partes else c["id"], partes=len(partes or [1]))
            e["relatorio"] = c["relatorios"][i] if "relatorios" in c else c.get("relatorio", "coleta.json")
            out.append(e)
    return out


def escolher(coletas: str, mes: int) -> list[dict]:
    todas = catalogo()
    pedido = (coletas or "").replace(",", " ").split()
    if not pedido or pedido == ["do-mes"]:
        return [e for e in todas if e["meses"] == "todos" or mes in e["meses"]]
    if pedido == ["mensal"]:
        return [e for e in todas if e["meses"] == "todos"]
    if pedido == ["tudo"]:
        return todas
    if pedido == ["nenhuma"]:
        return []
    conhecidos = {e["id"] for e in todas} | {e["grupo"] for e in todas}
    if erro := [p for p in pedido if p not in conhecidos]:
        sys.exit(f"coleta desconhecida: {', '.join(erro)}. Opções: {', '.join(sorted({e['grupo'] for e in todas}))}")
    return [e for e in todas if e["id"] in pedido or e["grupo"] in pedido]


def cmd_matriz(a) -> int:
    sel = escolher(a.coletas, a.mes or dt.date.today().month)
    print(json.dumps([{"id": e["id"], "pip": e.get("pip", ""), "minutos": e["minutos"] + 10} for e in sel]))
    return 0


# ---------------------------------------------------------------- coletar
def ler_relatorios(pasta: Path) -> dict[str, dict]:
    """Junta os coleta*.json numa forma só: {alvo: {ok, erro, edicao, linhas}}. Cada script grava de um jeito:
    {"alvo": {"ok": true}}, {"alvo": {"status": "ok"}} ou, na raiz, {"status": "ok"}; chaves que não são dicionário
    (ex.: "_queimadas_total") são ignoradas."""
    out: dict[str, dict] = {}
    for p in sorted(pasta.glob("coleta*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if not isinstance(d, dict):
            continue
        itens = {p.stem.replace("coleta_", ""): d} if isinstance(d.get("status"), str) else d
        for alvo, r in itens.items():
            if not isinstance(r, dict) or alvo.startswith("_"):
                continue
            bom = r["ok"] if "ok" in r else str(r.get("status", "ok")) not in ("erro", "andamento", "falhou")
            out[alvo] = {"ok": bool(bom), "erro": str(r.get("erro") or "")[:300], "edicao": str(r.get("edicao") or "")[:120]}
    return out


def limitar_memoria():
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (MEMORIA_KB * 1024, MEMORIA_KB * 1024))


def cmd_coletar(a) -> int:
    e = next(x for x in catalogo() if x["id"] == a.id)
    pasta = Path(a.pasta).resolve()
    saida = pasta / "dados"
    saida.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(ROOT / "tools" / e["script"]), str(saida), *e["args"].split()]
    print("$", " ".join(cmd), flush=True)
    erro, t0 = "", dt.datetime.now()
    p = subprocess.Popen(cmd, cwd=ROOT, start_new_session=True, preexec_fn=limitar_memoria if sys.platform == "linux" else None)
    try:
        rc = p.wait(timeout=e["minutos"] * 60)
        if rc:
            erro = f"o script terminou com código {rc}" + (" (morto, provável falta de memória)" if rc in (-9, 137) else "")
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)  # mata também os 7z abertos pelo script
        p.wait()
        erro = f"passou do limite de {e['minutos']} minutos"
    alvos = ler_relatorios(saida)
    ruins = [f"{k}: {v['erro'] or 'sem detalhe'}" for k, v in alvos.items() if not v["ok"]]
    if not erro and ruins:
        erro = "; ".join(ruins)
    if not erro:
        faltam = [g for g in e["arquivos"] if not list(saida.glob(g))]
        # numa coleta em partes, cada parte pode gerar só alguns dos arquivos; o conjunto é conferido no aplicar
        if faltam and (e["partes"] == 1 or len(faltam) == len(e["arquivos"])):
            erro = "não gerou " + ", ".join(faltam)
    sit = {"id": e["id"], "ok": not erro, "erro": re.sub(r"\s+", " ", erro)[:500],
           "edicao": "; ".join(dict.fromkeys(v["edicao"] for v in alvos.values() if v["edicao"]))[:200],
           "minutos": round((dt.datetime.now() - t0).total_seconds() / 60, 1)}
    (pasta / "situacao.json").write_text(json.dumps(sit, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(sit, ensure_ascii=False))
    if erro:
        print(f"::warning title=Coleta {e['id']} falhou::{sit['erro']}. O dado anterior continua valendo.")
    return 0


# ---------------------------------------------------------------- aplicar
def abre(p: Path):
    return gzip.open(p, "rt", encoding="utf-8", errors="replace", newline="") if p.name.endswith(".gz") \
        else open(p, encoding="utf-8", errors="replace", newline="")


def medir(p: Path) -> tuple[int, set[str]]:
    with abre(p) as f:
        r = csv.reader(f)
        cab = set(next(r, []))
        return sum(1 for _ in r), cab


def comparar(novo: Path, velho: Path, minimo: float) -> str:
    """Motivo para recusar o arquivo novo, ou texto vazio. Protege contra download cortado e mudança de formato."""
    if novo.stat().st_size == 0:
        return f"{novo.name} veio vazio"
    if not velho.exists():
        return ""
    if re.search(r"\.csv(\.gz)?$", novo.name):
        (n, cn), (v, cv) = medir(novo), medir(velho)
        if faltam := cv - cn:
            return f"{novo.name} mudou de formato (faltam as colunas {', '.join(sorted(faltam)[:5])})"
        if n < v * minimo:
            return f"{novo.name} veio com {n} linhas; o anterior tem {v}"
    elif novo.suffix not in (".json", ".txt") and novo.stat().st_size < velho.stat().st_size * min(minimo, 0.5):
        return f"{novo.name} veio com {novo.stat().st_size} bytes; o anterior tem {velho.stat().st_size}"
    return ""


def eh_relatorio(p: Path) -> bool:
    return bool(re.fullmatch(r"coleta(_.+)?\.json", p.name))


def juntar_relatorio(novo: Path, destino: Path):
    d = json.loads(novo.read_text(encoding="utf-8"))
    if destino.exists() and not isinstance(d.get("status"), str):
        velho = json.loads(destino.read_text(encoding="utf-8"))
        d = {**velho, **d} if isinstance(velho, dict) else d
    destino.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def cmd_aplicar(a) -> int:
    art = Path(a.pasta)
    esperadas = set(a.esperadas.replace(",", " ").split()) if a.esperadas else None
    execucoes = [e for e in catalogo() if (e["id"] in esperadas if esperadas is not None else (art / e["id"]).exists())]
    grupos: dict[str, list[dict]] = {}
    for e in execucoes:
        grupos.setdefault(e["grupo"], []).append(e)
    linhas = []
    for g, partes in grupos.items():
        e0 = partes[0]
        destino = ROOT / e0["destino"]
        motivo, sits = "", []
        if len(partes) != e0["partes"]:
            motivo = f"só {len(partes)} de {e0['partes']} partes foram pedidas"
        for e in partes:
            f = art / e["id"] / "situacao.json"
            s = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"ok": False, "erro": "o servidor não devolveu resultado"}
            sits.append(s)
            if not s["ok"] and not motivo:
                motivo = (f"parte {e['id'].rsplit('-', 1)[1]}: " if len(partes) > 1 else "") + s["erro"]
        arquivos = [(e, p) for e in partes for p in sorted((art / e["id"] / "dados").rglob("*")) if p.is_file()]
        dados = [(e, p) for e, p in arquivos if not eh_relatorio(p)]
        if not motivo:
            nomes = [p for _, p in dados]
            if faltam := [x for x in e0["arquivos"] if not any(p.match(x) for p in nomes)]:
                motivo = "não gerou " + ", ".join(faltam)
        if not motivo:
            for e, p in dados:
                if motivo := comparar(p, destino / p.relative_to(art / e["id"] / "dados"), e0.get("minimo", 0.8)):
                    break
        reg = {"grupo": g, "nome": e0["nome"], "destino": e0["destino"].split("/")[0], "ok": not motivo, "erro": motivo,
               "edicao": "; ".join(dict.fromkeys(s.get("edicao", "") for s in sits if s.get("edicao"))),
               "minutos": round(sum(s.get("minutos", 0) for s in sits), 1), "novos": [], "trocados": []}
        if not motivo:
            guarda = ANTERIOR / g
            alvo_de = lambda e, p: destino / (e["relatorio"] if p.name == "coleta.json" else p.relative_to(art / e["id"] / "dados"))  # noqa: E731
            alvos = [alvo_de(e, p) for e, p in arquivos]
            for velho in {v for pad in e0.get("limpar", []) for v in destino.glob(pad)} | {t for t in alvos if t.exists()}:
                rel = str(velho.relative_to(ROOT))
                (guarda / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(velho, guarda / rel)
                reg["trocados"].append(rel)
                if velho not in alvos:
                    velho.unlink()
            for (e, p), t in zip(arquivos, alvos):
                t.parent.mkdir(parents=True, exist_ok=True)
                rel = str(t.relative_to(ROOT))
                if rel not in reg["trocados"] and rel not in reg["novos"]:
                    reg["novos"].append(rel)
                juntar_relatorio(p, t) if eh_relatorio(p) else shutil.copy2(p, t)
        linhas.append(reg)
        print(f"{'ok    ' if reg['ok'] else 'FALHOU'} {g}: {reg['edicao'] if reg['ok'] else motivo}")
    ESTADO.write_text(json.dumps(linhas, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


def desfazer(pastas: list[str], motivo: str) -> tuple[list[str], set[str]]:
    """Volta ao dado anterior nas pastas raw_* indicadas (usado pelo build_disponivel quando um passo quebra).
    Devolve os nomes das coletas desfeitas e as pastas em que mexeram."""
    if not ESTADO.exists():
        return [], set()
    est, voltou, onde = json.loads(ESTADO.read_text(encoding="utf-8")), [], set()
    # do último para o primeiro: duas coletas podem ter mexido no mesmo coleta.json
    for r in reversed(est):
        if not r["ok"] or r["destino"] not in pastas:
            continue
        for rel in r["novos"]:
            (ROOT / rel).unlink(missing_ok=True)
        for rel in r["trocados"]:
            shutil.copy2(ANTERIOR / r["grupo"] / rel, ROOT / rel)
        r.update(ok=False, erro=motivo)
        voltou.append(r["grupo"])
        onde.add(r["destino"])
    ESTADO.write_text(json.dumps(est, ensure_ascii=False, indent=1), encoding="utf-8")
    return voltou, onde


# ---------------------------------------------------------------- relatório
def limpa(s: str, n=220) -> str:
    s = "".join(c for c in str(s) if unicodedata.category(c)[0] != "C").replace("|", "/")
    s = re.sub(r"\s*<(!DOCTYPE|html|!--).*", " (página de erro)", s, flags=re.I | re.S)
    s = re.sub(r"https?://\S+", lambda m: m.group(0).split("?")[0], s).replace("@", "@\u200b")
    return s if len(s) <= n else s[:n] + "…"


def cmd_relatorio(a) -> int:
    est = json.loads(ESTADO.read_text(encoding="utf-8")) if ESTADO.exists() else []
    boas, ruins = [r for r in est if r["ok"]], [r for r in est if not r["ok"]]
    q = ROOT / "quality-report.txt"
    qtxt = q.read_text(encoding="utf-8", errors="replace").strip() if q.exists() else ""
    ano_base = tomllib.loads(CATALOGO.read_text(encoding="utf-8"))["ano_base"]
    L = [f"Atualização automática dos dados{f' (execução {a.numero})' if a.numero else ''}.", "",
         f"**{len(boas)} de {len(est)} coletas deram certo.** " +
         ("Nas outras, o site continua com o dado anterior: nada foi perdido." if ruins else "Nenhuma falhou."), ""]
    if dt.date.today().year > ano_base:
        L += [f"> **Virada do ano:** as coletas ainda pedem dados até {ano_base}. Veja a seção \"Virada do ano\" em `docs/OPERACAO.md`.", ""]
    if ruins:
        L += ["### Não atualizadas desta vez", "", "| Coleta | O que aconteceu |", "|---|---|"]
        L += [f"| {r['nome']} (`{r['grupo']}`) | {limpa(r['erro'])} |" for r in ruins] + [""]
    if boas:
        L += ["### Atualizadas", "", "| Coleta | Edição |", "|---|---|"]
        L += [f"| {r['nome']} | {limpa(r['edicao'], 110) or 'n/d'} |" for r in boas] + [""]
    for titulo, arq in (("Arquivos do site que mudaram", "mudancas.txt"), ("Passos do build", "build-plano.md")):
        p = ROOT / arq
        if p.exists() and (t := p.read_text(encoding="utf-8").strip()):
            L += [f"<details><summary>{titulo}</summary>", "", t if arq.endswith(".md") else f"```\n{t[-6000:]}\n```", "", "</details>", ""]
    if qtxt:
        L += ["<details><summary>Verificação de qualidade</summary>", "", "```", "\n".join(qtxt.splitlines()[-40:]), "```", "", "</details>", ""]
    L += ["Antes de aceitar: confira a lista acima e, se quiser, abra o site com estes dados. Passo a passo em `docs/OPERACAO.md`."]
    (ROOT / "pr-body.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = ap.add_subparsers(dest="cmd", required=True)
    m = s.add_parser("matriz"); m.add_argument("--mes", type=int); m.add_argument("--coletas", default=""); m.set_defaults(f=cmd_matriz)
    c = s.add_parser("coletar"); c.add_argument("id"); c.add_argument("pasta"); c.set_defaults(f=cmd_coletar)
    p = s.add_parser("aplicar"); p.add_argument("pasta"); p.add_argument("--esperadas", default=""); p.set_defaults(f=cmd_aplicar)
    r = s.add_parser("relatorio"); r.add_argument("--numero", default=""); r.set_defaults(f=cmd_relatorio)
    a = ap.parse_args()
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
