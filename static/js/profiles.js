import { api } from "./api.js";
import { $, showToast, toggleDbFields } from "./ui.js";

let cachedProfiles = {};

export function getSavedSchemaMap(profileName) {
  return cachedProfiles[profileName]?.schema_map || null;
}

export async function loadProfilesDropdown() {
  try {
    cachedProfiles = await api.getProfiles();
    const select = $("saved-profiles");
    select.innerHTML = '<option value="">-- Perfis Salvos --</option>';

    Object.keys(cachedProfiles)
      .sort()
      .forEach((name) => {
        select.add(new Option(name, name));
      });
  } catch (err) {
    console.error("Erro ao carregar perfis:", err);
  }
}

export function initProfiles() {
  loadProfilesDropdown();

  $("btn-save-profile").addEventListener("click", async () => {
    const current = $("saved-profiles").value;
    const name = prompt("Nome do cliente/perfil (Ex: Mercado Central - 2 Tabelas):", current || "");
    if (!name || !name.trim()) return;

    const config = {
      db_type: $("db-type").value,
      host: $("db-host").value,
      port: $("db-port").value,
      user: $("db-user").value,
      password: $("db-pass").value,
      database: $("db-name").value,
      charset: $("db-charset").value,
      schema_map: {
        table_name: $("select-table")?.value || "",
        pk_column: $("select-pk")?.value || "",
        target_column: $("select-target-ncm")?.value || "",
        tributos_table: $("select-trib-table")?.value || "",
        tributos_fk: $("select-trib-fk")?.value || "",
        col_cest: $("map-cest")?.value || "",
        col_csosn: $("map-csosn")?.value || "",
        col_pis: $("map-pis")?.value || "",
        col_ibs: $("map-ibs")?.value || "",
        col_cclasstrib: $("map-cclasstrib")?.value || "",
      },
    };

    try {
      await api.saveProfile(name.trim(), config);
      await loadProfilesDropdown();
      $("saved-profiles").value = name.trim();
      showToast(`Perfil "${name.trim()}" (conexão + mapa de tabelas) salvo!`);
    } catch (err) {
      showToast(err.message, true);
    }
  });

  $("saved-profiles").addEventListener("change", (e) => {
    const p = cachedProfiles[e.target.value];
    if (!p) return;

    $("db-type").value = p.db_type;
    $("db-host").value = p.host;
    $("db-port").value = p.port;
    $("db-user").value = p.user;
    $("db-pass").value = p.password;
    $("db-name").value = p.database;
    $("db-charset").value = p.charset || "utf8mb4";
    toggleDbFields();

    if (p.schema_map) {
      showToast(`Perfil carregado. Clique em "Conectar" para aplicar o mapa de "${p.schema_map.table_name}".`);
    }
  });

  $("btn-del-profile").addEventListener("click", async () => {
    const name = $("saved-profiles").value;
    if (!name) return;
    if (!confirm(`Excluir o perfil "${name}"?`)) return;

    try {
      await api.deleteProfile(name);
      await loadProfilesDropdown();
      showToast("Perfil removido.");
    } catch (err) {
      showToast(err.message, true);
    }
  });
}
