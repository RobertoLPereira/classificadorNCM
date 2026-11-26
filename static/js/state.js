export const state = {
  columns: [],
  pkColumn: "",
  targetColumn: "",
  // Configuração opcional da tabela secundária (ex: produto_tributos)
  tributosTable: "",
  tributosFkColumn: "",
  tributosColumns: [],
  rows: [],
  selectedIds: new Set(),
};
