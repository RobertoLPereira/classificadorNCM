import { api } from "./api.js";
import { $, showToast } from "./ui.js";
import { SUPERMARKET_SECTORS, analyzeNcm } from "./sectors.js";
import { loadBackupsList } from "./backups.js";

export function initSiscomexTab() {
  const sectorSelect = $("siscomex-sector");
  if (!sectorSelect) return;

  SUPERMARKET_SECTORS.forEach((s, idx) => {
    const label = `${s.setor} (Cap. ${s.capitulos.join(", ")})`;
    sectorSelect.add(new Option(label, idx));
  });

  // Alternância entre as 4 abas principais
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      const target = btn.dataset.tab;
      $("tab-classificacao")?.classList.toggle("hidden", target !== "classificacao");
      $("tab-siscomex")?.classList.toggle("hidden", target !== "siscomex");
      $("tab-backups")?.classList.toggle("hidden", target !== "backups");
      $("tab-ajuda")?.classList.toggle("hidden", target !== "ajuda");
      if (target === "backups") loadBackupsList();
    });
  });

  // Importação manual do JSON oficial do Siscomex
  const fileInput = $("file-siscomex");
  $("btn-import-siscomex")?.addEventListener("click", () => fileInput?.click());

  fileInput?.addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;

    const btn = $("btn-import-siscomex");
    btn.disabled = true;
    btn.textContent = "Importando...";

    try {
      const text = await file.text();
      const parsedJson = JSON.parse(text);
      const res = await api.importSiscomex(parsedJson);
      showToast(`Tabela importada! ${res.total_ncms} NCMs válidos carregados.`);
      searchCatalog();
    } catch (err) {
      showToast(`Falha ao importar JSON: ${err.message}`, true);
    } finally {
      btn.disabled = false;
      btn.textContent = "Importar JSON";
      fileInput.value = "";
    }
  });

  async function searchCatalog() {
    const sectorIdx = sectorSelect.value;
    const selectedSector = sectorIdx !== "" ? SUPERMARKET_SECTORS[sectorIdx] : null;
    const chapters = selectedSector ? selectedSector.capitulos.join(",") : "";
    const q = $("siscomex-query").value.trim();

    try {
      const data = await api.searchSiscomex(chapters, q);
      const tbody = $("siscomex-tbody");
      tbody.innerHTML = "";

      if (!data.loaded) {
        tbody.innerHTML = `<tr><td colspan="3">Base local não encontrada. Baixe no link acima e clique em <strong>Importar JSON</strong>.</td></tr>`;
        return;
      }

      const baseHint = selectedSector
        ? `Exemplos: ${selectedSector.exemplos}. | Cesta Básica (Anexo I): ${selectedSector.cestaBasicaResumo} `
        : "";
      const countHint =
        data.total > data.showing
          ? `(Exibindo ${data.showing} de ${data.total} NCMs — refine pela busca).`
          : `(${data.total} NCM(s) encontrado(s)).`;
      $("sector-hint").textContent = baseHint + countHint;

      data.items.forEach((item) => {
        const analysis = analyzeNcm(item.digits);
        const badgeAnexo1 = analysis?.isAnexo1
          ? `<span style="display:inline-block; background:#dcfce7; color:#166534; border:1px solid #86efac; font-size:0.75rem; font-weight:700; padding:2px 6px; border-radius:4px; margin-left:6px;">Cesta Básica (Anexo I)</span>`
          : "";

        const tr = document.createElement("tr");
        tr.innerHTML = `
          <td><strong>${item.codigo}</strong></td>
          <td>${item.descricao}${badgeAnexo1}</td>
          <td><button type="button" class="btn-primary">Usar NCM</button></td>
        `;

        tr.querySelector("button").addEventListener("click", () => {
          const ncmInput = $("input-new-ncm");
          ncmInput.value = item.codigo;

          // Se for Cesta Básica (Anexo I), sugere automaticamente CST 200 e cClassTrib 200003
          if (analysis?.isAnexo1) {
            if ($("input-ibs") && !$("input-ibs").value) $("input-ibs").value = "200";
            if ($("input-cclasstrib") && !$("input-cclasstrib").value) $("input-cclasstrib").value = "200003";
          }

          ncmInput.dispatchEvent(new Event("input"));
          document.querySelector('[data-tab="classificacao"]')?.click();
          showToast(`NCM ${item.codigo} selecionado!`);
        });

        tbody.appendChild(tr);
      });
    } catch (err) {
      showToast(err.message, true);
    }
  }

  sectorSelect.addEventListener("change", searchCatalog);
  $("btn-search-siscomex")?.addEventListener("click", searchCatalog);
  $("siscomex-query")?.addEventListener("keydown", (e) => {
    if (e.key === "Enter") searchCatalog();
  });

  searchCatalog();
}
