# Inventário da publicação: Observatório EM-DAT no GitHub Pages

Registro passo a passo de como o painel local foi transformado numa versão pública e publicado na web.

- **Data:** 18/12/2026
- **Repositório:** https://github.com/lucascunha1979/painel-EM-DAT
- **Endereço público (GitHub Pages):** https://lucascunha1979.github.io/painel-EM-DAT/
- **Pasta local desta versão:** `C:\Users\lucas\Downloads\painel_desastres_emdat\versao_web_github\`
- **Pasta original (não alterada):** `C:\Users\lucas\Downloads\painel_desastres_emdat\`

---

## 1. Diagnóstico: por que o painel só abria no PC da autora

- O `index.html` original **não tem caminhos absolutos** (`C:\...` ou `file://`). Os dados são carregados por caminhos relativos (`data/emdat_dashboard_data.js` e `data/world_countries.js`) e as bibliotecas (Chart.js, D3, SheetJS, fontes IBM Plex) vêm de CDNs públicos.
- O painel só funciona se a pasta `data/` (cerca de 32 MB) estiver ao lado do `index.html`. Quem recebia apenas o arquivo HTML via um painel vazio.
- Para abrir em qualquer lugar sem enviar arquivos, a solução é hospedar a pasta num servidor web, que aqui é o GitHub Pages.

## 2. Restrição de licença do EM-DAT

- Os dados vêm do **EM-DAT Public Data** (`public_emdat_custom_request`, versão 2026-10-12).
- Os termos do EM-DAT proíbem reproduzir ou distribuir a base ou uma parte substancial dela, e proíbem compartilhá-la com usuários não autorizados. Fontes consultadas em 18/12/2026:
  - https://doc.emdat.be/docs/legal/terms-of-use/
  - https://doc.emdat.be/docs/additional-resources-and-tutorials/faq
  - https://doc.emdat.be/docs/legal/database-license-agreement/
- O EM-DAT adotou uma nova licença em 2026, cujo texto completo não foi revisado aqui. Vale confirmar no site antes de ampliar o que é publicado.
- **Decisão da autora (18/12/2026):** publicar "tudo que for possível desde que não viole a redistribuição da base", ou seja, uma versão **só com números agregados**.

## 3. O que a versão pública contém e o que ficou de fora

**Publicado** (pasta `versao_web_github/`):

| Arquivo | Conteúdo | Tamanho |
|---|---|---|
| `index.html` | Painel adaptado para ler agregados | 0,07 MB |
| `data/emdat_agregado.js` | Dois cubos de totais agregados (ver abaixo) | 1,0 MB |
| `data/world_countries_1.js` a `_4.js` | Fronteiras dos países (Natural Earth, domínio público), divididas em 4 partes. O conteúdo é idêntico ao original: os 242 polígonos foram conferidos um a um | 1,5 MB no total |
| `scripts/build_web_version.py` | Script que gera esta versão a partir dos originais | — |
| `INVENTARIO_PUBLICACAO.md` | Este documento | — |
| `README.md` | Apresentação do repositório | — |

Os dois cubos agregados são estes:
- **cubo_pais:** ano × país (ISO3) × tipo de desastre, com 9.838 combinações. Alimenta os KPIs, o mapa, o ranking, a série anual, o donut por grupo, o top 10 de tipos, as barras por região e o mapa de calor.
- **cubo_mes:** ano × mês de início × sub-região × tipo de desastre, com 10.304 combinações. Alimenta só o gráfico de sazonalidade. Os 74 registros sem mês de início ficam fora dele, exatamente como já acontecia no painel original.
- Cada combinação traz só quatro números somados: nº de registros (evento-país), mortes totais, total de afetados e danos econômicos ajustados (US$).

**Não publicado** (fica só na pasta original, no PC):
- Arquivos brutos: `emdat_original.xlsx`, `emdat_dados_tratados.csv` e `emdat_dashboard_data.js`.
- Registros individuais: ID EM-DAT, nome do evento, localização, causa, datas exatas, coordenadas, magnitude, declaração de emergência, apelo internacional e os demais campos.
- No painel saíram a tabela de registros, a janela de detalhe, a exportação CSV/Excel, a busca livre e os filtros "com declaração de emergência" e "com apelo internacional", porque todos dependem de dados registro a registro.

**Mudanças de comportamento** em relação ao original:
- O gráfico de **sazonalidade não responde ao filtro de país**. Ele respeita período, grupo, subgrupo, tipo, região e sub-região, e o subtítulo do gráfico avisa disso.
- Clicar num país no mapa não faz mais nada, já que não há tabela para focar.
- A seção "Metodologia" ganhou um parágrafo que explica que esta é a versão pública com agregados e aponta o portal do EM-DAT para quem precisar dos registros.
- Os textos que falavam da tabela, do CSV e do `INVENTARIO.md` local foram ajustados.

Nenhum número foi inventado ou estimado: os agregados são somas diretas dos 17.083 registros do arquivo original.

## 4. Passo a passo executado

1. Inspecionei a pasta original (`index.html`, `data/`, `scripts/`, `INVENTARIO.md`) e procurei caminhos absolutos e `file://`. Não havia nenhum (seção 1).
2. Consultei os termos do EM-DAT (seção 2) e apresentei três opções à autora, que escolheu a versão só com agregados.
3. Criei a pasta `versao_web_github/` e o script `scripts/build_web_version.py`, que:
   - lê `../data/emdat_dashboard_data.js` e `../index.html` **sem alterá-los**;
   - confere que cada tipo pertence a um único grupo/subgrupo e cada país a uma única região/sub-região;
   - gera os dois cubos e confere que a soma de registros, mortes, afetados e danos bate exatamente com a base completa;
   - copia `world_countries.js` dividido em 4 arquivos, sem alterar nenhuma coordenada;
   - gera o novo `index.html` por substituições de texto. Cada substituição confere que encontrou o trecho esperado e o script falha se sobrar alguma referência a registros individuais.
4. Rodei o script a partir da pasta original:
   `python versao_web_github/scripts/build_web_version.py`
5. Testei no navegador por um servidor local (`python -m http.server`). O console não mostrou erros e o mapa, os gráficos e os KPIs apareceram.
6. **Comparação com o original:** abri o painel original e a versão pública no mesmo navegador e extraí os dados de todos os gráficos, do mapa de calor e dos KPIs para os 4 indicadores (mortes, eventos, afetados e danos) e para o filtro "só Natural". Os resultados foram **idênticos** (mesma assinatura numérica nos dois).
7. Inicializei um repositório git em `versao_web_github/` e enviei para `https://github.com/lucascunha1979/painel-EM-DAT` (branch `main`). A conexão deste PC derrubava uploads grandes (erro "Connection was reset"). Por isso o envio foi feito em vários commits pequenos, um arquivo por vez, e o mapa foi dividido em 4 partes (passo 3).
8. Ativação do GitHub Pages: em Settings → Pages → Source "Deploy from a branch" → branch `main`, pasta `/ (root)` → Save. Essa etapa precisa ser feita com login na conta do GitHub e foi feita pela autora em 18/12/2026.
9. Conferi o endereço público: https://lucascunha1979.github.io/painel-EM-DAT/ abriu com o mapa (242 países), os gráficos e os mesmos totais do painel original (17.083 eventos e 1.925.161 mortes).

## 5. Como atualizar no futuro

Se a planilha do EM-DAT for atualizada:

```
cd C:\Users\lucas\Downloads\painel_desastres_emdat
python scripts/build_data.py                         # regera os dados do painel local (original)
python scripts/build_html.py                         # regera o index.html local
python versao_web_github/scripts/build_web_version.py  # regera a versão pública
cd versao_web_github
git add -A
git commit -m "Atualiza dados agregados"
git push
```

O GitHub Pages republica sozinho em 1 a 2 minutos.

## 6. Atribuição

Emergency Events Database (EM-DAT), UCLouvain / CRED, Brussels, Belgium, https://www.emdat.be/. Este painel não é um produto oficial do CRED/UCLouvain.
