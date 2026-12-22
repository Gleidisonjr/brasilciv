"""Imprime as tabelas antes × depois (Markdown) a partir de docs/desempenho/antes.json e depois.json."""
import json
import re
from pathlib import Path

D = Path(__file__).resolve().parents[2] / "docs" / "desempenho"
a, d = (json.loads((D / f"{n}.json").read_text())["cenarios"] for n in ("antes", "depois"))
NOMES = {"desktop_sem_limite": "Computador, rede sem limite", "desktop_4g_rapido": "Computador, 4G rápido",
         "celular_4g_rapido": "Celular (390×844), 4G rápido"}


def var(x, y):
    return f"{(y / x - 1) * 100:+.0f}%" if x else "–"


def mb(b):
    return f"{b / 1e6:.2f} MB"


print("| Cenário | Medida | Antes | Depois | Variação |\n|---|---|---:|---:|---:|")
for k, nome in NOMES.items():
    A, B = a[k]["mediana"], d[k]["mediana"]
    linhas = [("Tempo até o mapa", f"{A['tempo_ate_mapa_ms']/1000:.2f} s", f"{B['tempo_ate_mapa_ms']/1000:.2f} s", var(A['tempo_ate_mapa_ms'], B['tempo_ate_mapa_ms'])),
              ("Transferido até o mapa", mb(A['bytes_ate_mapa']), mb(B['bytes_ate_mapa']), var(A['bytes_ate_mapa'], B['bytes_ate_mapa'])),
              ("Requisições até o mapa", f"{A['requisicoes_ate_mapa']:.0f}", f"{B['requisicoes_ate_mapa']:.0f}", var(A['requisicoes_ate_mapa'], B['requisicoes_ate_mapa'])),
              ("Transferido na abertura (rede parada)", mb(A['bytes_total']), mb(B['bytes_total']), var(A['bytes_total'], B['bytes_total'])),
              ("Memória JS com o mapa pronto", f"{A['heap_mapa_mb']:.1f} MB", f"{B['heap_mapa_mb']:.1f} MB", var(A['heap_mapa_mb'], B['heap_mapa_mb'])),
              ("Memória JS parado", f"{A['heap_ocioso_mb']:.1f} MB", f"{B['heap_ocioso_mb']:.1f} MB", var(A['heap_ocioso_mb'], B['heap_ocioso_mb']))]
    if "bytes_com_paineis" in A:
        linhas += [("Transferido depois de abrir todos os painéis", mb(A['bytes_com_paineis']), mb(B['bytes_com_paineis']), var(A['bytes_com_paineis'], B['bytes_com_paineis'])),
                   ("Memória JS com todos os painéis", f"{A['heap_com_paineis_mb']:.1f} MB", f"{B['heap_com_paineis_mb']:.1f} MB", var(A['heap_com_paineis_mb'], B['heap_com_paineis_mb']))]
    linhas.append(("Visita repetida (recarregar), tempo até o mapa", f"{A['repetida_tempo_ate_mapa_ms']/1000:.2f} s", f"{B['repetida_tempo_ate_mapa_ms']/1000:.2f} s", var(A['repetida_tempo_ate_mapa_ms'], B['repetida_tempo_ate_mapa_ms'])))
    if "revisita_cache_vencido_bytes" in A:
        linhas += [("Revisita com cache HTTP vencido + painel Dados: transferido", mb(A['revisita_cache_vencido_bytes']), mb(B['revisita_cache_vencido_bytes']), var(A['revisita_cache_vencido_bytes'], B['revisita_cache_vencido_bytes'])),
                   ("Revisita com cache HTTP vencido: abrir Dados", f"{A['revisita_cache_vencido_dados_ms']/1000:.2f} s", f"{B['revisita_cache_vencido_dados_ms']/1000:.2f} s", var(A['revisita_cache_vencido_dados_ms'], B['revisita_cache_vencido_dados_ms']))]
    for i, (m, x, y, v) in enumerate(linhas):
        x, y = (re.sub(r"(\d)\.(\d)", r"\1,\2", t) for t in (x, y))  # vírgula decimal
        print(f"| {nome if i == 0 else ''} | {m} | {x} | {y} | {v} |")

print("\n**Tempo para abrir cada painel e trocar de lente (mediana, ms)**\n")
print("| Painel / lente | Computador sem limite: antes | depois | Computador 4G: antes | depois |\n|---|---:|---:|---:|---:|")
s, g = "desktop_sem_limite", "desktop_4g_rapido"
for campo in ("paineis_ms", "lentes_ms"):
    for k in a[s]["mediana"].get(campo, {}):
        nome = k.replace("btn-", "") if campo == "paineis_ms" else f"lente {k}"
        print(f"| {nome} | {a[s]['mediana'][campo][k]:.0f} | {d[s]['mediana'][campo].get(k, 0):.0f} | "
              f"{a[g]['mediana'][campo][k]:.0f} | {d[g]['mediana'][campo].get(k, 0):.0f} |")
