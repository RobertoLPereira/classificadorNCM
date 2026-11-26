import { api } from "./api.js";
import { state } from "./state.js";
import { $, showToast } from "./ui.js";
import { addFilterRow, getFiltersPayload } from "./filters.js";

let cachedTerms = [];

export async function loadKnowledgeBase() {
  try {
    cachedTerms = await api.getTerms();
    renderKnowledgeSelect();
  } catch (err) {
    console.error("Erro ao carregar memória NCM:", err);
  }
}

function renderKnowledgeSelect() {
  const select = $("select-knowledge");
  if (!select) return;

  select.innerHTML = '<option value="">-- Aplicar Regra da Memória NCM --</option>';
  cachedTerms.forEach((item) => {
    const incText = (item.termos_incluir || []).join(" + ");
    const excText = item.termos_excluir?.length
      ? ` (exceto: ${item.termos_excluir.join(", ")})`
      : "";
    const extraTags = [
      item.cest ? `CEST ${item.cest}` : "",
      item.csosn_cst ? `CSOSN ${item.csosn_cst}` : "",
      item.cclasstrib ? `cClassTrib ${item.cclasstrib}` : "",
    ]
      .filter(Boolean)
      .join(" | ");

    const suffix = extraTags ? ` [${extraTags}]` : "";
    const label = `[${item.ncm}] ${item.descricao_ncm} -> ${incText}${excText}${suffix}`;
    select.add(new Option(label, item.id));
  });
}

export function initKnowledgeBase() {
  loadKnowledgeBase();

  // Botão: Aplicar regra salva nos filtros e em todos os campos fiscais
  $("btn-use-knowledge")?.addEventListener("click", () => {
    const id = $("select-knowledge").value;
    const rule = cachedTerms.find((t) => t.id === id);
    if (!rule) {
      showToast("Selecione uma regra salva na lista.", true);
      return;
    }

    // Descobre a coluna padrão de descrição na tabela atual
    const descCol =
      state.columns.find((c) => {
        const l = c.name.toLowerCase();
        return l.includes("desc") || l.includes("nome") || l.includes("prod");
      })?.name || state.columns?.[0]?.name;

    if (!descCol) {
      showToast("Conecte e selecione uma tabela antes de aplicar a regra.", true);
      return;
    }

    // Limpa filtros atuais e recria com os termos da memória
    const container = $("filters-container");
    container.innerHTML = "";
    $("filter-logic").value = "AND";

    (rule.termos_incluir || []).forEach((term) => {
      addFilterRow();
      const lastRow = container.lastElementChild;
      const [colSel, opSel, valInput] = lastRow.querySelectorAll("select, input");
      colSel.value = descCol;
      opSel.value = "contains";
      valInput.value = term;
    });

    (rule.termos_excluir || []).forEach((term) => {
      addFilterRow();
      const lastRow = container.lastElementChild;
      const [colSel, opSel, valInput] = lastRow.querySelectorAll("select, input");
      colSel.value = descCol;
      opSel.value = "not_contains";
      valInput.value = term;
    });

    // Preenche NCM e os demais campos fiscais opcionais
    const ncmInput = $("input-new-ncm");
    ncmInput.value = rule.ncm || "";

    if ($("input-cest")) $("input-cest").value = rule.cest || "";
    if ($("input-csosn")) $("input-csosn").value = rule.csosn_cst || "";
    if ($("input-pis")) $("input-pis").value = rule.cst_pis_cofins || "";
    if ($("input-ibs")) $("input-ibs").value = rule.cst_ibs_cbs || "";
    if ($("input-cclasstrib")) $("input-cclasstrib").value = rule.cclasstrib || "";

    // Dispara diagnóstico automático do Anexo I e depois sobrescreve se houver alerta específico da regra
    ncmInput.dispatchEvent(new Event("input"));

    const alertBox = $("fiscal-alert-box");
    if (alertBox && rule.alerta_fiscal) {
      alertBox.style.background = "#fef3c7";
      alertBox.style.borderLeftColor = "#d97706";
      alertBox.style.color = "#92400e";
      alertBox.innerHTML = `<strong>Alerta da Regra (${rule.descricao_ncm}):</strong> ${rule.alerta_fiscal}`;
      alertBox.classList.remove("hidden");
    }

    showToast(`Regra "${rule.descricao_ncm}" aplicada. Pesquisando...`);
    $("btn-search").click();
  });

  // Botão: Salvar filtro + ficha fiscal atual na memória (termos_ncm.json)
  $("btn-save-knowledge")?.addEventListener("click", async () => {
    const rawNcm = $("input-new-ncm").value;
    const digits = rawNcm.replace(/\D/g, "");
    if (digits.length !== 8) {
      showToast("Preencha um NCM de 8 dígitos antes de salvar na memória.", true);
      return;
    }

    const currentFilters = getFiltersPayload();
    const inc = currentFilters
      .filter((f) => ["contains", "starts_with", "equals"].includes(f.operator))
      .map((f) => f.value)
      .filter(Boolean);

    const exc = currentFilters
      .filter((f) => f.operator === "not_contains")
      .map((f) => f.value)
      .filter(Boolean);

    if (!inc.length) {
      showToast("Crie pelo menos um filtro CONTÉM antes de salvar a regra.", true);
      return;
    }

    const desc = prompt(
      `Descrição para lembrar desta regra (NCM ${rawNcm}):\nTermos: ${inc.join(", ")}`,
      inc.join(" ").toUpperCase()
    );
    if (!desc) return;

    const existingAlert =
      cachedTerms.find((t) => t.id === $("select-knowledge").value)?.alerta_fiscal || "";
    const alerta = prompt(
      "Observação / Alerta fiscal opcional (ex: Conferir ST na nota ou peso da embalagem):",
      existingAlert
    );

    try {
      await api.saveTerm({
        ncm: digits,
        descricao_ncm: desc,
        termos_incluir: inc,
        termos_excluir: exc,
        cest: $("input-cest")?.value.trim() || "",
        csosn_cst: $("input-csosn")?.value.trim() || "",
        cst_pis_cofins: $("input-pis")?.value.trim() || "",
        cst_ibs_cbs: $("input-ibs")?.value.trim() || "",
        cclasstrib: $("input-cclasstrib")?.value.trim() || "",
        alerta_fiscal: (alerta || "").trim(),
      });
      await loadKnowledgeBase();
      showToast("Ficha fiscal salva na memória (termos_ncm.json)!");
    } catch (err) {
      showToast(err.message, true);
    }
  });
}
