# -*- coding: utf-8 -*-
"""
build_web_version.py
--------------------
Gera a VERSÃO PÚBLICA (para GitHub Pages) do painel EM-DAT, só com números
agregados, a partir dos arquivos originais da pasta-mãe. Os originais NÃO são
alterados: tudo é escrito dentro de versao_web_github/.

Por quê: os termos do EM-DAT Public Data proíbem redistribuir a base (ou parte
substancial dela). Esta versão não publica nenhum registro individual: sem ID,
nome do evento, local, datas exatas, coordenadas, tabela, exportação, CSV ou XLSX.

O que sai:
  data/emdat_agregado.js   -> window.EMDAT_AGG com dois cubos agregados:
     cubo "pais":    ano x país (ISO3) x tipo de desastre
     cubo "mes":     ano x mês de início x sub-região x tipo de desastre
     valores: nº de registros, mortes, total de afetados, danos ajustados (US$)
  data/world_countries.js  -> cópia das fronteiras (Natural Earth, domínio público)
  index.html               -> painel adaptado para ler os agregados

Uso (a partir da pasta painel_desastres_emdat):
  python versao_web_github/scripts/build_web_version.py
"""
import json
import shutil
from collections import defaultdict
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent          # versao_web_github/
ROOT = WEB.parent                                      # painel_desastres_emdat/
SRC_HTML = ROOT / "index.html"
SRC_DATA = ROOT / "data" / "emdat_dashboard_data.js"
SRC_GEO = ROOT / "data" / "world_countries.js"

METRICS = ["deaths", "total_affected", "damage_adj_usd"]


def load_records():
    s = SRC_DATA.read_text(encoding="utf-8")
    d = json.loads(s[s.index("{"): s.rstrip().rstrip(";").rindex("}") + 1])
    cols = d["columns"]
    return d["meta"], [dict(zip(cols, r)) for r in d["rows"]]


def num(v):
    if v is None:
        return 0
    return int(round(v))


def build_data(meta, recs):
    # dicionários de lookup (verificados: cada chave tem um único valor)
    countries, types, subregions = {}, {}, {}
    for r in recs:
        c = (r["country_pt"], r["region_pt"], r["subregion_pt"])
        t = (r["group_pt"], r["subgroup_pt"])
        assert countries.setdefault(r["iso"], c) == c
        assert types.setdefault(r["type_pt"], t) == t
        assert subregions.setdefault(r["subregion_pt"], r["region_pt"]) == r["region_pt"]

    def cube(keyfn, rows):
        acc = defaultdict(lambda: [0, 0, 0, 0])
        for r in rows:
            a = acc[keyfn(r)]
            a[0] += 1
            for i, m in enumerate(METRICS):
                a[i + 1] += num(r[m])
        return [list(k) + v for k, v in sorted(acc.items(), key=lambda kv: str(kv[0]))]

    cubo_pais = cube(lambda r: (r["start_year"], r["iso"], r["type_pt"]), recs)
    cubo_mes = cube(lambda r: (r["start_year"], r["start_month"], r["subregion_pt"], r["type_pt"]),
                    [r for r in recs if r["start_month"]])

    # checagem: os totais agregados batem com a base completa
    assert sum(x[3] for x in cubo_pais) == len(recs)
    for i, m in enumerate(METRICS):
        assert sum(x[4 + i] for x in cubo_pais) == sum(num(r[m]) for r in recs)

    out_meta = {k: meta[k] for k in ["source", "table_type", "version", "file_creation_utc",
                                     "n_records", "n_countries", "year_min", "year_max"]}
    out_meta["note"] = ("Somente agregados (sem registros individuais). "
                        "Gerado por versao_web_github/scripts/build_web_version.py")
    agg = {
        "meta": out_meta,
        "countries": {k: list(v) for k, v in countries.items()},   # iso -> [nome, região, sub-região]
        "types": {k: list(v) for k, v in types.items()},           # tipo -> [grupo, subgrupo]
        "subregions": subregions,                                  # sub-região -> região
        "cubo_pais": {"columns": ["year", "iso", "type", "n", "deaths", "total_affected", "damage_adj_usd"],
                      "rows": cubo_pais},
        "cubo_mes": {"columns": ["year", "month", "subregion", "type", "n", "deaths", "total_affected", "damage_adj_usd"],
                     "rows": cubo_mes},
    }
    (WEB / "data").mkdir(parents=True, exist_ok=True)
    js = ("// Gerado automaticamente por scripts/build_web_version.py -- não editar manualmente.\n"
          "// Apenas números agregados do EM-DAT (CRED/UCLouvain); nenhum registro individual.\n"
          "window.EMDAT_AGG = " + json.dumps(agg, ensure_ascii=False, separators=(",", ":")) + ";\n")
    (WEB / "data" / "emdat_agregado.js").write_text(js, encoding="utf-8")
    split_geo()
    return len(cubo_pais), len(cubo_mes)


GEO_PARTS = 4


def split_geo():
    """Copia as fronteiras dividindo-as em GEO_PARTS arquivos menores (mesmo conteúdo,
    sem alterar coordenadas). Motivo: a conexão usada derrubava uploads grandes ao
    GitHub; arquivos menores sobem um por vez."""
    s = SRC_GEO.read_text(encoding="utf-8")
    geo = json.loads(s[s.index("{"): s.rstrip().rstrip(";").rindex("}") + 1])
    feats = geo["features"]
    old = WEB / "data" / "world_countries.js"
    if old.exists():
        old.unlink()
    size = -(-len(feats) // GEO_PARTS)
    for i in range(GEO_PARTS):
        part = feats[i * size:(i + 1) * size]
        head = ("// Geometria de países (Natural Earth 1:50m, domínio público), parte %d de %d.\n"
                "// Cópia sem alterações de ../../data/world_countries.js, dividida em partes.\n" % (i + 1, GEO_PARTS))
        body = ("window.WORLD_GEOJSON = window.WORLD_GEOJSON || {\"type\":\"FeatureCollection\",\"features\":[]};\n"
                "window.WORLD_GEOJSON.features.push(..." + json.dumps(part, ensure_ascii=False, separators=(",", ":")) + ");\n")
        (WEB / "data" / f"world_countries_{i + 1}.js").write_text(head + body, encoding="utf-8")
    assert sum(1 for _ in feats) == len(feats)


def rep(text, old, new, count=1):
    n = text.count(old)
    assert n == count, f"esperava {count} ocorrência(s), achei {n}: {old[:80]!r}"
    return text.replace(old, new)


def cut(text, start, end):
    """Remove o trecho de `start` (inclusive) até `end` (exclusive)."""
    i = text.index(start)
    j = text.index(end, i)
    return text[:i] + text[j:]


def build_html():
    h = SRC_HTML.read_text(encoding="utf-8")

    # ---------- HTML: remove controles e seções que dependem de registros individuais
    h = cut(h, '      <label class="toggle-chip" id="chipDecl">', '    </div>\n\n    <div class="result-strip"')
    h = cut(h, '  <!-- ===================== TABELA ===================== -->', '  <!-- ===================== METODOLOGIA ===================== -->')
    h = cut(h, '<div class="modal-backdrop" id="modalBackdrop">', '<div class="tooltip" id="tooltip"></div>')
    h = rep(h, '<script src="https://cdnjs.cloudflare.com/ajax/libs/xlsx/0.18.5/xlsx.full.min.js"></script>\n', '')
    h = rep(h, '<script src="data/emdat_dashboard_data.js"></script>', '<script src="data/emdat_agregado.js"></script>')
    h = rep(h, '<script src="data/world_countries.js"></script>',
            "\n".join(f'<script src="data/world_countries_{i + 1}.js"></script>' for i in range(GEO_PARTS)))
    h = rep(h, '<span class="sub">Por mês de início</span>',
            '<span class="sub">Por mês de início · não usa o filtro de país</span>')
    h = rep(h, ' · clique num país para focar a tabela</span>', '</span>')
    h = rep(h, 'Observatório EM-DAT — painel gerado a partir de dados públicos do EM-DAT (CRED / UCLouvain). Não é um produto oficial do EM-DAT.',
            'Observatório EM-DAT — versão pública com números agregados a partir de dados do EM-DAT (CRED / UCLouvain). '
            'Não é um produto oficial do EM-DAT e não contém registros individuais da base.')

    # ---------- JS: dados agregados no lugar dos registros
    h = rep(h, '(window.EMDAT_DATA / WORLD_GEOJSON)', '(window.EMDAT_AGG / WORLD_GEOJSON) — só agregados')
    h = cut(h, 'const DATA = window.EMDAT_DATA;', 'const GEO = window.WORLD_GEOJSON;')
    h = rep(h, 'const GEO = window.WORLD_GEOJSON;\nconst N_TOTAL = RECORDS.length;', '''const AGG = window.EMDAT_AGG;
const META = AGG.meta;
// Cada linha agregada vira um objeto com os mesmos nomes de campo usados pelo painel original;
// r.n = nº de registros (eventos-país) somados naquela célula.
function expandCube(cube){
  const cols = cube.columns;
  return cube.rows.map(row=>{
    const o = {}; cols.forEach((c,i)=>{ o[c]=row[i]; });
    const t = AGG.types[o.type];
    const r = { start_year:o.year, type_pt:o.type, group_pt:t[0], subgroup_pt:t[1], n:o.n,
      deaths:o.deaths, total_affected:o.total_affected, damage_adj_usd:o.damage_adj_usd };
    if (o.iso!==undefined){ const c = AGG.countries[o.iso]; r.iso=o.iso; r.country_pt=c[0]; r.region_pt=c[1]; r.subregion_pt=c[2]; }
    if (o.month!==undefined){ r.start_month=o.month; r.subregion_pt=o.subregion; r.region_pt=AGG.subregions[o.subregion]; }
    return r;
  });
}
const RECORDS = expandCube(AGG.cubo_pais);   // ano x país x tipo
const SEASON = expandCube(AGG.cubo_mes);     // ano x mês x sub-região x tipo
const GEO = window.WORLD_GEOJSON;
const N_TOTAL = RECORDS.reduce((s,r)=>s+r.n,0);''')

    h = rep(h, "  if (metric==='events') return 1;", "  if (metric==='events') return r.n;")
    h = rep(h, "for (const r of RECORDS){ const k = keyFn(r); if (k==null) continue; m.set(k,(m.get(k)||0)+1); }",
            "for (const r of RECORDS){ const k = keyFn(r); if (k==null) continue; m.set(k,(m.get(k)||0)+r.n); }")
    h = rep(h, "  if (metric==='events') return rows.length;", "  if (metric==='events') return rows.reduce((s,r)=>s+r.n,0);")

    # filtros: sem declaração/apelo/busca/tabela
    h = rep(h, "  onlyDecl:false, onlyApelo:false, search:'',\n", "")
    h = rep(h, "  focusIso:null,\n  sortCol:'start_year', sortDir:'desc',\n  page:0, pageSize:50,\n", "")
    h = rep(h, '''function getFiltered(){
  const q = state.search.trim().toLowerCase();
  return RECORDS.filter(r=>{''', '''function passesFilters(r, ignoreCountry){
    if (r.start_year < state.yearMin || r.start_year > state.yearMax) return false;
    if (!state.groups.has(r.group_pt)) return false;
    if (!state.subgroups.has(r.subgroup_pt)) return false;
    if (!state.types.has(r.type_pt)) return false;
    if (!state.regions.has(r.region_pt)) return false;
    if (!state.subregions.has(r.subregion_pt)) return false;
    if (!ignoreCountry && !state.countries.has(r.iso)) return false;
    return true;
}
function getFiltered(){ return RECORDS.filter(r=>passesFilters(r,false)); }
function getFilteredSeason(){ return SEASON.filter(r=>passesFilters(r,true)); }
function _unused_getFiltered(){
  return RECORDS.filter(r=>{''')
    h = cut(h, 'function _unused_getFiltered(){', 'function sumMetric(rows, metric){')
    h = rep(h, "wireChip('chipDecl', (on)=>{ state.onlyDecl = on; });\nwireChip('chipApelo', (on)=>{ state.onlyApelo = on; });\n", "")
    h = cut(h, '/* ---- busca ---- */', '/* ---- indicador ---- */')
    h = rep(h, "  state.onlyDecl=false; state.onlyApelo=false; state.search=''; state.focusIso=null;\n", "")
    h = rep(h, "  document.getElementById('searchBox').value='';\n", "")
    h = rep(h, "  document.getElementById('chipDecl').classList.remove('active'); document.getElementById('chipDecl').querySelector('input').checked=false;\n"
               "  document.getElementById('chipApelo').classList.remove('active'); document.getElementById('chipApelo').querySelector('input').checked=false;\n", "")
    h = rep(h, "function onFilterChange(){ state.page = 0; renderAll(); }", "function onFilterChange(){ renderAll(); }")

    # KPIs e faixa de resultado: contar registros pela soma de n
    h = rep(h, '''function renderKPIs(rows){
  const el = document.getElementById('kpiRow');''', '''function renderKPIs(rows){
  const el = document.getElementById('kpiRow');
  const nEvents = sumMetric(rows,'events');''')
    h = rep(h, "{ label:'Eventos no filtro', value: fmtInt(rows.length), sub: fmtPct(rows.length/N_TOTAL*100)+' da base completa' },",
            "{ label:'Eventos no filtro', value: fmtInt(nEvents), sub: fmtPct(nEvents/N_TOTAL*100)+' da base completa' },")
    h = cut(h, 'function renderResultStrip(rows){', '/* ======================================================================\n   9. MAPA')
    h = rep(h, '/* ======================================================================\n   9. MAPA', '''function renderResultStrip(rows){
  const nEvents = sumMetric(rows,'events');
  document.getElementById('resultStrip').innerHTML =
    '<span><b>'+fmtInt(nEvents)+'</b> de '+fmtInt(N_TOTAL)+' eventos ('+fmtPct(nEvents/N_TOTAL*100)+')</span>'+
    '<span style="color:var(--text-muted)">Versão pública: só números agregados, sem registros individuais.</span>';
}

/* ======================================================================
   9. MAPA''')

    # mapa: sem clique para focar tabela
    h = cut(h, "    .on('click', function(ev, d){", "}\ninitMapPaths();")
    h = rep(h, "}\ninitMapPaths();", "  ;\n}\ninitMapPaths();")
    h = rep(h, "    .classed('focused', d=> d.properties.iso===state.focusIso);", "    ;")

    # sazonalidade a partir do cubo mensal
    h = rep(h, "function renderSeason(rows){\n  const byMonth = groupSum(rows.filter(r=>r.start_month!=null), r=>r.start_month, state.metric);",
            "function renderSeason(){\n  const byMonth = groupSum(getFilteredSeason(), r=>r.start_month, state.metric);")
    h = rep(h, "  renderSeason(rows);", "  renderSeason();")

    # remove tabela, modal e exportação
    h = cut(h, '/* ======================================================================\n   12. TABELA', '/* ======================================================================\n   14. METODOLOGIA')
    h = rep(h, "  renderTable(rows);\n", "")

    # metodologia: ajustar textos que citavam registros, tabela, CSV e INVENTARIO local
    h = rep(h, '<p>Todos os registros deste painel vêm do', '<p>Todos os números deste painel vêm do')
    h = rep(h, 'cobrindo o período de ${META.year_min} a ${META.year_max}.</p>',
            'cobrindo o período de ${META.year_min} a ${META.year_max}.</p>\n'
            '<p><b>Esta é a versão pública do painel.</b> Para respeitar os termos de uso do EM-DAT, que não permitem '
            'redistribuir a base de dados, esta página contém apenas totais agregados por ano × país × tipo de desastre '
            '(e, para a sazonalidade, por ano × mês × sub-região × tipo). Não há registros individuais, nomes de eventos, '
            'locais, datas exatas, tabela de registros nem exportação de dados. Quem precisar dos registros deve obtê-los '
            'diretamente no <a href="https://public.emdat.be/" target="_blank" rel="noopener">portal do EM-DAT</a>, com cadastro próprio.</p>')
    h = rep(h, '  <li><b>Declaração de emergência / apelo internacional</b> — indicadores binários informados pelas fontes do EM-DAT, não um padrão jurídico único entre países.</li>\n', '')
    h = rep(h, '<p>Nenhum dos ${fmtInt(N_TOTAL)} registros da planilha original foi removido.',
            '<p>Os totais agregados incluem todos os ${fmtInt(N_TOTAL)} registros da planilha original (nenhum foi removido antes de agregar).')
    h = rep(h, ''' Os
campos de texto livre <i>Localização</i> e <i>Causa/origem</i> permanecem no idioma original da fonte (não são
passíveis de tradução automática confiável). O inventário completo do processamento está no arquivo
<code class="mono">INVENTARIO.md</code>, na raiz desta pasta.</p>''', ''' O passo a passo
da publicação está no arquivo <code class="mono">INVENTARIO_PUBLICACAO.md</code> do repositório.</p>''')
    h = rep(h, ' — esses países aparecem normalmente nos filtros, ranking e tabela, só não recebem cor no mapa.',
            ' — esses países aparecem normalmente nos filtros e no ranking, só não recebem cor no mapa.')
    h = cut(h, '  <div class="limit-card"><b>Unidades administrativas</b>', '  <div class="limit-card"><b>"Pessoas afetadas" soma')
    h = rep(h, ' O painel exibe os valores exatamente como fornecidos pelo EM-DAT, sem corrigi-los — por isso os dois aparecem no topo da tabela ao ordenar por data mais recente.',
            ' O painel usa os valores exatamente como fornecidos pelo EM-DAT, sem corrigi-los — por isso os dois entram nos totais de 2026.')
    h = rep(h, ' Este painel é uma ferramenta de análise e visualização para uso próprio/educacional — não é um produto oficial do CRED/UCLouvain. Consulte',
            ' Esta versão pública mostra apenas estatísticas agregadas, com citação da fonte, e não redistribui a base. Não é um produto oficial do CRED/UCLouvain. Consulte')
    h = rep(h, "3) Clique num país no mapa ou numa barra do ranking para focar a tabela nele.\\\\n4) Clique numa linha da tabela para ver todos os campos originais do registro.\\\\n5) Use \"Exportar CSV/Excel\" para baixar exatamente o recorte filtrado atual.",
            "3) Passe o mouse sobre o mapa e os gráficos para ver os valores.\\\\n\\\\nEsta versão pública mostra só números agregados; os registros individuais do EM-DAT não são publicados.")

    for bad in ["EMDAT_DATA", "XLSX", "searchBox", "chipDecl", "openModal", "renderTable", "focusIso", "INVENTARIO.md"]:
        assert bad not in h, f"sobrou referência a {bad}"
    (WEB / "index.html").write_text(h, encoding="utf-8")


if __name__ == "__main__":
    meta, recs = load_records()
    a, b = build_data(meta, recs)
    build_html()
    print(f"cubo_pais: {a} linhas · cubo_mes: {b} linhas")
    for p in sorted(WEB.rglob("*")):
        if p.is_file() and ".git" not in p.parts:
            print(f"  {p.relative_to(WEB)}  {p.stat().st_size/1e6:.2f} MB")
