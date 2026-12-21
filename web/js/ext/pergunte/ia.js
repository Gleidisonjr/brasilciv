// Modo IA (opcional): a pergunta em português vira SQL por um LLM, com a chave do próprio usuário.
// A chave fica só neste navegador (sessionStorage, ou localStorage se a pessoa pedir) e vai direto do navegador
// para o provedor escolhido; o site não tem servidor e nunca a vê.

const KEY = "pergunte:ia";

export const PROVEDORES = {
  anthropic: { nome: "Anthropic (Claude)", modelo: "claude-sonnet-5-6", url: "https://api.anthropic.com/v1/messages" },
  openai: { nome: "OpenAI ou compatível", modelo: "gpt-4.1-mini", url: "https://api.openai.com/v1/chat/completions" },
};

export function loadSettings() {
  for (const st of [sessionStorage, localStorage]) {
    try {
      const v = JSON.parse(st.getItem(KEY) || "null");
      if (v) return { ...v, lembrar: st === localStorage };
    } catch {
      /* armazenamento indisponível */
    }
  }
  return { provedor: "anthropic", modelo: PROVEDORES.anthropic.modelo, url: PROVEDORES.anthropic.url, chave: "", lembrar: false };
}

export function saveSettings(s) {
  const { lembrar, ...v } = s;
  try {
    sessionStorage.removeItem(KEY);
    localStorage.removeItem(KEY);
    (lembrar ? localStorage : sessionStorage).setItem(KEY, JSON.stringify(v));
  } catch {
    /* armazenamento indisponível */
  }
}

export function forget() {
  try {
    sessionStorage.removeItem(KEY);
    localStorage.removeItem(KEY);
  } catch {
    /* nada */
  }
}

function systemPrompt(schema) {
  return `Você escreve UMA consulta SQL para DuckDB que responde à pergunta do usuário sobre os municípios do Brasil.
Há uma só tabela, municipios, com uma linha por município. Colunas (nome: tipo — descrição):
${schema}
Regras:
- Responda só com o SQL, sem explicação e sem cercas de código.
- Apenas SELECT (pode usar WITH). Nada de criar, alterar ou ler arquivos.
- Quando a resposta listar municípios, inclua as colunas geoid, name AS municipio e state AS uf.
- Quando agregar por estado, chame a coluna da UF de uf.
- Taxas por habitante usam population (estimativa de 2026). Proporções (share, broadband etc.) estão entre 0 e 1.
- Use LIMIT 50 ou menos, a não ser que a pergunta peça outra coisa. Arredonde com round().`;
}

function cleanSql(text) {
  let s = String(text || "").trim();
  const m = s.match(/```(?:sql)?\s*([\s\S]*?)```/i);
  if (m) s = m[1].trim();
  return s.replace(/;\s*$/, "");
}

/** Pergunta → SQL. schema: texto com as colunas. Lança erro legível se o provedor recusar. */
export async function perguntaParaSql(pergunta, schema, s) {
  const sys = systemPrompt(schema);
  let r, text;
  if (s.provedor === "anthropic") {
    r = await fetch(s.url || PROVEDORES.anthropic.url, {
      method: "POST",
      headers: {
        "content-type": "application/json", "x-api-key": s.chave, "anthropic-version": "2023-06-01",
        "anthropic-dangerous-direct-browser-access": "true",
      },
      body: JSON.stringify({ model: s.modelo, max_tokens: 1000, system: sys, messages: [{ role: "user", content: pergunta }] }),
    });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j?.error?.message || `HTTP ${r.status}`);
    text = (j.content || []).filter((c) => c.type === "text").map((c) => c.text).join("\n");
  } else {
    r = await fetch(s.url || PROVEDORES.openai.url, {
      method: "POST",
      headers: { "content-type": "application/json", authorization: `Bearer ${s.chave}` },
      body: JSON.stringify({ model: s.modelo, temperature: 0, messages: [{ role: "system", content: sys }, { role: "user", content: pergunta }] }),
    });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j?.error?.message || `HTTP ${r.status}`);
    text = j.choices?.[0]?.message?.content || "";
  }
  const sql = cleanSql(text);
  if (!/^\s*(with|select)\b/i.test(sql)) throw new Error("o modelo não devolveu uma consulta SELECT");
  return sql;
}
