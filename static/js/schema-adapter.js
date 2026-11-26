import { api } from "./api.js";
import { $, showToast } from "./ui.js";
import { state } from "./state.js";
import { getSavedSchemaMap } from "./profiles.js";

export function initSchemaAdapter() {
  const chk = $("chk-duas-tabelas");
  const box = $("box-duas-tabelas");
  const selTribTable = $("select-trib-table");
  const selTribFk = $("select-trib-fk");
  if (!chk || !selTribTable) return;

  chk.addEventListener("change", () => {
    box.classList.toggle("hidden", !chk.checked);
    if (!chk.checked) {
      state.tributosTable = "";
      state.tributosFkColumn = "";
      state.tributosColumns = [];
    }
  });

  selTribTable.addEventListener("change", async () => {
    const tName = selTribTable.value;
    state.tributosTable = tName;
    selTribFk.innerHTML = '<option value="">-- Selecione --</option>';
    if (!tName) return;

    try {
      const info = await api.getColumns(tName);
      state.tributosColumns = info.columns.map((c) => c.name);
      info.columns.forEach((col) => {
        selTribFk.add(new Option(`${col.name} (${col.type})`, col.name));
      });
      // Sugere automaticamente colunas como produto_id, id_produto, cod_produto
      const fkAuto = info.columns.find((c) => /produto.*id|id.*produto/i.test(c.name));
      if (fkAuto) {
        selTribFk.value = fkAuto.name;
        state.tributosFkColumn = fkAuto.name;
      }
    } catch (err) {
      showToast(err.message, true);
    }
  });

  selTribFk?.addEventListener("change", () => {
    state.tributosFkColumn = selTribFk.value;
  });
}

/** Chame logo após conectar no banco e popular o select-table principal */
export async function syncTablesAndApplyProfileMap(tablesList) {
  const selTribTable = $("select-trib-table");
  if (selTribTable) {
    selTribTable.innerHTML = '<option value="">-- Selecione --</option>';
    tablesList.forEach((t) => selTribTable.add(new Option(t, t)));
  }

  const profileName = $("saved-profiles")?.value;
  const map = profileName ? getSavedSchemaMap(profileName) : null;
  if (!map || !map.table_name) return;

  // Restaura tabela principal
  if ($("select-table")) {
    $("select-table").value = map.table_name;
    $("select-table").dispatchEvent(new Event("change"));
  }

  // Aguarda carregar colunas da principal e restaura PK / NCM / Tabela Tributos
  setTimeout(async () => {
    if (map.pk_column && $("select-pk")) $("select-pk").value = map.pk_column;
    if (map.target_column && $("select-target-ncm")) $("select-target-ncm").value = map.target_column;

    if (map.tributos_table && $("chk-duas-tabelas")) {
      $("chk-duas-tabelas").checked = true;
      $("box-duas-tabelas")?.classList.remove("hidden");
      selTribTable.value = map.tributos_table;
      selTribTable.dispatchEvent(new Event("change"));

      setTimeout(() => {
        if (map.tributos_fk && $("select-trib-fk")) {
          $("select-trib-fk").value = map.tributos_fk;
          state.tributosFkColumn = map.tributos_fk;
        }
        if (map.col_cest && $("map-cest")) $("map-cest").value = map.col_cest;
        if (map.col_csosn && $("map-csosn")) $("map-csosn").value = map.col_csosn;
        if (map.col_pis && $("map-pis")) $("map-pis").value = map.col_pis;
        if (map.col_ibs && $("map-ibs")) $("map-ibs").value = map.col_ibs;
        if (map.col_cclasstrib && $("map-cclasstrib")) $("map-cclasstrib").value = map.col_cclasstrib;
      }, 350);
    }
  }, 350);
}

/** Monta o payload de JOIN e UPDATE para 1 ou 2 tabelas automaticamente */
export function buildTwoTablePayloads(fiscalFieldsMap) {
  const usaDuasTabelas = $("chk-duas-tabelas")?.checked && state.tributosTable && state.tributosFkColumn;

  if (!usaDuasTabelas) {
    return {
      tributos_config: null,
      fiscal_fields: fiscalFieldsMap,
      tributos_update: null,
    };
  }

  // Separa quais colunas pertencem à tabela de tributos e quais pertencem à tabela produto
  const camposProduto = {};
  const camposTributos = {};
  const tribSet = new Set(state.tributosColumns);

  for (const [col, val] of Object.entries(fiscalFieldsMap || {})) {
    if (!col || !val) continue;
    if (tribSet.has(col)) {
      camposTributos[col] = val;
    } else {
      camposProduto[col] = val;
    }
  }

  return {
    tributos_config: {
      table_name: state.tributosTable,
      fk_column: state.tributosFkColumn,
      columns: state.tributosColumns,
    },
    fiscal_fields: camposProduto,
    tributos_update: {
      table_name: state.tributosTable,
      fk_column: state.tributosFkColumn,
      fields: camposTributos,
    },
  };
}
