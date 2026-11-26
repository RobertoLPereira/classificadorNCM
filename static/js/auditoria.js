import { $, showToast } from "./ui.js";
import { state } from "./state.js";

let auditItems = [];
let auditSelected = new Set();

function coletarSchemaAtual() {
  const cols = state.columns.map((c) => c.name);
  const descAuto = cols.find((c) => /desc|nome|xprod/i.test(c)) || cols[1] || "";
  const gtinAuto = cols.find((c) => /ean|gtin|barra/i.test(c)) || "";
  const cfopAuto = cols.find((c) => /cfop/i.test(c)) || "";

  return {
    table_name: $("select-table")?.value || "",
    pk_column: $("select-pk")?.value || "",
    col_descricao: descAuto,
    col_ncm: $("select-target-ncm")?.value || "",
    col_gtin: gtinAuto,
    col_icms: $("map-csosn")?.value || "",
    col_cfop: cfopAuto,
    col_ibs_cst: $("map-ibs")?.value || "",
    col_cclasstrib: $("map-cclasstrib")?.value || "",
    tributos_table: $("chk-duas-tabelas")?.checked ? ($("select-trib-table")?.value || "") : "",
    tributos_fk: $("chk-duas-tabelas")?.checked ? ($("select-trib-fk")?.value || "") : "",
  };
}

export function initAuditoriaTab() {
  const btnRun = $("btn-run-audit");
  const btnFix = $("btn-fix-audit");
  const chkAll = $("audit-chk-all");
  if (!btnRun) return;

  chkAll?.addEventListener("change", () => {
    auditSelected.clear();
    $("audit-tbody").querySelectorAll(".audit-row-chk").forEach((c) => {
      c.checked = chkAll.checked;
      if (chkAll.checked) auditSelected.add(c.dataset.id);
    });
    atualizarBotaoCorrigir();
  });

  btnRun.addEventListener("click", async () => {
    const schema = coletarSchemaAtual();
    if (!schema.table_name || !schema.col_ncm) {
      showToast("Conecte ao banco e selecione a tabela na Aba 1 antes de auditar.", true);
      return;
    }

    btnRun.disabled = true;
    btnRun.textContent = "Auditando...";
    try {
      const resp = await fetch("/api/auditoria/executar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          crt_loja: $("audit-crt").value,
          limit: Number($("audit-limit").value) || 500,
          schema_map: schema,
        }),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || "Falha na auditoria.");

      auditItems = data.itens || [];
      auditSelected.clear();

      const sumBox = $("audit-summary");
      sumBox.classList.remove("hidden");
      sumBox.innerHTML =
        `<strong>Analisados:</strong> ${data.total_analisado} &bull; ` +
        `<strong style="color:#dc2626;">Com Pendências:</strong> ${data.total_pendencias} &bull; ` +
        `<strong style="color:#16a34a;">Corrigíveis Automaticamente:</strong> ${data.qtd_corrigiveis_auto} &bull; ` +
        `<strong style="color:#d97706;">NCM Manual Obrigatório:</strong> ${data.qtd_ncm_invalido}`;

      renderAuditGrid();
      showToast(`Auditoria concluída: ${data.total_pendencias} pendência(s) encontrada(s).`);
    } catch (err) {
      showToast(err.message, true);
    } finally {
      btnRun.disabled = false;
      btnRun.textContent = "🔍 Auditar Cadastro";
    }
  });

  btnFix?.addEventListener("click", async () => {
    if (auditSelected.size === 0) return;
    if (!confirm(`Aplicar correção automática em ${auditSelected.size} produto(s)? (Um backup JSON será salvo antes).`)) return;

    btnFix.disabled = true;
    try {
      const resp = await fetch("/api/auditoria/aplicar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          crt_loja: $("audit-crt").value,
          format_with_dots: $("chk-format-dots")?.checked || false,
          ids: Array.from(auditSelected),
          schema_map: coletarSchemaAtual(),
        }),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || "Erro ao corrigir.");

      showToast(`Saneamento concluído! ${data.total_atualizado} produto(s) corrigido(s) com backup.`);
      btnRun.click();
    } catch (err) {
      showToast(err.message, true);
    } finally {
      atualizarBotaoCorrigir();
    }
  });
}

function atualizarBotaoCorrigir() {
  const btnFix = $("btn-fix-audit");
  if (!btnFix) return;
  btnFix.disabled = auditSelected.size === 0;
  btnFix.textContent = `✨ Corrigir Selecionados (${auditSelected.size})`;
}

function renderAuditGrid() {
  const tbody = $("audit-tbody");
  tbody.innerHTML = "";
  if (auditItems.length === 0) {
    tbody.innerHTML = `<tr><td colspan="5" style="color:#16a34a; font-weight:600;">✅ Nenhuma pendência fiscal encontrada nos registros analisados!</td></tr>`;
    atualizarBotaoCorrigir();
    return;
  }

  auditItems.forEach((item) => {
    const podeAuto = Object.keys(item.sug_prod || {}).length > 0 || Object.keys(item.sug_trib || {}).length > 0;
    const idStr = String(item.id);
    if (podeAuto) auditSelected.add(idStr);

    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td><input type="checkbox" class="audit-row-chk" data-id="${idStr}" ${podeAuto ? "checked" : "disabled"} /></td>
      <td>${idStr}</td>
      <td><strong>${item.descricao}</strong></td>
      <td><code>${item.ncm || "VAZIO"}</code></td>
      <td>${item.problemas.map((p) => `<div style="font-size:0.82rem; margin-bottom:2px;">• ${p}</div>`).join("")}</td>
    `;
    tr.querySelector(".audit-row-chk")?.addEventListener("change", (e) => {
      if (e.target.checked) auditSelected.add(idStr);
      else auditSelected.delete(idStr);
      atualizarBotaoCorrigir();
    });
    tbody.appendChild(tr);
  });
  atualizarBotaoCorrigir();
}
