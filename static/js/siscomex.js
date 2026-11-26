import { api } from "./api.js";
import { $, showToast, destacarTermos } from "./ui.js";
import { SUPERMARKET_SECTORS } from "./sectors.js";
import { loadBackupsList } from "./backups.js";

export function initSiscomexTab() {
  const sectorSelect = $("siscomex-sector");
  if (!sectorSelect) return;

  SUPERMARKET_SECTORS.forEach((s, idx) => {
    sectorSelect.add(new Option(`${s.setor} (Cap. ${s.capitulos.join(", ")})`, idx));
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
      $("tab-auditoria")?.classList.toggle("hidden", target !== "auditoria");
      if (target === "backups") loadBackupsList();
    });
  });

  // Importação manual do base_fiscal_ncm.json atualizado
  const fileInput = $("file-siscomex");
  $("btn-import-siscomex")?.addEventListener("click", () => fileInput?.click());

  fileInput?.addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const btn = $("btn-import-siscomex");
    btn.disabled = true;
    btn.textContent = "Importando...";

    try {
      const parsedJson = JSON.parse(await file.text());
      const res = await api.importSiscomex(parsedJson);
      showToast(`Base Fiscal carregada! ${res.total_ncms} NCMs inteligentes ativos.`);
      searchCatalog();
    } catch (err) {
      showToast(`Falha ao importar base_fiscal_ncm.json: ${err.message}`, true);
    } finally {
      btn.disabled = false;
      btn.textContent = "Importar Base JSON";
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
        tbody.innerHTML = `<tr><td colspan="3">Base fiscal não encontrada. Coloque <strong>base_fiscal_ncm.json</strong> em <code>static/</code> ou clique em <strong>Importar Base JSON</strong>.</td></tr>`;
        return;
      }

      const hint = selectedSector ? `Exemplos: ${selectedSector.exemplos}. ` : "";
      $("sector-hint").textContent = `${hint}(Exibindo ${data.showing} de ${data.total} NCMs • IBPT ${data.versao_ibpt || "Atual"}).`;

      data.items.forEach((item) => {
        const lc = item.lc214 || {};
        const isBeneficio = Number(lc.pRedAliq || 0) > 0;
        const badgeColor = isBeneficio ? "#dcfce7;color:#166534;border:1px solid #86efac" : "#f1f5f9;color:#334155;border:1px solid #cbd5e1";

        const badgeLc = lc.anexo
          ? `<div style="margin-top:4px;font-size:0.75rem;">
               <span style="background:${badgeColor};padding:2px 6px;border-radius:4px;font-weight:700;">
                 ${lc.anexo} &bull; CST ${lc.cst || "000"} &bull; cClassTrib ${lc.cClassTrib || "000001"} ${isBeneficio ? `(-${lc.pRedAliq}%)` : ""}
               </span>
               <span style="color:#64748b;margin-left:6px;">IPI: ${item.ipi}% | IBPT Fed/Est: ${item.ibpt?.fed || 0}% / ${item.ibpt?.est || 0}%</span>
             </div>`
          : "";

        const tr = document.createElement("tr");
        tr.innerHTML = `
          <td style="white-space:nowrap;"><strong>${item.codigo}</strong></td>
          <td>${destacarTermos(item.descricao, q)}${badgeLc}</td>
          <td style="white-space:nowrap;">
            <button type="button" class="btn-primary btn-usar-ncm">Usar NCM</button>
            <button type="button" class="btn-secondary btn-duvida-ncm" style="margin-left:4px;" title="Consultar NESH / OMA">📘 NESH</button>
          </td>
        `;

        tr.querySelector(".btn-usar-ncm").addEventListener("click", () => {
          const ncmInput = $("input-new-ncm");
          ncmInput.value = item.codigo;

          if ($("input-ibs") && lc.cst) $("input-ibs").value = lc.cst;
          if ($("input-cclasstrib") && lc.cClassTrib) $("input-cclasstrib").value = lc.cClassTrib;

          ncmInput.dispatchEvent(new Event("input"));
          document.querySelector('[data-tab="classificacao"]')?.click();
          const alerta = lc.tipo_regra === "CONDICIONAL_EX" ? ` (Atenção: ${lc.exigencia_legal})` : "";
          showToast(`NCM ${item.codigo} + CST ${lc.cst} / ${lc.cClassTrib} aplicados!${alerta}`);
        });

        tr.querySelector(".btn-duvida-ncm").addEventListener("click", () => {
          abrirModalConsultorNesh(item.digits, "");
        });

        tbody.appendChild(tr);
      });
    } catch (err) {
      showToast(err.message, true);
    }
  }

  sectorSelect.addEventListener("change", searchCatalog);
  $("btn-search-siscomex")?.addEventListener("click", searchCatalog);
  $("btn-consultor-nesh")?.addEventListener("click", () => abrirModalConsultorNesh("", $("siscomex-query").value.trim()));
  $("siscomex-query")?.addEventListener("keydown", (e) => {
    if (e.key === "Enter") searchCatalog();
  });

  searchCatalog();
}

export async function abrirModalConsultorNesh(ncmInicial = "", termoInicial = "") {
  let modal = $("modal-consultor-nesh-pwa");
  if (!modal) {
    modal = document.createElement("div");
    modal.id = "modal-consultor-nesh-pwa";
    modal.style.cssText = "position:fixed;inset:0;background:rgba(15,23,42,0.75);z-index:9999;display:flex;align-items:center;justify-content:center;padding:16px;";
    document.body.appendChild(modal);
  }

  modal.style.display = "flex";
  modal.innerHTML = `
    <div style="background:#fff;color:#0f172a;border-radius:10px;width:100%;max-width:840px;max-height:85vh;display:flex;flex-direction:column;box-shadow:0 20px 40px rgba(0,0,0,0.35);">
      <div style="padding:14px 18px;border-bottom:1px solid #e2e8f0;display:flex;justify-content:space-between;align-items:center;background:#0f172a;color:#fff;border-radius:10px 10px 0 0;">
        <strong>📘 Consultor Técnico Fiscal (Notas Explicativas NESH + Pareceres OMA)</strong>
        <button type="button" id="btn-fechar-nesh-pwa" style="background:#ef4444;color:#fff;border:none;border-radius:4px;padding:4px 10px;cursor:pointer;">✕ Fechar</button>
      </div>
      <div style="padding:12px 18px;background:#f8fafc;border-bottom:1px solid #e2e8f0;display:flex;gap:8px;">
        <input id="inp-q-nesh-pwa" type="text" value="${termoInicial}" placeholder="Ex: suco nectar, pao congelado, agua de coco, 20091100..." style="flex:1;padding:8px;border:1px solid #cbd5e1;border-radius:6px;" />
        <button type="button" id="btn-buscar-nesh-pwa" class="btn-primary">🔍 Consultar</button>
      </div>
      <div id="lista-nesh-pwa" style="padding:16px;overflow-y:auto;font-size:0.88rem;line-height:1.5;">Digite uma dúvida ou NCM acima para consultar.</div>
    </div>
  `;

  $("btn-fechar-nesh-pwa").onclick = () => { modal.style.display = "none"; };

  const consultar = async () => {
    const q = $("inp-q-nesh-pwa").value.trim();
    const box = $("lista-nesh-pwa");
    box.innerHTML = "Consultando NESH / OMA...";
    const params = new URLSearchParams({ q, ncm: ncmInicial });
    const resp = await fetch(`/api/ncm-catalog/consultor-duvida?${params.toString()}`);
    const data = await resp.json();

    if (!data.resultados?.length) {
      box.innerHTML = "<p>Nenhuma nota explicativa encontrada para essa consulta.</p>";
      return;
    }

    box.innerHTML = data.resultados.map((r) => `
      <div style="border:1px solid #cbd5e1;border-left:4px solid #2563eb;border-radius:6px;padding:10px 12px;margin-bottom:10px;">
        <div style="font-weight:700;color:#1e40af;">Posição ${r.posicao} &bull; NCM ${r.ncm} — ${r.descricao_curta}</div>
        <div style="font-size:0.8rem;color:#475569;margin:4px 0;"><strong>Hierarquia:</strong> ${r.descricao_reversa}</div>
        ${r.regras_nesh_posicao ? `<div style="background:#f8fafc;padding:8px;border-radius:4px;margin-top:6px;"><strong>📘 NESH:</strong> ${destacarTermos(r.regras_nesh_posicao, q)}</div>` : ""}
        ${r.pareceres_oma ? `<div style="background:#f0fdf4;padding:8px;border-radius:4px;margin-top:6px;"><strong>🌐 Parecer OMA:</strong> ${destacarTermos(r.pareceres_oma, q)}</div>` : ""}
      </div>
    `).join("");
  };

  $("btn-buscar-nesh-pwa").onclick = consultar;
  $("inp-q-nesh-pwa").onkeydown = (e) => { if (e.key === "Enter") consultar(); };
  if (ncmInicial || termoInicial) consultar();
}
  $("btn-recompilar-base")?.addEventListener("click", async (e) => {
    const btn = e.currentTarget;
    btn.disabled = true;
    btn.textContent = "Compilando TIPI/IBPT...";
    try {
      const resp = await fetch("/api/ncm-catalog/recompilar", { method: "POST" });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || "Falha ao recompilar.");
      showToast(`Base recompilada! ${data.total_ncms} NCMs e ${data.posicoes_nesh} posições NESH atualizadas.`);
      searchCatalog();
    } catch (err) {
      showToast(err.message, true);
    } finally {
      btn.disabled = false;
      btn.textContent = "⚙️ Recompilar Base";
    }
  });
