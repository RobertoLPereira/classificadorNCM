import os
import re
import csv
import json
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Tuple

try:
    from pypdf import PdfReader
    PDF_ENGINE = "pypdf"
except ImportError:
    try:
        import pdfplumber
        PDF_ENGINE = "pdfplumber"
    except ImportError:
        PDF_ENGINE = None

from app.config import WORK_DIR, NCM_TABLE_FILE

SINONIMOS_VAREJO = {
    "mandioca": ["aipim", "macaxeira", "polvilho", "tapioca", "fecula de mandioca", "farinha de mandioca", "beiju"],
    "tangerina": ["mexerica", "bergamota", "ponkan", "mimosa", "laranja cravo"],
    "abobora": ["moranga", "cabotia", "jerimum"],
    "feijao": ["carioca", "feijao preto", "fradinho", "mulatinho", "rajado", "macassar", "de corda"],
    "batata": ["batata inglesa", "batata monalisa", "batata asterix", "batata doce", "inhame", "cara"],
    "alface": ["crespa", "americana", "lisa", "roxa", "verduras", "folhosas"],
    "cheiro verde": ["cebolinha", "salsinha", "coentro"],
    "pao": ["pao frances", "cacetinho", "pao de sal", "pao de forma", "bisnaguinha", "pao integral"],
    "farinha de milho": ["fuba", "polenta", "milharina", "flocao", "canjiquinha"],
    "queijo": ["mussarela", "mozarela", "prato", "minas", "coalho", "ricota", "requeijao", "parmesao"],
    "carne bovina": ["acem", "patinho", "coxao mole", "coxao duro", "alcatra", "picanha", "contrafile", "carne moida", "costela"],
    "carne suina": ["pernil", "lombo", "bisteca", "costelinha", "paleta suina", "toucinho"],
    "aves": ["frango", "peito de frango", "coxa e sobrecoxa", "file de peito", "asa de frango"],
    "suco": ["sumo", "suco natural", "suco integral"],
}


def norm_txt(txt: str) -> str:
    nfkd = unicodedata.normalize("NFKD", txt or "")
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower()


def limpar_espacos(txt: str) -> str:
    return re.sub(r"\s+", " ", txt or "").strip(" -–—:;")


def _parse_float(val: str) -> float:
    v = (val or "").strip().upper().replace(",", ".").replace("%", "")
    if v in ("NT", "-", ""):
        return 0.0
    try:
        return float(v)
    except ValueError:
        return 0.0


def ler_pdf_completo(caminho: Path) -> str:
    if PDF_ENGINE == "pypdf":
        reader = PdfReader(str(caminho))
        return "\n".join(p.extract_text() or "" for p in reader.pages)
    if PDF_ENGINE == "pdfplumber":
        with pdfplumber.open(str(caminho)) as pdf:
            return "\n".join(p.extract_text() or "" for p in pdf.pages)
    raise RuntimeError("Instale 'pypdf' (pip install pypdf) para compilar os PDFs fiscais.")


def _calcular_nivel(codigo: str, desc_raw: str) -> int:
    digitos = len(codigo.replace(".", ""))
    if digitos == 4:
        return 0
    m_tracos = re.match(r"^([-–—]+)", desc_raw.strip())
    if m_tracos:
        return len(m_tracos.group(1))
    return {5: 1, 6: 2, 7: 3}.get(digitos, 4)


def extrair_tipi_para_dict(pasta: Path) -> Dict[str, Dict[str, Any]]:
    pdfs = [p for p in pasta.glob("*.pdf") if "tipi" in p.name.lower()]
    if not pdfs:
        raise FileNotFoundError(f"Arquivo 'tipi.pdf' não encontrado em '{pasta}'.")

    ignorar = {"NCM", "DESCRIÇÃO", "ALÍQUOTA (%)", "ALÍQUOTA", "CÓDIGO"}
    linhas = [
        l.strip() for l in ler_pdf_completo(pdfs[0]).splitlines()
        if l.strip() and l.strip().upper() not in ignorar
        and not l.strip().upper().startswith(("CAPÍTULO ", "NCM DESCRIÇÃO"))
    ]

    re_codigo = re.compile(r"^(\d{2}\.\d{2}|\d{4}\.\d{2}\.\d{2}|\d{4}\.\d{2}\.\d|\d{4}\.\d{2}|\d{4}\.\d)\b(.*)$")
    re_aliq = re.compile(r"^(NT|\d+(?:[.,]\d+)?)$", re.IGNORECASE)
    re_ex = re.compile(r"^Ex\s*(\d{2})\s*[-–—:]\s*(.+?)(?:\s+(NT|\d+(?:[.,]\d+)?))?$", re.IGNORECASE)

    registros: List[Tuple[str, str, str | None]] = []
    cod_atual, desc_buffer, em_notas = None, [], False

    for linha in linhas:
        if re.match(r"^Notas?\b", linha, re.IGNORECASE):
            if cod_atual:
                registros.append((cod_atual, " ".join(desc_buffer), None))
                cod_atual, desc_buffer = None, []
            em_notas = True
            continue

        m_ex = re_ex.match(linha)
        if m_ex and not em_notas:
            if cod_atual:
                registros.append((cod_atual, " ".join(desc_buffer), None))
            cod_atual = f"EX_{m_ex.group(1).zfill(2)}"
            desc_buffer = [m_ex.group(2).strip()]
            if m_ex.group(3):
                registros.append((cod_atual, " ".join(desc_buffer), m_ex.group(3)))
                cod_atual, desc_buffer = None, []
            continue

        m_cod = re_codigo.match(linha)
        if m_cod:
            if len(m_cod.group(1).replace(".", "")) == 4:
                em_notas = False
            if em_notas:
                continue
            if cod_atual:
                registros.append((cod_atual, " ".join(desc_buffer), None))
            cod_atual = m_cod.group(1)
            resto = m_cod.group(2).strip()
            desc_buffer = [resto] if resto else []
            continue

        if em_notas:
            continue

        if cod_atual and re_aliq.match(linha):
            if cod_atual.startswith("EX_") or len(cod_atual.replace(".", "")) == 8:
                registros.append((cod_atual, " ".join(desc_buffer), linha))
                cod_atual, desc_buffer = None, []
                continue

        if cod_atual:
            desc_buffer.append(linha)

    if cod_atual:
        registros.append((cod_atual, " ".join(desc_buffer), None))

    ncms: Dict[str, Dict[str, Any]] = {}
    hierarquia: Dict[int, str] = {}
    ultimo_ncm = None

    for cod, desc_raw, aliq in registros:
        if cod.startswith("EX_") and ultimo_ncm and ultimo_ncm in ncms:
            ex_cod = cod.replace("EX_", "")
            if aliq is None:
                m_fim = re.search(r"\s+(NT|\d+(?:[.,]\d+)?)$", desc_raw.strip(), re.IGNORECASE)
                if m_fim:
                    aliq, desc_raw = m_fim.group(1), desc_raw.strip()[: m_fim.start()]
            ncms[ultimo_ncm]["ex_tipi"][ex_cod] = {
                "desc": limpar_espacos(desc_raw),
                "ipi": _parse_float(aliq or "0"),
                "ibpt_fed": 0.0, "ibpt_est": 0.0,
                "cst": "000", "cClassTrib": "000001", "pRedAliq": 0.0, "anexo": "",
            }
            continue

        ncm_limpo = cod.replace(".", "")
        if len(ncm_limpo) == 8 and aliq is None:
            m_fim = re.search(r"\s+(NT|\d+(?:[.,]\d+)?)$", desc_raw.strip(), re.IGNORECASE)
            if m_fim:
                aliq, desc_raw = m_fim.group(1), desc_raw.strip()[: m_fim.start()]

        nivel = _calcular_nivel(cod, desc_raw)
        desc_limpa = limpar_espacos(desc_raw)
        hierarquia[nivel] = desc_limpa
        for k in [k for k in hierarquia if k > nivel]:
            del hierarquia[k]

        if len(ncm_limpo) == 8:
            chaves = sorted(hierarquia.keys(), reverse=True)
            partes = []
            for k in chaves:
                txt = hierarquia[k]
                if k != chaves[0] and txt.lower() in ("outros", "outras"):
                    continue
                if not partes or partes[-1].lower() != txt.lower():
                    partes.append(txt)

            ultimo_ncm = ncm_limpo
            ncms[ncm_limpo] = {
                "d_curta": desc_limpa,
                "d_rev": " | ".join(partes),
                "nesh": "", "oma": "", "d_norm": "",
                "ipi": _parse_float(aliq or "0"),
                "ibpt": {"fed": 0.0, "imp": 0.0, "est": 0.0},
                "ex_tipi": {},
                "lc214": {
                    "anexo": "Tributação Integral", "tipo_regra": "INCONDICIONAL",
                    "cst": "000", "cClassTrib": "000001", "pRedAliq": 0.0,
                    "indMonofasico": 0, "exigencia_legal": "",
                },
            }
    return ncms
def _resolver_pasta_fontes(pasta_custom: str = "") -> Path:
    candidatos = [
        Path(pasta_custom) if pasta_custom else None,
        Path(WORK_DIR) / "tipiIbpt",
        Path("tipiIbpt"),
        Path(r"D:\classificadorNCM\tipiIbpt"),
    ]
    for c in candidatos:
        if c and c.exists() and c.is_dir():
            return c
    raise FileNotFoundError(
        f"Pasta 'tipiIbpt' não encontrada. Crie a pasta 'tipiIbpt' em '{WORK_DIR}' com os arquivos TIPI/IBPT/NESH."
    )


def _indexar_nesh_rapido(pasta: Path) -> Dict[str, str]:
    mapa_nesh: Dict[str, str] = {}
    pdfs = [p for p in pasta.glob("*.pdf") if "nesh" in p.name.lower()]
    if not pdfs:
        return mapa_nesh

    texto = ler_pdf_completo(pdfs[0])
    # Quebra apenas em início de linha (XX.XX - Descrição) para não cortar em referências cruzadas
    blocos = re.split(r"(?:^|\n)\s*(\d{2})\.(\d{2})\s*[-–—]\s*", texto)
    for i in range(1, len(blocos) - 2, 3):
        pos = f"{blocos[i]}{blocos[i + 1]}"
        conteudo = limpar_espacos(blocos[i + 2])[:2500]
        if len(conteudo) > len(mapa_nesh.get(pos, "")):
            mapa_nesh[pos] = conteudo
    return mapa_nesh


def _expandir_sinonimos(texto_norm: str) -> str:
    extras = []
    for chave, lista in SINONIMOS_VAREJO.items():
        todos = [norm_txt(chave)] + [norm_txt(s) for s in lista]
        if any(re.search(rf"\b{re.escape(t)}\b", texto_norm) for t in todos if t):
            extras.extend(todos)
    return f"{texto_norm} {' '.join(dict.fromkeys(extras))}".strip()


def compilar_fontes_para_json(pasta_custom: str = "") -> Dict[str, Any]:
    """Lê TIPI, IBPT, NESH e LC 214 diretamente para base_fiscal_ncm.json (sem SQLite)."""
    pasta = _resolver_pasta_fontes(pasta_custom)
    ncms = extrair_tipi_para_dict(pasta)
    mapa_nesh = _indexar_nesh_rapido(pasta)

    # 1. Acopla IBPT CSV
    versao_ibpt = "26.2.C"
    csvs = [c for c in pasta.glob("*.csv") if "ibpt" in c.name.lower()]
    if csvs:
        with open(csvs[0], mode="r", encoding="latin-1", errors="replace") as f:
            delim = ";" if ";" in f.read(2048) else ","
            f.seek(0)
            for row in csv.DictReader(f, delimiter=delim):
                r = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
                if r.get("tipo", "0") != "0":
                    continue
                cod = re.sub(r"\D", "", r.get("codigo", ""))
                if len(cod) != 8:
                    continue
                ex = re.sub(r"\D", "", r.get("ex", "")).zfill(2) if r.get("ex", "").strip() else ""
                versao_ibpt = r.get("versao", versao_ibpt)

                if cod not in ncms and ex == "":
                    desc = limpar_espacos(r.get("descricao", ""))
                    ncms[cod] = {
                        "d_curta": desc, "d_rev": desc, "nesh": "", "oma": "", "d_norm": "",
                        "ipi": 0.0, "ibpt": {"fed": 0.0, "imp": 0.0, "est": 0.0},
                        "ex_tipi": {},
                        "lc214": {
                            "anexo": "Tributação Integral", "tipo_regra": "INCONDICIONAL",
                            "cst": "000", "cClassTrib": "000001", "pRedAliq": 0.0,
                            "indMonofasico": 0, "exigencia_legal": "",
                        },
                    }
                if cod in ncms:
                    if ex == "":
                        ncms[cod]["ibpt"] = {
                            "fed": _parse_float(r.get("nacionalfederal")),
                            "imp": _parse_float(r.get("importadosfederal")),
                            "est": _parse_float(r.get("estadual")),
                        }
                    elif ex in ncms[cod]["ex_tipi"]:
                        ncms[cod]["ex_tipi"][ex]["ibpt_fed"] = _parse_float(r.get("nacionalfederal"))
                        ncms[cod]["ex_tipi"][ex]["ibpt_est"] = _parse_float(r.get("estadual"))

    # 2. Aplica regras da LC 214/2025 (lê regras_lc214.json se disponível na pasta)
    regras_lc214 = []
    arq_lc = pasta / "regras_lc214.json"
    if arq_lc.exists():
        with open(arq_lc, "r", encoding="utf-8") as flc:
            regras_lc214 = json.load(flc)
    regras_lc214.sort(key=lambda x: len(x.get("prefixo", "")), reverse=True)

    # 3. Finaliza NESH, LC 214 e índice de busca rápida (d_norm)
    for cod, item in ncms.items():
        item["nesh"] = mapa_nesh.get(cod[:4], "")
        for rb in regras_lc214:
            if cod.startswith(rb["prefixo"]):
                item["lc214"] = {
                    "anexo": rb["anexo"],
                    "tipo_regra": "CONDICIONAL_EX" if rb.get("exigencia_legal") else "INCONDICIONAL",
                    "cst": "000" if rb.get("exigencia_legal") else rb["cst"],
                    "cClassTrib": "000001" if rb.get("exigencia_legal") else rb["cclasstrib"],
                    "pRedAliq": 0.0 if rb.get("exigencia_legal") else float(rb["pred"]),
                    "indMonofasico": int(rb.get("monofasico", 0)),
                    "exigencia_legal": rb.get("exigencia_legal", ""),
                }
                break

        item["d_norm"] = _expandir_sinonimos(norm_txt(item["d_rev"]))

    payload = {
        "versao_ibpt": versao_ibpt,
        "gerado_em": datetime.now().isoformat(timespec="seconds"),
        "total_ncms": len(ncms),
        "sinonimos": SINONIMOS_VAREJO,
        "ncms": ncms,
    }

    os.makedirs(os.path.dirname(NCM_TABLE_FILE), exist_ok=True)
    with open(NCM_TABLE_FILE, "w", encoding="utf-8") as out:
        json.dump(payload, out, ensure_ascii=False, separators=(",", ":"))

    return {"total_ncms": len(ncms), "posicoes_nesh": len(mapa_nesh), "versao_ibpt": versao_ibpt}
