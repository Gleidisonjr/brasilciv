// Hover tooltips for the map-art layers (HTML strings; every data value is escaped). Each says where the number comes
// from and the caveat that matters for it (FAF values are model estimates; bases have no published headcount; the
// trade arc is a drawing aid; curated landmarks are an editorial pick).
import { esc, compact, int, pct } from "../../format.js";
import { FORT_KINDS, fortKind, WONDER_KINDS } from "../../render/art/sites.js";
import { MODE_STYLE } from "../../render/art/improvements.js";

const muted = (s) => `<span class="muted">${s}</span>`;
const num = (n, d = 1) => (n == null || !Number.isFinite(n) ? "–" : compact(n));
const sign = (x) => (x > 0 ? "+" : x < 0 ? "−" : "±");

function usd(n) {
  if (n == null || !Number.isFinite(n)) return "–";
  const a = Math.abs(n);
  if (a >= 1e12) return `$${(n / 1e12).toFixed(2)} trillion`;
  if (a >= 1e9) return `$${(n / 1e9).toFixed(a >= 1e10 ? 1 : 2)} billion`;
  if (a >= 1e6) return `$${(n / 1e6).toFixed(1)} million`;
  return `$${int(n)}`;
}

const HUB_NAME = { L: "Large hub", M: "Medium hub", S: "Small hub", N: "Nonhub primary airport" };
const PORT_TYPE = { coastal: "Coastal port", great_lakes: "Great Lakes port", inland: "Inland river port" };

export const tips = {
  port(p, m) {
    const TYPE = { coastal: "Porto marítimo", inland: "Porto fluvial", great_lakes: "Porto lacustre" };
    const KIND = { organizado: "porto organizado", tup: "terminal de uso privado (TUP)" };
    const head = [TYPE[p.type] || "Porto", KIND[p.kind]].filter(Boolean).join(" · ");
    const lines = [`<b>${esc(p.name)}</b> ${muted(esc([p.city, p.state].filter(Boolean).join(", ")))}`, esc(head)];
    if (p.tons != null) {
      let ln = `<b>${num(p.tons)}</b> toneladas movimentadas em ${esc(p.year ?? "")}`;
      if (p.tons_prev) {
        const g = p.tons / p.tons_prev - 1;
        ln += muted(` (${sign(g)}${Math.abs(g * 100).toFixed(1).replace(".", ",")}% sobre ${esc(p.year - 1)})`);
      }
      lines.push(ln);
      if (p.rank) lines.push(`${esc(p.rank)}ª instalação portuária do país em carga`);
      if (p.exports != null || p.imports != null) lines.push(`Embarque ${num(p.exports)} t · desembarque ${num(p.imports)} t`);
      if (p.foreign != null || p.domestic != null) lines.push(`Longo curso ${num(p.foreign)} t · cabotagem e interior ${num(p.domestic)} t`);
      if (p.tons_next != null) lines.push(muted(`${esc(p.year_next)} (${esc(p.months_next)} meses): ${num(p.tons_next)} t`));
    }
    const v = m?.data?.infrastructure?.vintage?.ports;
    lines.push(muted(esc(v || "Natural Earth 1:10m: posição do porto, sem dados de carga.")));
    return lines.join("<br>");
  },
  airport(a, m) {
    const HUB = { L: "Aeroporto grande", M: "Aeroporto médio", S: "Aeroporto pequeno", N: "Aeroporto regional" };
    const lines = [`<b>${esc(a.id)} · ${esc(a.name)}</b> ${muted(esc([a.city, a.state].filter(Boolean).join(", ")))}`];
    lines.push(esc(HUB[a.hub] || "Aeroporto") + (a.icao ? muted(` · ${esc(a.icao)}`) : ""));
    if (a.enplanements != null) {
      let ln = `<b>${num(a.enplanements)}</b> passageiros embarcados em ${esc(a.year)}`;
      if (a.enplanements_prev) {
        const g = a.enplanements / a.enplanements_prev - 1;
        ln += muted(` (${sign(g)}${Math.abs(g * 100).toFixed(1).replace(".", ",")}% sobre ${esc(a.year - 1)})`);
      }
      lines.push(ln);
    }
    if (a.cargo_kg != null && a.cargo_kg > 0) lines.push(`${num(a.cargo_kg / 1000)} t de carga embarcada`);
    if (a.enplanements_next != null) lines.push(muted(`${esc(a.year_next)} (${esc(a.months_next)} meses): ${num(a.enplanements_next)} embarques`));
    const v = m?.data?.infrastructure?.vintage?.airports;
    lines.push(muted(esc(v || "Natural Earth 1:10m; o porte segue a escala do mapa, não o número de passageiros.")));
    return lines.join("<br>");
  },
  // brasilciv: trechos de rodovia, ferrovia e linha de transmissão (linhas do infrastructure.json) e subestações
  road(row, m) {
    const infra = m?.data?.infrastructure || {};
    const cls = infra.road_classes?.[row[2]]?.name || "Rodovia";
    const lines = [`<b>${esc(row[3] || "Rodovia")}</b>`, esc(cls)];
    lines.push(muted(esc(infra.vintage?.roads || "")));
    return lines.join("<br>");
  },
  rail(row, m) {
    const infra = m?.data?.infrastructure || {};
    const tier = infra.rail_tiers?.[row[2]]?.name || "Ferrovia";
    const lines = [`<b>${esc(row[3] || "Ferrovia")}</b>`, esc(tier)];
    if (row[4]) lines.push(esc(row[4]));
    lines.push(muted(esc(infra.vintage?.rail || "")));
    return lines.join("<br>");
  },
  power(row, m) {
    const doc = m?.data?.power || {};
    const ln = doc.lines?.[row[4]] || {};
    const lines = [`<b>${esc(ln.name || "Linha de transmissão")}</b>`, `${esc(row[3] ?? ln.kv ?? "")} kV · ${esc(doc.tiers?.[row[2]]?.name || "")}`];
    if (ln.owner) lines.push(esc(ln.owner));
    if (ln.since) lines.push(`Em operação desde ${esc(ln.since)}`);
    lines.push(muted(esc(doc.vintage || "")));
    return lines.join("<br>");
  },
  substation(x, m) {
    const doc = m?.data?.power || {};
    const lines = [`<b>${esc(x.name || "Subestação")}</b> ${muted(esc(x.state || ""))}`, `Subestação · ${esc(x.kv_label || x.kv || "")} kV`];
    if (x.owner) lines.push(esc(x.owner));
    if (x.since) lines.push(`Em operação desde ${esc(x.since)}`);
    lines.push(muted(esc(doc.vintage || "")));
    return lines.join("<br>");
  },
  fort(f, m) {
    const comp = m.data.military?.components?.find((c) => c.id === f.component);
    const name = comp?.name || FORT_KINDS[fortKind(f.component)]?.name || "Defense site";
    const tier = { major: "Major installation", base: "Base", site: "Site" }[f.tier] || "";
    const status = { act: "", semi: " · semi-active", care: " · caretaker status" }[f.status] ?? "";
    const lines = [
      `<b>${esc(f.name)}</b> ${muted(esc(f.state || ""))}`,
      `${esc(name)}${f.joint ? " · joint base" : ""} · ${esc(tier)}${esc(status)}`,
    ];
    if (f.area_km2 != null) lines.push(`Boundary ${int(f.area_km2)} km²`);
    lines.push(muted("DoD MIRTA. Sized by boundary area: no per-base headcount is published."));
    return lines.join("<br>");
  },
  range(r, m) {
    const comp = m.data.military?.components?.find((c) => c.id === r.component);
    return [
      `<b>${esc(r.name)}</b> ${muted(esc(r.state || ""))}`,
      `Restricted ground · ${esc(comp?.name || "")} · ${int(r.area_km2)} km²`,
      muted("One of the 30 largest DoD boundaries (MIRTA), drawn on the hexes it covers."),
    ].join("<br>");
  },
  wonder(x, m) {
    const KIND = { natural: "Maravilha natural", university: "Grande universidade", landmark: "Patrimônio" };
    const k = KIND[x.kind] || "Maravilha";
    const rule = m.data.wonders?.rules?.find((r) => r.id === x.rule);
    const mt = x.metrics || {};
    const lines = [`<b>${esc(x.name)}</b> ${muted(esc([x.state].filter(Boolean).join("")))}`];
    if (x.rule === "research_university") {
      lines.push(`${esc(k)} · ${esc(x.rank)}ª no Ranking Universitário Folha ${esc(mt.year ?? "")}`);
    } else if (x.rule === "unesco") {
      lines.push(`Patrimônio Mundial da UNESCO${mt.category === "natural" ? " (natural)" : " (cultural)"} · inscrito em ${esc(mt.inscribed ?? "")}`);
    } else {
      lines.push(`${esc(k)} · ${esc(x.rank)}º parque nacional mais visitado`);
      lines.push(mt.visits != null ? `<b>${num(mt.visits)}</b> visitas em ${esc(mt.year)}` : muted(`visitas de ${esc(mt.year)} não publicadas na fonte`));
    }
    if (rule?.text) lines.push(muted(esc(rule.text)));
    return lines.join("<br>");
  },
  route(rt, m) {
    const r = rt.route;
    const t = m.data.trade || {};
    const a = rt.a?.short || rt.a?.name || r.a, b = rt.b?.short || rt.b?.name || r.b;
    const modes = Object.entries(r.modes || {}).filter(([, v]) => v >= 0.05).sort((p, q) => q[1] - p[1])
      .map(([k, v]) => `${esc(MODE_STYLE[k]?.label || k)} ${Math.round(v * 100)}%`).join(" · ");
    const com = t.commodities?.[r.top_commodity];
    const lines = [
      `<b>${esc(a)} ⇄ ${esc(b)}</b> ${muted(`trade route #${esc(r.rank)}`)}`,
      `<b>${usd(r.value_musd * 1e6)}</b> of freight a year, ${num(r.tons_k * 1e3)} short tons (FAF ${esc(t.year ?? "")} estimate)`,
    ];
    if (modes) lines.push(modes);
    if (com) lines.push(`Top commodity: ${esc(com)}`);
    lines.push(muted("Both directions summed. Drawn as an arc between each zone's largest city: FAF records where freight starts and ends, not its route."));
    return lines.join("<br>");
  },
};
