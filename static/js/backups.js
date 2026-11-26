import { api } from "./api.js";
import { $, showToast } from "./ui.js";

export async function loadBackupsList() {
  const tbody = $("backups-tbody");
  if (!tbody) return;

  try {
    const items = await api.getBackups();
    tbody.innerHTML = "";

    if (!items.length) {
      tbody.innerHTML = '<tr><td colspan="5">Nenhum backup gerado até o momento.</td></tr>';
      return;
    }

    items.forEach((b) => {
      const tr = document.createElement("tr");
      const appliedSummary = Object.entries(b.applied_values || {})
        .map(([k, v]) => `${k}=${v}`)
        .join(", ");

      tr.innerHTML = `
        <td><code>${b.filename}</code></td>
        <td><strong>${b.table}</strong></td>
        <td>${b.records_count} registro(s)</td>
        <td>${appliedSummary}</td>
        <td><button type="button" class="btn-danger-outline">Desfazer (Restaurar)</button></td>
      `;

      tr.querySelector("button").addEventListener("click", async () => {
        const msg =
          `Deseja desfazer a alteração do arquivo "${b.filename}"?\n\n` +
          `Isso vai restaurar os valores antigos de ${b.records_count} produto(s) na tabela "${b.table}".`;
        if (!confirm(msg)) return;

        try {
          const res = await api.restoreBackup(b.filename);
          showToast(`Rollback concluído! ${res.restored_count} registro(s) restaurado(s) em "${res.table}".`);
        } catch (err) {
          showToast(err.message, true);
        }
      });

      tbody.appendChild(tr);
    });
  } catch (err) {
    showToast(err.message, true);
  }
}

export function initBackupsTab() {
  $("btn-refresh-backups")?.addEventListener("click", loadBackupsList);
}
