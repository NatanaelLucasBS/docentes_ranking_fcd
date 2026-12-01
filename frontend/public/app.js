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

const BADGE_LABELS = {
  EXCELENCIA_EM_SALA: "Excelência em Sala",
  REFERENCIA_PESQUISA_E_BOLSAS_IC: "Líder Pesquisa & IC",
  DESTAQUE_ENSINO_MONITORIA_ORIENTACAO: "Destaque Monitoria & Orientação",
  IMPACTO_EXTENSAO_E_BOLSAS_SOCIAIS: "Impacto Extensão & Bolsas",
  EDUCADOR_CANAIS_ABERTOS: "Canais Abertos Ativos",
  TRIADE_UNIVERSITARIA_COMPLETA: "Tríade Completa (Ens•Pesq•Ext)",
};

function fmtInt(n) {
  return Number(n || 0).toLocaleString("pt-BR");
}

function fmtScore(n) {
  return Number(n || 0).toFixed(2).replace(".", ",");
}

function renderStars(starsVal) {
  const v = Number(starsVal || 1);
  const full = Math.floor(v);
  const half = v - full >= 0.5 ? 1 : 0;
  const empty = Math.max(0, 5 - full - half);
  return "★".repeat(full) + (half ? "⯪" : "") + "☆".repeat(empty) + ` ${v.toFixed(1)}`;
}

function escapeHtml(s) {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

async function fetchJson(url) {
  const resp = await fetch(url);
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  return resp.json();
}

/* Inicialização */
async function initApp() {
  bindEvents();
  const [health, filters] = await Promise.all([
    fetchJson("/api/v1/health"),
    fetchJson("/api/v1/filters"),
  ]);

  document.getElementById("kpi-docentes").textContent = fmtInt(health.total_docentes_ranqueados);
  document.getElementById("kpi-ciclo").textContent = `Ciclo ${health.codigo_ciclo} • de ${fmtInt(health.total_docentes_ativos_ufrn)} ativos`;
  document.getElementById("kpi-projetos").textContent = fmtInt(health.total_projetos_carreira);
  document.getElementById("kpi-bolsas").textContent = fmtInt(health.total_bolsas_carreira);
  document.getElementById("kpi-canais").textContent = fmtInt(health.total_canais_verificados);

  const selCentro = document.getElementById("f-centro");
  filters.centros.forEach((c) => {
    const opt = document.createElement("option");
    opt.value = c.sigla_centro;
    opt.textContent = `${c.sigla_centro} (${c.qtd_docentes})`;
    selCentro.appendChild(opt);
  });

  state.allUnidades = filters.unidades || [];
  populateUnidadesDropdown("");

  const selReg = document.getElementById("f-regime");
  filters.regimes.forEach((r) => {
    const opt = document.createElement("option");
    opt.value = r.regime_trabalho;
    opt.textContent = `${r.regime_trabalho} (${r.qtd_docentes})`;
    selReg.appendChild(opt);
  });

  await loadRanking();
}

function populateUnidadesDropdown(centro) {
  const sel = document.getElementById("f-unidade");
  sel.innerHTML = '<option value="">Todas as Unidades</option>';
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

async function loadRanking() {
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

  const data = await fetchJson(`/api/v1/ranking?${params.toString()}`);
  document.getElementById("results-info").textContent =
    `Exibindo ${data.items.length} de ${fmtInt(data.total)} docentes elegíveis`;
  document.getElementById("page-info").textContent =
    `Página ${data.page} de ${data.total_pages}`;
  document.getElementById("btn-prev").disabled = data.page <= 1;
  document.getElementById("btn-next").disabled = data.page >= data.total_pages;

  renderPodium(data.page === 1 ? data.items.slice(0, 3) : []);
  renderRankingList(data.items);
}

function renderPodium(topItems) {
  const container = document.getElementById("podium-section");
  if (!topItems.length) {
    container.style.display = "none";
    container.innerHTML = "";
    return;
  }
  container.style.display = "grid";
  const medals = ["1º Lugar", "2º Lugar", "3º Lugar"];
  container.innerHTML = topItems
    .map(
      (d, idx) => `
      <div class="podium-card" onclick="openDossier(${d.id_servidor})">
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <span class="chip gold">${medals[idx]} • ${escapeHtml(d.sigla_centro)}</span>
          <span class="stars-str">${renderStars(d.estrelas)}</span>
        </div>
        <div style="font-weight:800;font-size:1rem;margin-top:0.55rem;">${escapeHtml(d.nome_completo)}</div>
        <div style="font-size:0.77rem;color:var(--text-muted);margin-top:0.15rem;">${escapeHtml(d.nome_unidade)}</div>
        <div style="display:flex;justify-content:space-between;align-items:flex-end;margin-top:0.75rem;padding-top:0.6rem;border-top:1px solid var(--border);">
          <div style="font-size:0.76rem;color:var(--text-muted);">
            <strong>${fmtInt(d.total_projetos_abertos_carreira)}</strong> projetos •
            <strong>${fmtInt(d.total_bolsas_geradas_carreira)}</strong> bolsas
          </div>
          <div style="font-size:1.35rem;font-weight:900;color:var(--primary);">${fmtScore(d.score_dimensao_ativa)}</div>
        </div>
      </div>
    `
    )
    .join("");
}

function renderRankingList(items) {
  const listEl = document.getElementById("ranking-list");
  if (!items.length) {
    listEl.innerHTML = '<div class="panel-card">Nenhum docente encontrado para os filtros selecionados.</div>';
    return;
  }

  listEl.innerHTML = items
    .map((d) => {
      const checked = state.compareIds.includes(d.id_servidor) ? "checked" : "";
      const badges = (d.selos_carreira || [])
        .slice(0, 3)
        .map((b) => `<span class="chip emerald">${escapeHtml(BADGE_LABELS[b] || b)}</span>`)
        .join("");
      const plats = (d.canais_ativos || [])
        .map((c) => `<span class="chip">${escapeHtml(c.plataforma)}</span>`)
        .join("");

      return `
        <article class="doc-card">
          <div class="rank-num ${d.posicao_consulta <= 3 ? "top3" : ""}">#${d.posicao_consulta}</div>

          <div>
            <div class="doc-name" onclick="openDossier(${d.id_servidor})">${escapeHtml(d.nome_completo)}</div>
            <div class="doc-meta">
              <strong>${escapeHtml(d.sigla_centro)}</strong> • ${escapeHtml(d.nome_unidade)} •
              Regime <strong>${escapeHtml(d.regime_trabalho)}</strong> •
              ${Number(d.anos_carreira_ufrn || 0).toFixed(1)} anos na UFRN
            </div>
            <div class="badge-row">
              <span class="chip"><strong>${fmtInt(d.total_projetos_abertos_carreira)}</strong> Projetos Abertos</span>
              <span class="chip"><strong>${fmtInt(d.total_bolsas_geradas_carreira)}</strong> Bolsas Geradas</span>
              <span class="chip"><strong>${fmtInt(d.total_orientacoes_carreira)}</strong> Orientações</span>
              ${badges}
            </div>
            <div class="badge-row">${plats}</div>
          </div>

          <div class="doc-metrics">
            <div class="pillar-bars">
              ${renderMiniBar("Sala", d.score_avaliacao_aulas)}
              ${renderMiniBar("Pesq/IC", d.score_pesquisa_bolsas)}
              ${renderMiniBar("Ens/Mon", d.score_ensino_monitoria)}
              ${renderMiniBar("Extensão", d.score_extensao_bolsas)}
              ${renderMiniBar("Canais", d.score_canais_ativos)}
            </div>
          </div>

          <div class="doc-score-col">
            <div class="score-big">${fmtScore(d.score_dimensao_ativa)}</div>
            <div class="stars-str">${renderStars(d.estrelas)}</div>
            <div style="display:flex;gap:0.5rem;align-items:center;margin-top:0.35rem;">
              <label style="font-size:0.74rem;color:var(--text-muted);cursor:pointer;display:flex;align-items:center;gap:0.25rem;">
                <input type="checkbox" ${checked} onchange="toggleCompare(${d.id_servidor}, this.checked)" />
                Comparar
              </label>
              <button class="btn-primary" style="padding:0.35rem 0.65rem;font-size:0.75rem;" onclick="openDossier(${d.id_servidor})">
                Dossiê
              </button>
            </div>
          </div>
        </article>
      `;
    })
    .join("");
}

function renderMiniBar(label, val) {
  const v = Math.min(100, Math.max(0, Number(val || 0)));
  return `
    <div class="pbar-item">
      <div style="display:flex;justify-content:space-between;">
        <span>${label}</span>
        <strong>${Math.round(v)}</strong>
      </div>
      <div class="pbar-track"><div class="pbar-fill" style="width:${v}%"></div></div>
    </div>
  `;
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
  modal.classList.add("open");
  body.innerHTML = '<p style="padding:2rem;text-align:center;">Carregando Dossiê Completo de Carreira...</p>';

  const d = await fetchJson(`/api/v1/docentes/${idServidor}`);
  const cc = d.comparativo_centro || {};
  const radarSvg = buildRadarSvg(
    [d.score_avaliacao_aulas, d.score_pesquisa_bolsas, d.score_ensino_monitoria, d.score_extensao_bolsas, d.score_canais_ativos],
    [cc.media_avaliacao, cc.media_pesquisa, cc.media_ensino, cc.media_extensao, cc.media_canais]
  );

  const canaisLinks = (d.canais_ativos || [])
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
    <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:1rem;border-bottom:1px solid var(--border);padding-bottom:1rem;">
      <div>
        <div style="font-size:0.78rem;color:var(--text-muted);font-weight:700;">
          #${d.posicao_geral} Geral na UFRN • #${d.posicao_centro} no ${escapeHtml(d.sigla_centro)} • #${d.posicao_unidade} na Unidade
        </div>
        <h2 style="font-size:1.35rem;margin-top:0.2rem;">${escapeHtml(d.nome_completo)}</h2>
        <div style="font-size:0.82rem;color:var(--text-muted);margin-top:0.2rem;">
          SIAPE ${escapeHtml(d.siape)} • ${escapeHtml(d.nome_unidade)} (${escapeHtml(d.sigla_centro)}) •
          Regime ${escapeHtml(d.regime_trabalho)} • Admissão: ${escapeHtml(d.data_admissao || "--")} (${Number(d.anos_carreira_ufrn || 0).toFixed(1)} anos)
        </div>
      </div>
      <div style="text-align:right;">
        <div class="score-big" style="color:var(--primary);">${fmtScore(d.score_final_ranking)}</div>
        <div class="stars-str">${renderStars(d.estrelas)}</div>
        <button class="btn-secondary" style="margin-top:0.5rem;" onclick="closeDossier()">Fechar &times;</button>
      </div>
    </div>

    <div class="dossier-grid">
      <div class="panel-card">
        <h3 style="font-size:0.92rem;margin-bottom:0.4rem;">Perfil Multidimensional vs. Média do ${escapeHtml(d.sigla_centro)}</h3>
        ${radarSvg}
        <div style="font-size:0.75rem;color:var(--text-muted);text-align:center;">
          Azul: Docente • Tracejado: Média do ${escapeHtml(d.sigla_centro)} (${fmtScore(cc.media_final)} pts)
        </div>
      </div>

      <div class="panel-card">
        <h3 style="font-size:0.92rem;margin-bottom:0.5rem;">Evolução Histórica em Sala (Atuação vs. Postura)</h3>
        ${buildTimelineSvg(d.historico_avaliacoes)}
        <div style="margin-top:0.8rem;padding-top:0.7rem;border-top:1px solid var(--border);">
          <div style="font-size:0.8rem;font-weight:700;margin-bottom:0.4rem;">Orientações Acumuladas na Carreira</div>
          <div class="badge-row">${oriBadges || '<span class="chip">Sem registros</span>'}</div>
        </div>
        <div style="margin-top:0.8rem;">
          <div style="font-size:0.8rem;font-weight:700;margin-bottom:0.4rem;">Canais de Comunicação Verificados</div>
          <div style="display:flex;flex-wrap:wrap;gap:0.4rem;">${canaisLinks}</div>
        </div>
      </div>
    </div>

    <div class="panel-card" style="margin-top:1.1rem;">
      <h3 style="font-size:0.95rem;margin-bottom:0.25rem;">
        Histórico de Projetos e Bolsas Abertas na Carreira (${fmtInt(d.total_projetos_abertos_carreira)} projetos • ${fmtInt(d.total_bolsas_geradas_carreira)} bolsas remuneradas)
      </h3>
      <p style="font-size:0.78rem;color:var(--text-muted);margin-bottom:0.75rem;">
        Evidências objetivas registradas no dados.ufrn.br que validam as aulas e compõem o posicionamento no Ranking:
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

function closeDossier() {
  document.getElementById("dossier-modal").classList.remove("open");
}

/* Comparador */
function toggleCompare(idServidor, isChecked) {
  if (isChecked) {
    if (state.compareIds.length >= 4) {
      alert("Selecione no máximo 4 docentes para comparar lado a lado.");
      loadRanking();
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
  document.getElementById("tray-text").textContent = `${n} docente(s) selecionado(s)`;
  tray.classList.toggle("visible", n > 0);
}

async function loadCentrosView() {
  const data = await fetchJson("/api/v1/centros");
  const tbody = document.querySelector("#centros-table tbody");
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
    .join("");
}

async function loadCompararView() {
  const box = document.getElementById("compare-content");
  if (!state.compareIds.length) {
    box.innerHTML = '<p style="font-size:0.86rem;color:var(--text-muted);">Marque a opção "Comparar" nos cards do Ranking para analisar carreiras lado a lado.</p>';
    return;
  }
  const data = await fetchJson(`/api/v1/comparar?ids=${state.compareIds.join(",")}`);
  const cols = data.items;
  const metrics = [
    ["Posição Geral UFRN", (d) => `#${d.posicao_geral}`],
    ["Centro / Regime", (d) => `${d.sigla_centro} (${d.regime_trabalho})`],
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
  const m = await fetchJson("/api/v1/metodologia");
  const dimsHtml = m.dimensions
    .map(
      (d) => `
      <div class="panel-card">
        <div style="font-weight:800;font-size:0.95rem;">${escapeHtml(d.title)}</div>
        <p style="font-size:0.82rem;color:var(--text-muted);margin-top:0.35rem;">${escapeHtml(d.description)}</p>
      </div>
    `
    )
    .join("");

  const paramsBlock = m.public_parameters
    ? `<pre style="margin-top:1rem;padding:1rem;background:var(--bg);border-radius:8px;overflow-x:auto;font-size:0.78rem;">${escapeHtml(JSON.stringify(m.public_parameters, null, 2))}</pre>`
    : "";

  document.getElementById("metodologia-content").innerHTML = `
    <h2 style="font-size:1.15rem;margin-bottom:0.4rem;">Metodologia Multidimensional de Análise da Carreira Docente</h2>
    <p style="font-size:0.84rem;color:var(--text-muted);margin-bottom:1rem;">${escapeHtml(m.notice)}</p>
    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:0.85rem;">
      ${dimsHtml}
    </div>
    ${paramsBlock}
  `;
}

function switchView(viewName) {
  ["ranking", "centros", "comparar", "metodologia"].forEach((v) => {
    document.getElementById(`view-${v}`).style.display = v === viewName ? "block" : "none";
  });
  document.querySelectorAll(".nav-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.view === viewName);
  });
  if (viewName === "centros") loadCentrosView();
  if (viewName === "comparar") loadCompararView();
  if (viewName === "metodologia") loadMetodologiaView();
}

function bindEvents() {
  document.querySelectorAll(".nav-btn[data-view]").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });

  document.getElementById("btn-theme").addEventListener("click", () => {
    document.documentElement.classList.toggle("light");
  });

  document.querySelectorAll(".dim-pill").forEach((pill) => {
    pill.addEventListener("click", () => {
      document.querySelectorAll(".dim-pill").forEach((p) => p.classList.remove("active"));
      pill.classList.add("active");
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
  document.getElementById("btn-clear-cmp").addEventListener("click", () => {
    state.compareIds = [];
    updateCompareTray();
    loadCompararView();
    loadRanking();
  });

  document.getElementById("dossier-modal").addEventListener("click", (e) => {
    if (e.target.id === "dossier-modal") closeDossier();
  });
}

window.addEventListener("DOMContentLoaded", initApp);
