# raphateixeira.github.io

Site pessoal do Prof. Dr. Raphael Teixeira (FEE/CAMTUC — UFPA), construído com [Quarto](https://quarto.org/):
ensino, pesquisa, projetos de iniciação científica, publicações, laboratório e documentos.

## Estrutura

- `index.qmd` — página inicial (apresentação, semestre atual, novidades, linhas de pesquisa, publicações recentes)
- Ensino: o menu leva ao site do repositório [Ensino](https://raphateixeira.github.io/Ensino/) (disciplinas e horários)
- `Pesquisa/` — linhas e repositórios de pesquisa
- `Projetos/` — temas de iniciação científica (um `.qmd` por tema, listados automaticamente)
- `Publicacoes/` — artigos, tese, dissertação e trabalhos orientados
- `LINCE/` — laboratório: equipamentos e bancadas
- `Documentos/`, `Editais/` — normas institucionais e editais
- `Perfil/` — apresentação do docente
- `Mapa/` — mapa de tudo o que está no GitHub (contas raphateixeira e linceufpa): repositórios, sites e páginas.
  **Gerado** por `scripts/gerar_mapa.py`; não editar à mão (ver "Atualizar o mapa")
- `_quarto.yml` — navbar e configuração do site
- `custom.scss` — componentes próprios deste site (classes `.site-*`)
- `_rodape.html` — rodapé com links institucionais, bases de pesquisa e perfis

O visual base (navbar, tipografia, cartões, botões) vem do tema compartilhado `TemaRTx.scss`, mantido em
[raphateixeira/.github](https://github.com/raphateixeira/.github) e baixado no build (não versionado aqui).

## Manutenção a cada semestre

Na página inicial, atualizar "Neste semestre" e "Novidades"; a grade de horários fica no repositório `Ensino`
(`horarios.csv`).

## Atualizar o mapa

Sempre que criar, apagar ou publicar repositórios ou páginas, rodar localmente (precisa do `gh` com a conta
raphateixeira, para ver os privados), conferir e fazer commit e push:

```bash
python3 scripts/gerar_mapa.py                    # privados: só nome e categoria, sem link
python3 scripts/gerar_mapa.py --privados omitir  # sem os privados
```

Repositório novo aparece em "Outros" até ser posto numa categoria (dicionário `CATEGORIAS` no script).
O site é público: o que aparece no mapa, inclusive o nome dos privados, qualquer pessoa vê.

## Desenvolvimento local

```bash
sh ../.github/scripts/atualizar-tema.sh   # baixa o TemaRTx.scss canônico
pip install -r requirements.txt
quarto preview
```

## Publicação

Todo push em `main` roda `.github/workflows/publish.yml`, que chama o workflow compartilhado de
`raphateixeira/.github`: renderiza com Quarto e publica no GitHub Pages.
