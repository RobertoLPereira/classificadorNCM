export const SUPERMARKET_SECTORS = [
  {
    setor: "Açougue e Peixaria",
    capitulos: ["02", "03"],
    exemplos: "Carnes bovinas, suínas, aves, peixes e crustáceos",
    cestaBasicaResumo: "Carnes bovina, suína, ovina, caprina e aves (exceto foie gras); Peixes comuns (exceto salmão, atum, bacalhau, hadoque, saithe e ovas).",
    anexo1Prefixes: ["0201", "0202", "0203", "0204", "02061000", "02062", "02063000", "02064", "02068000", "02069000", "0207", "020910", "02099000", "02101", "02102000", "0210991", "02109920", "02109990", "0302", "0303", "0304"],
    anexo1Excecoes: ["02074300", "02075300", "03021", "03023", "03025100", "03025200", "03025300", "03029", "03031", "03034", "03036300", "03036400", "03036500", "03039", "03044", "03045", "03047", "03048", "03049"],
  },
  {
    setor: "Laticínios, Ovos e Mel",
    capitulos: ["04"],
    exemplos: "Leite, queijos, iogurtes, manteiga, ovos",
    cestaBasicaResumo: "Leite fluido, leite em pó, manteiga (0405.10.00) e queijos (mozarela, minas, prato, coalho, ricota, requeijão, provolone, parmesão, fresco, reino).",
    anexo1Prefixes: ["04011010", "04011090", "04012010", "04012090", "04014010", "04015010", "04021010", "04021090", "04022110", "04022120", "04022910", "04022920", "04051000", "04061010", "04061090", "04062000", "04069010", "04069020", "04069030"],
    anexo1Excecoes: [],
  },
  {
    setor: "Hortifrúti",
    capitulos: ["07", "08"],
    exemplos: "Legumes, verduras, raízes, frutas frescas, feijões",
    cestaBasicaResumo: "Feijões (0713.33.19, 0713.33.29, 0713.33.99, 0713.35.90) no Anexo I. Demais hortícolas, frutas e ovos têm alíquota zero pelo Anexo XV.",
    anexo1Prefixes: ["07133319", "07133329", "07133399", "07133590"],
    anexo1Excecoes: [],
  },
  {
    setor: "Cesta Básica (Grãos)",
    capitulos: ["07", "10"],
    exemplos: "Arroz e Feijão",
    cestaBasicaResumo: "Arroz (1006.20, 1006.30, 1006.40.00) e Feijões (0713.33.19, 0713.33.29, 0713.33.99, 0713.35.90).",
    anexo1Prefixes: ["07133319", "07133329", "07133399", "07133590", "100620", "100630", "10064000"],
    anexo1Excecoes: [],
  },
  {
    setor: "Mercearia Básica (Grãos)",
    capitulos: ["09", "10", "11"],
    exemplos: "Café, mate, chá, arroz, milho, aveia, farinhas, amidos",
    cestaBasicaResumo: "Café (09.01), Mate (09.03), Arroz (1006.20/30/40), Farinha de trigo (1101.00.10), Farinha/grumos de milho, Aveia e Farinha de mandioca.",
    anexo1Prefixes: ["0901", "0903", "100620", "100630", "10064000", "11010010", "11022000", "11029000", "11031300", "11041200", "11041900", "11042200", "11042300", "11062000"],
    anexo1Excecoes: [],
  },
  { setor: "Agro/Diversos", capitulos: ["12"], exemplos: "Sementes, Frutos", cestaBasicaResumo: "Não consta no Anexo I.", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Artesanatos & Artes", capitulos: ["13"], exemplos: "Gomas, Laca, Resinas", cestaBasicaResumo: "Não consta no Anexo I.", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Matérias para entrançar", capitulos: ["14"], exemplos: "Bambus, Canas, Juncos", cestaBasicaResumo: "Não consta no Anexo I.", anexo1Prefixes: [], anexo1Excecoes: [] },
  {
    setor: "Óleos e Gorduras",
    capitulos: ["15"],
    exemplos: "Óleo de soja, azeite de oliva, margarina, óleo de babaçu",
    cestaBasicaResumo: "Apenas Margarina (1517.10.00) e Óleo de babaçu alimentício (1513.21.20) têm alíquota zero no Anexo I. Óleo de soja tem redução de 60% (Anexo VII).",
    anexo1Prefixes: ["15132120", "15171000"],
    anexo1Excecoes: [],
  },
  { setor: "Embutidos e Conservas", capitulos: ["16"], exemplos: "Salsicha, presunto, linguiça, atum/sardinha em lata", cestaBasicaResumo: "Nenhum item deste capítulo possui alíquota zero no Anexo I.", anexo1Prefixes: [], anexo1Excecoes: [] },
  {
    setor: "Doces/Biscoito, Massas e Padaria",
    capitulos: ["17", "18", "19", "20", "21"],
    exemplos: "Açúcar, chocolates, macarrão, biscoitos, pães, molhos, café solúvel",
    cestaBasicaResumo: "Açúcar (1701.14/99), Fórmulas infantis, Pré-mistura pão francês (1901.20), Massas secas (1902.1), Tapioca (1903.00.00), Pão francês (1905.90.90) e Café solúvel (2101.1).",
    anexo1Prefixes: ["17011400", "17019900", "19011010", "19011090", "19012010", "19012090", "19019090", "19021", "19030000", "19059090", "21011", "21069090"],
    anexo1Excecoes: [],
  },
  { setor: "Bebidas e Vinagres", capitulos: ["22"], exemplos: "Água, refrigerantes, sucos, cervejas, vinhos, destilados", cestaBasicaResumo: "Não consta no Anexo I.", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Ração Animal (Pet)", capitulos: ["23"], exemplos: "Rações e petiscos para cães e gatos", cestaBasicaResumo: "Não aplicável (Anexo I restringe-se à alimentação humana).", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Tabacos", capitulos: ["24"], exemplos: "Charutos, cigarrilhas e cigarros", cestaBasicaResumo: "Não aplicável.", anexo1Prefixes: [], anexo1Excecoes: [] },
  {
    setor: "Sal, Terras e Pedras",
    capitulos: ["25", "26"],
    exemplos: "Sal de cozinha, Britas, Cimento",
    cestaBasicaResumo: "Sal iodado para consumo humano (2501.00.20 e 2501.00.90).",
    anexo1Prefixes: ["25010020", "25010090"],
    anexo1Excecoes: [],
  },
  { setor: "Combustíveis minerais", capitulos: ["27"], exemplos: "Óleos e outros produtos provenientes da destilação", cestaBasicaResumo: "Não aplicável.", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Pró Vitaminas", capitulos: ["29"], exemplos: "Hormônios, Vitaminas", cestaBasicaResumo: "Não aplicável.", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Pintura & Acabamentos", capitulos: ["32"], exemplos: "Tintas, Verniz", cestaBasicaResumo: "Não aplicável.", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Perfumaria e Higiene", capitulos: ["33"], exemplos: "Shampoos, sabonetes, cremes dentais, desodorantes", cestaBasicaResumo: "Não consta no Anexo I (possui redução de 60% em anexo específico).", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Limpeza e Lavanderia", capitulos: ["34", "38"], exemplos: "Sabão em pó, detergentes, água sanitária, desinfetantes", cestaBasicaResumo: "Não aplicável.", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Adesivos & Colas", capitulos: ["35"], exemplos: "Colas e Adesivos", cestaBasicaResumo: "Não aplicável.", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Fotografia & Cinema", capitulos: ["37"], exemplos: "Filmes para Máquinas", cestaBasicaResumo: "Não aplicável.", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Detetização", capitulos: ["38"], exemplos: "Fungicidas, Herbicidas, Inseticidas", cestaBasicaResumo: "Não aplicável.", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Descartáveis e Papéis", capitulos: ["39", "48"], exemplos: "Sacos de lixo, copos plásticos, papel higiênico, guardanapos", cestaBasicaResumo: "Não aplicável.", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Obras de couro", capitulos: ["42"], exemplos: "Artigos de viagens, Bolsas", cestaBasicaResumo: "Não aplicável.", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Madeira e Carvão", capitulos: ["44"], exemplos: "Carvão vegetal, lenha, artefatos de madeira", cestaBasicaResumo: "Não aplicável.", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Materiais Têxteis", capitulos: ["50", "51", "52", "53", "54", "55", "56", "57", "58", "59"], exemplos: "Artigos Seda, Lã, Pastas, Rendas", cestaBasicaResumo: "Não aplicável.", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Malharias & Vestuários", capitulos: ["60", "61", "62", "63"], exemplos: "Vestuários de Malhas e Tecidos", cestaBasicaResumo: "Não aplicável.", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Calçados", capitulos: ["64", "65", "66", "67"], exemplos: "Calçados, Chapéus, Guarda-Chuvas", cestaBasicaResumo: "Não aplicável.", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Obras de Pedras/Gesso", capitulos: ["68", "69", "70"], exemplos: "Obras de gesso, cimento, cerâmica, vidro", cestaBasicaResumo: "Não aplicável.", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Pérolas e Joias", capitulos: ["71"], exemplos: "Pérolas naturais ou cultivadas, bijuterias", cestaBasicaResumo: "Não aplicável.", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Metais comuns", capitulos: ["72", "74", "75", "76", "80"], exemplos: "Metais comuns e suas obras (panelas de alumínio Cap. 76)", cestaBasicaResumo: "Não aplicável.", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Bazar e Utilidades", capitulos: ["73", "82", "83", "85"], exemplos: "Panelas de ferro/inox, talheres, pilhas, lâmpadas", cestaBasicaResumo: "Não aplicável.", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Máquinas & Ferramentas", capitulos: ["84"], exemplos: "Martelos, Serrotes, Ferramentas Pneumáticas", cestaBasicaResumo: "Não aplicável.", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Instrumentos & Aparelhos", capitulos: ["90", "91", "92"], exemplos: "Óptica, Medições, Relógios", cestaBasicaResumo: "Não aplicável.", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Armas & Munições", capitulos: ["93"], exemplos: "Armas e munições", cestaBasicaResumo: "Não aplicável.", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Móveis", capitulos: ["94"], exemplos: "Móveis, Mobiliários, Colchões", cestaBasicaResumo: "Não aplicável.", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Brinquedos & Esportes", capitulos: ["95"], exemplos: "Brinquedos, Jogos, Artigos Esportivos", cestaBasicaResumo: "Não aplicável.", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Fraldas e Absorventes", capitulos: ["96"], exemplos: "Fraldas descartáveis e absorventes higiênicos (NCM 9619)", cestaBasicaResumo: "Não consta no Anexo I.", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Mercadorias & Diversos", capitulos: ["96"], exemplos: "Mercadorias e produtos diversos, Vassouras, Escovas", cestaBasicaResumo: "Não aplicável.", anexo1Prefixes: [], anexo1Excecoes: [] },
  { setor: "Antiguidades", capitulos: ["97"], exemplos: "Objetos de Arte", cestaBasicaResumo: "Não aplicável.", anexo1Prefixes: [], anexo1Excecoes: [] },
];
export function analyzeNcm(ncmInput) {
  const digits = String(ncmInput || "").replace(/\D/g, "");
  if (digits.length < 2) return null;
    const chapter = digits.slice(0, 2);
    const matchingSectors = SUPERMARKET_SECTORS.filter((s) => s.capitulos.includes(chapter));
    const sector = matchingSectors[0] || null;
    let isAnexo1 = false;
  if (digits.length === 8) {
    isAnexo1 = matchingSectors.some((s) => {
    const matchesPrefix = (s.anexo1Prefixes || []).some((p) => digits.startsWith(p));
    const isExcluded = (s.anexo1Excecoes || []).some((ex) => digits.startsWith(ex));
    return matchesPrefix && !isExcluded;
    });
  }
  return {digits,chapter,sector,matchingSectors,isAnexo1,};
}