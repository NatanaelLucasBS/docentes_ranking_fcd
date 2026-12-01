/* Aplicação Frontend SPA/PWA — Ranking dos Docentes UFRN */

const state = {
  dimension: "geral",
  q: "",
  centro: "",
  id_unidade: "",
  regime: "",
  min_stars: "",
  page: 1,
  page_size: 20,
  allUnidades: [],
  compareIds: [],
};

function fmtInt(n) {
  return Number(n || 0).toLocaleString("pt-BR");
}

function fmtScore(n) {
  return n == null ? "—" : Number(n).toFixed(2).replace(".", ",");
}

function renderStars(value) {
  return value == null ? "Sem classificação" : `${Number(value).toLocaleString("pt-BR")} de 5 estrelas`;
}

function escapeHtml(s) {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

async function fetchJson(url) {
  const resp = await fetch(url, { signal: AbortSignal.timeout(10000) });
  if (!resp.ok) {
    throw new Error(resp.status === 503
      ? "Base do ranking indisponível."
      : "Falha ao consultar o servidor. Tente novamente.");
  }
  return resp.json();
}

async function initApp() {
  const status = document.getElementById("results-info");
  status.textContent = "Carregando ranking…";
  document.getElementById("btn-retry").hidden = true;
  try {
    const [health, filters] = await Promise.all([
      fetchJson("/api/v1/health"),
      fetchJson("/api/v1/filters"),
    ]);

    document.getElementById("kpi-docentes").textContent = fmtInt(health.total_docentes_ranqueados);
    document.getElementById("kpi-ciclo").textContent = health.codigo_ciclo ? `Ciclo ${health.codigo_ciclo}` : "";
    document.getElementById("kpi-projetos").textContent = fmtInt(health.total_projetos_carreira);
    document.getElementById("kpi-bolsas").textContent = fmtInt(health.total_bolsas_carreira);
    document.getElementById("kpi-canais").textContent = fmtInt(health.total_canais_verificados);
    document.getElementById("kpi-strip").hidden = false;

    const center = document.getElementById("f-centro");
    const regime = document.getElementById("f-regime");
    center.options.length = 1;
    regime.options.length = 1;
    filters.centros.forEach((c) => center.add(new Option(c.sigla_centro, c.sigla_centro)));
    filters.regimes.forEach((r) => regime.add(new Option(r.regime_trabalho, r.regime_trabalho)));
    center.value = state.centro;
    regime.value = state.regime;
    state.allUnidades = filters.unidades;
    populateUnidadesDropdown(state.centro);
    document.getElementById("f-unidade").value = state.id_unidade;
    await loadRanking();
  } catch (error) {
    status.textContent = errorMessage(error);
    document.getElementById("btn-retry").hidden = false;
  }
}

function errorMessage(error) {
  return error.message === "Base do ranking indisponível."
    ? error.message
    : "Não foi possível carregar os dados. Tente novamente.";
}

function populateUnidadesDropdown(centro) {
  const sel = document.getElementById("f-unidade");
  sel.innerHTML = '<option value="">Todas as unidades</option>';
  const list = centro
    ? state.allUnidades.filter((u) => u.sigla_centro === centro)
    : state.allUnidades;
  list.forEach((u) => {
    const opt = document.createElement("option");
    opt.value = u.id_unidade;
    opt.textContent = `${u.nome_unidade} (${u.qtd_docentes})`;
    sel.appendChild(opt);
  });
}

let rankingRequest = 0;

async function loadRanking() {
  const request = ++rankingRequest;
  const params = new URLSearchParams({
    dimension: state.dimension,
    q: state.q,
    centro: state.centro,
    id_unidade: state.id_unidade,
    regime: state.regime,
    min_stars: state.min_stars,
    page: String(state.page),
    page_size: String(state.page_size),
  });
  const status = document.getElementById("results-info");
  const retry = document.getElementById("btn-retry");
  const list = document.getElementById("ranking-list");
  const pagination = document.querySelector(".pagination");
  const filterCount = document.getElementById("filter-count");
  const activeFilters = [state.centro, state.id_unidade, state.regime, state.min_stars].filter(Boolean).length;
  document.getElementById("channels-note").hidden = state.dimension !== "canais";
  filterCount.hidden = !activeFilters;
  filterCount.textContent = `(${activeFilters})`;
  retry.hidden = true;
  status.textContent = "Carregando ranking…";
  pagination.hidden = true;
  list.replaceChildren();
  try {
    const data = await fetchJson(`/api/v1/ranking?${params}`);
    if (request !== rankingRequest) return;
    state.page = data.page;
    status.textContent = data.total
      ? `${fmtInt(data.total)} ${data.total === 1 ? "docente encontrado" : "docentes encontrados"}`
      : "Nenhum docente encontrado para os filtros selecionados.";
    pagination.hidden = data.total_pages <= 1;
    document.getElementById("page-info").textContent = `Página ${data.page} de ${data.total_pages}`;
    document.getElementById("btn-prev").disabled = data.page <= 1;
    document.getElementById("btn-next").disabled = data.page >= data.total_pages;
    renderRankingList(data.items);
  } catch (error) {
    if (request !== rankingRequest) return;
    status.textContent = errorMessage(error);
    retry.hidden = false;
  }
}

function renderRankingList(items) {
  const dimension = document.querySelector(".dim-pill.active").textContent;
  document.getElementById("ranking-list").innerHTML = items.map((d) => {
    const id = Number(d.id_servidor);
    const checked = state.compareIds.includes(id) ? "checked" : "";
    return `
      <article class="doc-card">
        <div class="rank-num">${Number(d.posicao_consulta)}º</div>
        <div>
          <button class="doc-name" onclick="openDossier(${id})">${escapeHtml(d.nome_completo)}</button>
          <p class="doc-meta">${escapeHtml(d.sigla_centro)} · ${escapeHtml(d.nome_unidade)}</p>
        </div>
        <div class="doc-score-col">
          <div class="doc-score-label">${escapeHtml(dimension)}</div>
          <div class="score-big">${fmtScore(d.score_dimensao_ativa)}</div>
          ${state.dimension === "geral" ? `<div class="stars-str">${renderStars(d.estrelas)}</div>` : ""}
        </div>
        <label class="compare-option">
          <input type="checkbox" ${checked} onchange="toggleCompare(${id}, this)"
            aria-label="Comparar ${escapeHtml(d.nome_completo)}" />
          Comparar
        </label>
      </article>
    `;
  }).join("");
}

/* SVG Radar de 5 Eixos (Docente vs Média do Centro) */
function buildRadarSvg(docScores, centerScores) {
  const labels = ["Sala", "Pesquisa/IC", "Ensino/Mon", "Extensão", "Canais"];
  const cx = 150, cy = 125, rMax = 82;
  const angles = labels.map((_, i) => -Math.PI / 2 + (i * 2 * Math.PI) / 5);

  function ptsFor(vals) {
    return vals
      .map((v, i) => {
        const r = (Math.min(100, Math.max(0, Number(v || 0))) / 100) * rMax;
        return `${(cx + r * Math.cos(angles[i])).toFixed(1)},${(cy + r * Math.sin(angles[i])).toFixed(1)}`;
      })
      .join(" ");
  }

  const rings = [0.25, 0.5, 0.75, 1.0]
    .map((f) => `<polygon points="${ptsFor([100*f, 100*f, 100*f, 100*f, 100*f])}" fill="none" stroke="var(--border)" stroke-width="1"/>`)
    .join("");

  const labelNodes = labels
    .map((lb, i) => {
      const lx = cx + (rMax + 26) * Math.cos(angles[i]);
      const ly = cy + (rMax + 18) * Math.sin(angles[i]);
      return `<text x="${lx.toFixed(1)}" y="${ly.toFixed(1)}" text-anchor="middle" dominant-baseline="middle" fill="var(--text)" font-size="11" font-weight="700">${lb}</text>`;
    })
    .join("");

  return `
    <svg viewBox="0 0 300 250" style="width:100%;max-width:320px;display:block;margin:0 auto;">
      ${rings}
      <polygon points="${ptsFor(centerScores)}" fill="rgba(148,163,184,0.20)" stroke="var(--text-muted)" stroke-width="1.5" stroke-dasharray="4,3"/>
      <polygon points="${ptsFor(docScores)}" fill="rgba(59,130,246,0.30)" stroke="var(--primary)" stroke-width="2.5"/>
      ${labelNodes}
    </svg>
  `;
}

/* SVG Linha do Tempo de Avaliação em Sala */
function buildTimelineSvg(hist) {
  if (!hist || !hist.length) {
    return '<p style="font-size:0.82rem;color:var(--text-muted);">Sem série histórica de avaliações disponível.</p>';
  }
  const w = 440, h = 175, padL = 34, padR = 16, padT = 18, padB = 30;
  const plotW = w - padL - padR, plotH = h - padT - padB;
  const n = hist.length;
  const xAt = (i) => padL + (n === 1 ? plotW / 2 : (i / (n - 1)) * plotW);
  const yAt = (val) => padT + (1 - (Math.min(10, Math.max(5, Number(val))) - 5) / 5) * plotH;

  const pathAtu = hist.map((r, i) => `${i === 0 ? "M" : "L"}${xAt(i).toFixed(1)},${yAt(r.media_atuacao_profissional).toFixed(1)}`).join(" ");
  const pathPos = hist.map((r, i) => `${i === 0 ? "M" : "L"}${xAt(i).toFixed(1)},${yAt(r.media_postura_profissional).toFixed(1)}`).join(" ");

  const firstLbl = `${hist[0].ano}.${hist[0].periodo}`;
  const lastLbl = `${hist[n - 1].ano}.${hist[n - 1].periodo}`;

  return `
    <svg viewBox="0 0 ${w} ${h}" style="width:100%;height:auto;">
      <line x1="${padL}" y1="${yAt(10)}" x2="${w-padR}" y2="${yAt(10)}" stroke="var(--border)" stroke-dasharray="3,3"/>
      <line x1="${padL}" y1="${yAt(7.5)}" x2="${w-padR}" y2="${yAt(7.5)}" stroke="var(--border)" stroke-dasharray="3,3"/>
      <line x1="${padL}" y1="${yAt(5)}" x2="${w-padR}" y2="${yAt(5)}" stroke="var(--border)"/>
      <text x="6" y="${yAt(10)+4}" fill="var(--text-muted)" font-size="11">10</text>
      <text x="6" y="${yAt(7.5)+4}" fill="var(--text-muted)" font-size="11">7,5</text>
      <text x="6" y="${yAt(5)+4}" fill="var(--text-muted)" font-size="11">5,0</text>
      <path d="${pathPos}" fill="none" stroke="var(--emerald)" stroke-width="2"/>
      <path d="${pathAtu}" fill="none" stroke="var(--primary)" stroke-width="2.5"/>
      <text x="${padL}" y="${h-8}" fill="var(--text-muted)" font-size="11">${firstLbl}</text>
      <text x="${w-padR}" y="${h-8}" text-anchor="end" fill="var(--text-muted)" font-size="11">${lastLbl} (${n} semestres)</text>
    </svg>
  `;
}

/* Modal Dossiê Completo */
async function openDossier(idServidor) {
  const modal = document.getElementById("dossier-modal");
  const body = document.getElementById("dossier-body");
  body.innerHTML = '<p role="status" id="dossier-loading">Carregando dossiê…</p>';
  const loading = body.firstElementChild;
  modal.showModal();
  let d;
  try {
    d = await fetchJson(`/api/v1/docentes/${idServidor}`);
  } catch (error) {
    loading.textContent = errorMessage(error);
    return;
  }
  if (!modal.open || !loading.isConnected) return;
  const cc = d.comparativo_centro || {};
  const radarSvg = buildRadarSvg(
    [d.score_avaliacao_aulas, d.score_pesquisa_bolsas, d.score_ensino_monitoria, d.score_extensao_bolsas, d.score_canais_ativos],
    [cc.media_avaliacao, cc.media_pesquisa, cc.media_ensino, cc.media_extensao, cc.media_canais]
  );

  const canaisLinks = (d.canais_ativos || [])
    .filter((c) => /^https?:\/\//i.test(c.url_canal || ""))
    .map(
      (c) =>
        `<a href="${escapeHtml(c.url_canal)}" target="_blank" rel="noopener noreferrer" class="btn-secondary" style="text-decoration:none;display:inline-block;">
          ${escapeHtml(c.plataforma)} &nearr;
        </a>`
    )
    .join("");

  const projRows = (d.projetos_e_bolsas || [])
    .slice(0, 30)
    .map(
      (p) => `
      <tr>
        <td><span class="chip">${escapeHtml(p.dimensao)}</span></td>
        <td>${p.ano_inicio || "--"}</td>
        <td><strong>${escapeHtml(p.titulo)}</strong></td>
        <td>${escapeHtml(p.papel_docente)}</td>
        <td><strong>${fmtInt(p.qtd_bolsas_remuneradas)}</strong></td>
      </tr>
    `
    )
    .join("");

  const oriBadges = (d.orientacoes_por_nivel || [])
    .map((o) => `<span class="chip">${escapeHtml(o.nivel_orientacao)}: <strong>${fmtInt(o.total_orientacoes)}</strong></span>`)
    .join("");

  body.innerHTML = `
    <div class="dossier-header">
      <div>
        <div style="font-size:0.78rem;color:var(--text-muted);font-weight:700;">
          #${d.posicao_geral} Geral na UFRN • #${d.posicao_centro} no ${escapeHtml(d.sigla_centro)} • #${d.posicao_unidade} na Unidade
        </div>
        <h2>${escapeHtml(d.nome_completo)}</h2>
        <div style="font-size:0.82rem;color:var(--text-muted);margin-top:0.2rem;">
          SIAPE ${escapeHtml(d.siape)} • ${escapeHtml(d.nome_unidade)} (${escapeHtml(d.sigla_centro)}) •
          Regime ${escapeHtml(d.regime_trabalho)} • Admissão: ${escapeHtml(d.data_admissao || "--")} (${Number(d.anos_carreira_ufrn || 0).toFixed(1)} anos)
        </div>
      </div>
      <div style="text-align:right;">
        <div class="score-big" style="color:var(--primary);">${fmtScore(d.score_final_ranking)}</div>
        <div class="stars-str">${renderStars(d.estrelas)}</div>
      </div>
    </div>

    <div class="dossier-grid">
      <div class="panel-card">
        <h3 style="font-size:0.92rem;margin-bottom:0.4rem;">Perfil Multidimensional vs. Média do ${escapeHtml(d.sigla_centro)}</h3>
        ${radarSvg}
        <div style="font-size:0.75rem;color:var(--text-muted);text-align:center;margin-bottom:0.7rem;">
          Azul: Docente • Tracejado: Média do ${escapeHtml(d.sigla_centro)} (${fmtScore(cc.media_final)} pts)
        </div>
        <table class="data-table" style="font-size:0.78rem;">
          <thead>
            <tr><th>Dimensão</th><th>Docente</th><th>Média ${escapeHtml(d.sigla_centro)}</th></tr>
          </thead>
          <tbody>
            <tr><td>Avaliação em Sala</td><td><strong>${fmtScore(d.score_avaliacao_aulas)}</strong></td><td>${fmtScore(cc.media_avaliacao)}</td></tr>
            <tr><td>Pesquisa &amp; Bolsas IC</td><td><strong>${fmtScore(d.score_pesquisa_bolsas)}</strong></td><td>${fmtScore(cc.media_pesquisa)}</td></tr>
            <tr><td>Ensino &amp; Monitoria</td><td><strong>${fmtScore(d.score_ensino_monitoria)}</strong></td><td>${fmtScore(cc.media_ensino)}</td></tr>
            <tr><td>Extensão &amp; Bolsas</td><td><strong>${fmtScore(d.score_extensao_bolsas)}</strong></td><td>${fmtScore(cc.media_extensao)}</td></tr>
            <tr><td>Canais Ativos</td><td><strong>${fmtScore(d.score_canais_ativos)}</strong></td><td>${fmtScore(cc.media_canais)}</td></tr>
          </tbody>
        </table>
      </div>

      <div class="panel-card">
        <h3 style="font-size:0.92rem;margin-bottom:0.5rem;">Evolução Histórica em Sala (Atuação vs. Postura)</h3>
        ${buildTimelineSvg(d.historico_avaliacoes)}
        <div style="margin-top:0.8rem;padding-top:0.7rem;border-top:1px solid var(--border);">
          <div style="font-size:0.8rem;font-weight:700;margin-bottom:0.4rem;">Orientações Acumuladas na Carreira</div>
          <div class="badge-row">${oriBadges || '<span class="chip">Sem registros</span>'}</div>
        </div>
        <div style="margin-top:0.8rem;">
          <div style="font-size:0.8rem;font-weight:700;margin-bottom:0.4rem;">Canais identificados</div>
          <div style="display:flex;flex-wrap:wrap;gap:0.4rem;">${canaisLinks || "Sem canais identificados."}</div>
        </div>
      </div>
    </div>

    <div class="panel-card" style="margin-top:1.1rem;">
      <h3 style="font-size:0.95rem;margin-bottom:0.25rem;">
        Histórico de Projetos e Bolsas Abertas na Carreira (${fmtInt(d.total_projetos_abertos_carreira)} projetos • ${fmtInt(d.total_bolsas_geradas_carreira)} bolsas remuneradas)
      </h3>
      <p style="font-size:0.78rem;color:var(--text-muted);margin-bottom:0.75rem;">
        Até 30 registros mais recentes dos Dados Abertos da UFRN.
      </p>
      <div style="overflow-x:auto;max-height:310px;overflow-y:auto;">
        <table class="data-table">
          <thead>
            <tr><th>Dimensão</th><th>Ano</th><th>Título do Projeto / Ação</th><th>Papel</th><th>Bolsas Remuneradas</th></tr>
          </thead>
          <tbody>${projRows || '<tr><td colspan="5">Nenhum projeto listado.</td></tr>'}</tbody>
        </table>
      </div>
    </div>
  `;
}

/* Comparador */
function toggleCompare(idServidor, checkbox) {
  if (checkbox.checked) {
    if (state.compareIds.length >= 4) {
      checkbox.checked = false;
      document.getElementById("tray-text").textContent = "Limite de quatro docentes";
      return;
    }
    if (!state.compareIds.includes(idServidor)) state.compareIds.push(idServidor);
  } else {
    state.compareIds = state.compareIds.filter((x) => x !== idServidor);
  }
  updateCompareTray();
}

function updateCompareTray() {
  const n = state.compareIds.length;
  document.getElementById("cmp-count").textContent = String(n);
  const tray = document.getElementById("compare-tray");
  document.getElementById("tray-text").textContent = n === 1 ? "1 selecionado" : `${n} selecionados`;
  const visible = n > 0 && !document.getElementById("view-ranking").hidden;
  tray.classList.toggle("visible", visible);
  document.querySelector("main").classList.toggle("has-comparison", visible);
}

async function loadCentrosView() {
  const tbody = document.querySelector("#centros-table tbody");
  tbody.innerHTML = '<tr><td colspan="8" role="status">Carregando centros…</td></tr>';
  let data;
  try {
    data = await fetchJson("/api/v1/centros");
  } catch (error) {
    tbody.innerHTML = `<tr><td colspan="8" role="status">${errorMessage(error)}</td></tr>`;
    return;
  }
  tbody.innerHTML = data.items
    .map(
      (c, i) => `
      <tr>
        <td><strong>#${i + 1}</strong></td>
        <td><strong>${escapeHtml(c.sigla_centro)}</strong> <span style="color:var(--text-muted);font-size:0.76rem;">${escapeHtml(c.nome_centro)}</span></td>
        <td>${fmtInt(c.qtd_docentes)}</td>
        <td><strong>${fmtScore(c.media_score_final)}</strong></td>
        <td>${fmtScore(c.maior_score)}</td>
        <td>${fmtInt(c.qtd_excelencia)}</td>
        <td>${fmtInt(c.total_projetos)}</td>
        <td>${fmtInt(c.total_bolsas)}</td>
      </tr>
    `
    )
    .join("") || '<tr><td colspan="8">Nenhum centro elegível.</td></tr>';
}

let compareRequest = 0;
async function loadCompararView() {
  const request = ++compareRequest;
  const box = document.getElementById("compare-content");
  if (!state.compareIds.length) {
    box.replaceChildren();
    return;
  }
  box.textContent = "Carregando comparação…";
  let data;
  try {
    data = await fetchJson(`/api/v1/comparar?ids=${state.compareIds.join(",")}`);
  } catch (error) {
    if (request === compareRequest) box.textContent = errorMessage(error);
    return;
  }
  if (request !== compareRequest) return;
  const cols = data.items;
  const metrics = [
    ["Posição Geral UFRN", (d) => `#${d.posicao_geral}`],
    ["Centro / Regime", (d) => `${escapeHtml(d.sigla_centro)} (${escapeHtml(d.regime_trabalho)})`],
    ["Anos de Carreira UFRN", (d) => `${Number(d.anos_carreira_ufrn).toFixed(1)} anos`],
    ["Score Final Ranking", (d) => `<strong>${fmtScore(d.score_final_ranking)}</strong> (${renderStars(d.estrelas)})`],
    ["1. Avaliação em Sala", (d) => fmtScore(d.score_avaliacao_aulas)],
    ["2. Pesquisa & Bolsas IC", (d) => fmtScore(d.score_pesquisa_bolsas)],
    ["3. Ensino & Monitoria", (d) => fmtScore(d.score_ensino_monitoria)],
    ["4. Extensão & Bolsas", (d) => fmtScore(d.score_extensao_bolsas)],
    ["5. Canais Ativos", (d) => fmtScore(d.score_canais_ativos)],
    ["Total Projetos Abertos", (d) => `<strong>${fmtInt(d.total_projetos_abertos_carreira)}</strong>`],
    ["Total Bolsas Remuneradas", (d) => `<strong>${fmtInt(d.total_bolsas_geradas_carreira)}</strong>`],
    ["Total Orientações", (d) => fmtInt(d.total_orientacoes_carreira)],
  ];

  box.innerHTML = `
    <div style="overflow-x:auto;">
      <table class="data-table">
        <thead>
          <tr>
            <th>Indicador de Carreira</th>
            ${cols.map((c) => `<th>${escapeHtml(c.nome_completo)}</th>`).join("")}
          </tr>
        </thead>
        <tbody>
          ${metrics
            .map(
              ([label, fn]) => `
            <tr>
              <td><strong>${label}</strong></td>
              ${cols.map((c) => `<td>${fn(c)}</td>`).join("")}
            </tr>
          `
            )
            .join("")}
        </tbody>
      </table>
    </div>
  `;
}

async function loadMetodologiaView() {
  const box = document.getElementById("metodologia-content");
  box.textContent = "Carregando metodologia…";
  let m;
  try {
    m = await fetchJson("/api/v1/metodologia");
  } catch (error) {
    box.textContent = errorMessage(error);
    return;
  }
  const dimsHtml = m.dimensions
    .map(
      (d) => `
      <li>
        <strong>${escapeHtml(d.title)}</strong>
        <p>${escapeHtml(d.description)}</p>
      </li>
    `
    )
    .join("");

  const paramsBlock = m.public_parameters
    ? `
      <section class="methodology-section">
        <h3>Como a nota é calculada</h3>
        <ol class="methodology-list">${m.scoring_steps.map((step) => `<li>${escapeHtml(step)}</li>`).join("")}</ol>
        <p class="notice">${escapeHtml(m.limitations)}</p>
        ${Array.isArray(m.public_parameters.justification) && m.public_parameters.justification.length
          ? `<section class="methodology-section">
              <h3>Justificativa dos critérios</h3>
              <ul class="methodology-list">${m.public_parameters.justification.map((note) => `<li>${escapeHtml(note)}</li>`).join("")}</ul>
            </section>`
          : ""}
        <details class="methodology-section">
          <summary>Pesos e faixas publicados</summary>
          <pre class="table-scroll">${escapeHtml(JSON.stringify(m.public_parameters, null, 2))}</pre>
        </details>
      </section>`
    : "";

  box.innerHTML = `
    <p class="notice">${escapeHtml(m.notice)}</p>
    <ul class="methodology-list">${dimsHtml}</ul>
    ${paramsBlock}
  `;
}

function switchView(viewName) {
  ["ranking", "centros", "comparar", "metodologia"].forEach((v) => {
    document.getElementById(`view-${v}`).hidden = v !== viewName;
  });
  document.querySelectorAll(".nav-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.view === viewName);
    if (b.dataset.view === viewName) b.setAttribute("aria-current", "page");
    else b.removeAttribute("aria-current");
  });
  updateCompareTray();
  if (viewName === "centros") loadCentrosView();
  if (viewName === "comparar") loadCompararView();
  if (viewName === "metodologia") loadMetodologiaView();
}

function bindEvents() {
  document.querySelectorAll(".nav-btn[data-view]").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });

  document.getElementById("btn-theme").addEventListener("click", (event) => {
    const isLight = document.documentElement.classList.toggle("light");
    event.currentTarget.setAttribute("aria-pressed", String(!isLight));
  });

  document.querySelectorAll(".dim-pill").forEach((pill) => {
    pill.addEventListener("click", () => {
      document.querySelectorAll(".dim-pill").forEach((p) => {
        p.classList.toggle("active", p === pill);
        p.setAttribute("aria-pressed", String(p === pill));
      });
      state.dimension = pill.dataset.dim;
      state.page = 1;
      loadRanking();
    });
  });

  let debounceTimer = null;
  document.getElementById("f-search").addEventListener("input", (e) => {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(() => {
      state.q = e.target.value;
      state.page = 1;
      loadRanking();
    }, 220);
  });

  document.getElementById("f-centro").addEventListener("change", (e) => {
    state.centro = e.target.value;
    state.id_unidade = "";
    populateUnidadesDropdown(state.centro);
    state.page = 1;
    loadRanking();
  });

  document.getElementById("f-unidade").addEventListener("change", (e) => {
    state.id_unidade = e.target.value;
    state.page = 1;
    loadRanking();
  });

  document.getElementById("f-regime").addEventListener("change", (e) => {
    state.regime = e.target.value;
    state.page = 1;
    loadRanking();
  });

  document.getElementById("f-stars").addEventListener("change", (e) => {
    state.min_stars = e.target.value;
    state.page = 1;
    loadRanking();
  });

  document.getElementById("btn-reset").addEventListener("click", () => {
    clearTimeout(debounceTimer);
    state.q = "";
    state.centro = "";
    state.id_unidade = "";
    state.regime = "";
    state.min_stars = "";
    state.page = 1;
    document.getElementById("f-search").value = "";
    document.getElementById("f-centro").value = "";
    populateUnidadesDropdown("");
    document.getElementById("f-regime").value = "";
    document.getElementById("f-stars").value = "";
    loadRanking();
  });

  document.getElementById("btn-prev").addEventListener("click", () => {
    if (state.page > 1) {
      state.page -= 1;
      loadRanking();
    }
  });

  document.getElementById("btn-next").addEventListener("click", () => {
    state.page += 1;
    loadRanking();
  });

  document.getElementById("btn-go-compare").addEventListener("click", () => switchView("comparar"));
  document.getElementById("btn-retry").addEventListener("click", initApp);
  document.getElementById("btn-clear-cmp").addEventListener("click", () => {
    state.compareIds = [];
    updateCompareTray();
    loadCompararView();
    loadRanking();
  });

}

window.addEventListener("DOMContentLoaded", () => {
  bindEvents();
  initApp();
});
