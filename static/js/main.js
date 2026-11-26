import { state } from "./state.js";
import { api } from "./api.js";
import { $, showToast, toggleDbFields, applyNcmMask } from "./ui.js";
import { initProfiles } from "./profiles.js";
import { initKnowledgeBase } from "./knowledge.js";
import { initSiscomexTab, abrirModalConsultorNesh } from "./siscomex.js";
import { initBackupsTab } from "./backups.js";
import { addFilterRow, getFiltersPayload } from "./filters.js";
import { renderTable } from "./grid.js";
import { analyzeNcm } from "./sectors.js";
import {
  initSchemaAdapter,
  syncTablesAndApplyProfileMap,
  buildTwoTablePayloads,
} from "./schema-adapter.js";
import { initAuditoriaTab } from "./auditoria.js";

if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/static/sw.js").catch(() => {});
}

// Inicialização dos módulos
initProfiles();
initKnowledgeBase();
initSiscomexTab();
initBackupsTab();
initSchemaAdapter();
initAuditoriaTab();
$("db-type").addEventListener("change", toggleDbFields);
$("btn-add-filter").addEventListener("click", addFilterRow);
$("btn-consultor-nesh")?.addEventListener("click", () => {
  abrirModalConsultorNesh($("input-new-ncm")?.value || "", "");
});

// Diagnóstico em tempo real ao digitar ou carregar o NCM
$("input-new-ncm").addEventListener("input", (e) => {
  applyNcmMask(e.target);
  updateFiscalDiagnostic(e.target.value);
});

function updateFiscalDiagnostic(ncmValue) {
  const alertBox = $("fiscal-alert-box");
  if (!alertBox) return;

  const analysis = analyzeNcm(ncmValue);
  if (!analysis || analysis.digits.length < 2) {
    alertBox.classList.add("hidden");
    return;
  }

  const sectorNames = analysis.matchingSectors.map((s) => s.setor).join(" / ") || "Capítulo não mapeado";

  if (analysis.digits.length < 8) {
    alertBox.style.background = "#eff6ff";
    alertBox.style.borderLeftColor = "#2563eb";
    alertBox.style.color = "#1e40af";
    alertBox.innerHTML = `<strong>Capítulo ${analysis.chapter}:</strong> ${sectorNames} — <em>complete os 8 dígitos para verificar enquadramento na LC 214/2025.</em>`;
    alertBox.classList.remove("hidden");
    return;
  }

  if (analysis.isAnexo1) {
    alertBox.style.background = "#dcfce7";
    alertBox.style.borderLeftColor = "#16a34a";
    alertBox.style.color = "#166534";
    alertBox.innerHTML =
      `<strong>Setor:</strong> ${sectorNames} | <strong>Anexo I (LC 214/2025):</strong> Elegível à <strong>Alíquota Zero de IBS/CBS</strong> (` +
      `<code>CST 200</code> / <code>cClassTrib 200003</code>).`;
  } else {
    alertBox.style.background = "#f3f4f6";
    alertBox.style.borderLeftColor = "#6b7280";
    alertBox.style.color = "#374151";
    alertBox.innerHTML =
      `<strong>Setor:</strong> ${sectorNames} | Verifique o enquadramento detalhado na aba <strong>2. Consultar NCM</strong> ou no botão <strong>📘 Tirar Dúvidas (NESH / OMA)</strong>.`;
  }
  alertBox.classList.remove("hidden");
}

// 1. Conectar ao Banco
$("form-connect").addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = {
    db_type: $("db-type").value,
    host: $("db-host").value,
    port: Number($("db-port").value) || null,
    user: $("db-user").value,
    password: $("db-pass").value,
    database: $("db-name").value.trim(),
    charset: $("db-charset").value,
  };

  try {
    const data = await api.connect(payload);
    $("conn-status").textContent = `Conectado (${payload.db_type.toUpperCase()})`;
    $("conn-status").className = "status connected";

    const selectTable = $("select-table");
    selectTable.innerHTML = '<option value="">Selecione a tabela...</option>';
    data.tables.forEach((t) => selectTable.add(new Option(t, t)));

    $("section-mapping").classList.remove("hidden");
    await syncTablesAndApplyProfileMap(data.tables);
    showToast(`${data.tables.length} tabelas encontradas.`);
  } catch (err) {
    showToast(err.message, true);
  }
});
const OPTIONAL_FISCAL_MAPS = [
  { id: "map-cest", hints: ["cest"], exclude: [] },
  { id: "map-csosn", hints: ["csosn", "icms_cst", "cst_icms", "sticms"], exclude: ["picms", "aliq"] },
  { id: "map-pis", hints: ["pis_cst", "cst_pis"], exclude: ["ppis", "aliq"] },
  { id: "map-ibs", hints: ["ibscbs_cst", "ibs_cbs_cst", "cst_ibs", "cst_cbs"], exclude: ["aliq", "pibs", "pcbs", "class"] },
  { id: "map-cclasstrib", hints: ["cclasstrib", "class_trib", "classtrib"], exclude: [] },
];


// 2. Carregar Colunas da Tabela Principal e Auto-Mapear Campos Fiscais
$("select-table").addEventListener("change", async (e) => {
  const table = e.target.value;
  if (!table) return;

  try {
    const data = await api.getColumns(table);
    state.columns = data.columns;

    const pkSelect = $("select-pk");
    const targetSelect = $("select-target-ncm");
    const chkGrid = $("columns-checkboxes");

    pkSelect.innerHTML = "";
    targetSelect.innerHTML = "";
    chkGrid.innerHTML = "";
    OPTIONAL_FISCAL_MAPS.forEach((m) => {
      const el = $(m.id);
      if (el) el.innerHTML = '<option value="">-- Não atualizar --</option>';
    });

    data.columns.forEach((col) => {
      const label = `${col.name} (${col.type})`;
      const lower = col.name.toLowerCase();

      pkSelect.add(new Option(label, col.name));
      targetSelect.add(new Option(label, col.name));
      if (lower.includes("ncm")) targetSelect.value = col.name;

      OPTIONAL_FISCAL_MAPS.forEach((m) => {
        const el = $(m.id);
        if (!el) return;
        el.add(new Option(label, col.name));
        if (m.hints.some((h) => lower.includes(h))) el.value = col.name;
      });

      const lbl = document.createElement("label");
      const chk = document.createElement("input");
      chk.type = "checkbox";
      chk.value = col.name;
      if (
        col.is_pk ||
        lower.includes("desc") ||
        lower.includes("nome") ||
        lower.includes("ncm") ||
        lower.includes("cest") ||
        lower.includes("csosn") ||
        lower.includes("cod")
      ) {
        chk.checked = true;
      }
      lbl.append(chk, ` ${col.name}`);
      chkGrid.appendChild(lbl);
    });

    if (data.suggested_pk) {
      pkSelect.value = Array.isArray(data.suggested_pk) ? data.suggested_pk[0] : data.suggested_pk;
    }

    $("filters-container").innerHTML = "";
    addFilterRow();
    $("section-filters").classList.remove("hidden");
  } catch (err) {
    showToast(err.message, true);
  }
});

// 2B. Quando selecionar a Tabela Secundária de Tributos (ex: produto_tributos), injeta suas colunas nos selects fiscais
$("select-trib-table")?.addEventListener("change", async (e) => {
  const tribTable = e.target.value;
  if (!tribTable) return;

  try {
    const info = await api.getColumns(tribTable);
    OPTIONAL_FISCAL_MAPS.forEach((m) => {
      const el = $(m.id);
      if (!el) return;
      // Remove opções antigas de tabela secundária antes de adicionar as novas
      Array.from(el.options)
        .filter((opt) => opt.dataset.fromTrib === "1")
        .forEach((opt) => opt.remove());

      info.columns.forEach((col) => {
        const lower = col.name.toLowerCase();
        const opt = new Option(`[${tribTable}] ${col.name} (${col.type})`, col.name);
        opt.dataset.fromTrib = "1";
        el.add(opt);
        if (m.hints.some((h) => lower.includes(h))) {
          el.value = col.name;
        }
      });
    });
  } catch (err) {
    showToast(err.message, true);
  }
});

// 3. Executar Pesquisa (suporta 1 ou 2 tabelas com LEFT JOIN automático)
$("btn-search").addEventListener("click", async () => {
  const pkCol = $("select-pk").value;
  const targetCol = $("select-target-ncm").value;

  const visibleCols = Array.from(
    $("columns-checkboxes").querySelectorAll("input:checked")
  ).map((c) => c.value);

  const tribSet = new Set(state.tributosColumns || []);
  OPTIONAL_FISCAL_MAPS.forEach((m) => {
    const col = $(m.id)?.value;
    if (col && !tribSet.has(col) && !visibleCols.includes(col)) {
      visibleCols.push(col);
    }
  });
  if (!visibleCols.includes(targetCol)) visibleCols.push(targetCol);

  const twoTable = buildTwoTablePayloads({});

  try {
    const data = await api.queryProducts({
      table_name: $("select-table").value,
      columns: visibleCols,
      pk_column: pkCol,
      logic: $("filter-logic").value,
      filters: getFiltersPayload(),
      limit: Number($("query-limit").value) || 200,
      tributos_config: twoTable.tributos_config,
    });

    const colsParaGrade = [...visibleCols];
    if (twoTable.tributos_config) {
      OPTIONAL_FISCAL_MAPS.forEach((m) => {
        const col = $(m.id)?.value;
        if (col && tribSet.has(col)) {
          const nomeNaGrade = visibleCols.includes(col) ? `trib__${col}` : col;
          if (!colsParaGrade.includes(nomeNaGrade)) colsParaGrade.push(nomeNaGrade);
        }
      });
    }

    state.pkColumn = pkCol;
    state.targetColumn = targetCol;
    state.rows = data.rows;
    state.selectedIds.clear();

    renderTable(colsParaGrade);
    $("section-results").classList.remove("hidden");
    showToast(`${data.total} registros carregados.`);
  } catch (err) {
    showToast(err.message, true);
  }
});

// 4. Aplicar NCM e Campos Fiscais em Lote (em 1 ou 2 tabelas + Backup Duplo)
$("btn-apply-ncm").addEventListener("click", async () => {
  const rawNcm = $("input-new-ncm").value;
  const digits = rawNcm.replace(/\D/g, "");
  if (digits.length !== 8) {
    showToast("Informe um código NCM válido com 8 dígitos.", true);
    return;
  }

  const allFiscalFields = {};
  [
    ["map-cest", "input-cest"],
    ["map-csosn", "input-csosn"],
    ["map-pis", "input-pis"],
    ["map-ibs", "input-ibs"],
    ["map-cclasstrib", "input-cclasstrib"],
  ].forEach(([mapId, inputId]) => {
    const col = $(mapId)?.value;
    const val = $(inputId)?.value.trim();
    if (col && val) allFiscalFields[col] = val;
  });

  const twoTable = buildTwoTablePayloads(allFiscalFields);
  const count = state.selectedIds.size;
  const extraSummary = Object.keys(allFiscalFields).length
    ? `\nCampos fiscais adicionais: ${Object.entries(allFiscalFields).map(([k, v]) => `${k}=${v}`).join(", ")}`
    : "";

  const confirmMsg =
    `Confirmar atualização da coluna "${state.targetColumn}" para "${rawNcm}" em ${count} produto(s)?` +
    `${extraSummary}\n\n(Um backup JSON completo será gerado automaticamente antes da alteração.)`;
  if (!confirm(confirmMsg)) return;

  let extraFields = null;
  const extraRaw = $("input-extra-field").value.trim();
  if (extraRaw.includes("=")) {
    const [k, v] = extraRaw.split("=");
    extraFields = { [k.trim()]: v.trim() };
  }

  try {
    const data = await api.updateNcm({
      table_name: $("select-table").value,
      pk_column: state.pkColumn,
      target_column: state.targetColumn,
      new_ncm: digits,
      format_with_dots: $("chk-format-dots").checked,
      ids: Array.from(state.selectedIds),
      fiscal_fields: twoTable.fiscal_fields,
      extra_fields: extraFields,
      tributos_update: twoTable.tributos_update,
    });

    showToast(
      `Sucesso! ${data.updated_count} registro(s) atualizado(s) (${data.updated_columns.join(", ")}).`
    );
    $("btn-search").click();
  } catch (err) {
    showToast(err.message, true);
  }
});
