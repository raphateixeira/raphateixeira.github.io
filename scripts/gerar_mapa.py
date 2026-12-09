#!/usr/bin/env python3
"""Gera Mapa/index.qmd: mapa estrutural de tudo o que está no GitHub (raphateixeira + linceufpa).

Rodar LOCALMENTE (precisa do `gh` autenticado na conta raphateixeira, para ver os privados):

    python3 scripts/gerar_mapa.py                 # privados: nome + categoria (padrão)
    python3 scripts/gerar_mapa.py --privados omitir

Fontes: `gh repo list` (repositórios), `gh api repos/<dono>/<repo>/pages` (sites) e o
`sitemap.xml` de cada site (páginas); o título e o tipo (nota × apresentação) vêm do HTML publicado.
O resultado é uma página estática: o CI não refaz nada disso (não tem acesso aos privados).
"""
import argparse
import datetime as dt
import html
import json
import re
import subprocess
import sys
import unicodedata
import urllib.request
from collections import OrderedDict, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CONTAS = ["raphateixeira", "linceufpa"]
SAIDA = Path(__file__).resolve().parent.parent / "Mapa" / "index.qmd"

# Categoria de cada repositório. Repositório novo, sem entrada aqui, aparece em "Outros":
# basta acrescentá-lo a uma categoria e rodar de novo.
CATEGORIAS = OrderedDict([
    ("Site pessoal (hub)", ["raphateixeira/raphateixeira.github.io"]),
    ("Ensino", ["raphateixeira/Ensino"]),
    ("Projetos: Laboratório Virtual", ["raphateixeira/LabVirtual"]),
    ("Notas de estudo", [
        "raphateixeira/Notas", "raphateixeira/IdentificacaoSistemas", "raphateixeira/RespostaFrequencia",
        "raphateixeira/ControleDigital", "raphateixeira/ControleMPC"]),
    ("Pesquisa: controle baseado em dados", [
        "raphateixeira/DeePC", "raphateixeira/Koopman",
        "raphateixeira/DMD-EDMD", "raphateixeira/SINDy", "raphateixeira/RL"]),
    ("Pesquisa: projetos e artigos", [
        "raphateixeira/ControleBoost", "raphateixeira/deepc-rst-boost", "raphateixeira/dBloco",
        "raphateixeira/Artigos2027", "raphateixeira/BolsaProdutividade"]),
    ("Orientações em andamento ou arquivadas", [
        "raphateixeira/MScOseias", "raphateixeira/TCCTermovisao", "raphateixeira/Projeto-Aeropendulo"]),
    ("LINCE: site e bancadas", [
        "linceufpa/linceufpa.github.io", "linceufpa/InversorTrifasico", "linceufpa/ConversoresCCCC",
        "linceufpa/ProjetosCCS", "linceufpa/PlataformaLINCE", "linceufpa/MicroRede",
        "linceufpa/LaboratorioControle", "linceufpa/Prototipo-ModuloImpressao",
        "linceufpa/Projeto-Aeropendulo", "linceufpa/Filtro-SK"]),
    ("LINCE: orientações concluídas e pesquisa", [
        "linceufpa/AnaliseDGA", "linceufpa/DiagnosticoMalaria", "linceufpa/PIDAlgoritmoGenetico",
        "linceufpa/IdentificacaoJusante", "linceufpa/ImputacaoInsolacao"]),
    ("Administrativo", ["raphateixeira/ProgressaoAssociadoII"]),
    ("Infraestrutura", ["raphateixeira/.github", "raphateixeira/raphateixeira", "linceufpa/linceufpa"]),
])


# Sites guarda-chuva: cada pasta de 1º nível (disciplina, tema, seção) vira uma caixa própria.
DIVIDIR = {"raphateixeira/Ensino", "raphateixeira/Notas", "raphateixeira/raphateixeira.github.io"}


def gh(*args):
    tok = subprocess.run(["gh", "auth", "token", "--user", "raphateixeira"],
                         capture_output=True, text=True, check=True).stdout.strip()
    r = subprocess.run(["gh", *args], capture_output=True, text=True, env={"GH_TOKEN": tok, "PATH": "/opt/homebrew/bin:/usr/bin:/bin"})
    return r.returncode, r.stdout


def baixa(url, limite=400_000):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "gerar-mapa"}), timeout=25) as r:
            return r.read(limite).decode("utf-8", "replace")
    except Exception:
        return None


def repositorios():
    campos = "name,nameWithOwner,visibility,description,isArchived,pushedAt"
    repos = []
    for c in CONTAS:
        _, out = gh("repo", "list", c, "--limit", "200", "--json", campos)
        repos += json.loads(out)
    def pages(r):
        cod, out = gh("api", f"repos/{r['nameWithOwner']}/pages", "--jq", ".html_url")
        r["site"] = out.strip() if cod == 0 and out.strip() else None
        return r
    with ThreadPoolExecutor(12) as ex:
        return list(ex.map(pages, repos))


def paginas(site):
    """Lista (url, título, tipo) das páginas de um site, a partir do sitemap.xml."""
    sm = baixa(site.rstrip("/") + "/sitemap.xml")
    urls = re.findall(r"<loc>([^<]+)</loc>", sm or "")
    urls = [u for u in urls if u.startswith(site.rstrip("/"))]
    def info(u):
        h = baixa(u) or ""
        m = re.search(r"<title>(.*?)</title>", h, re.S)
        t = html.unescape(m.group(1)).strip() if m else ""
        t = t.split(" – ")[0].strip()
        tipo = "apresentação" if '<div class="reveal">' in h else "página"
        return u, (t or u.rsplit("/", 1)[-1]), tipo
    with ThreadPoolExecutor(16) as ex:
        res = list(ex.map(info, urls))
    return sorted(res, key=lambda x: x[0])


def pasta(site, url):
    rel = url[len(site.rstrip("/")) + 1:]
    return rel.rsplit("/", 1)[0] if "/" in rel else ""


def bloco_repo(r, args, varios=False):
    nome, dono = r["name"], r["nameWithOwner"].split("/")[0]
    privado = r["visibility"] == "PRIVATE"
    selo = (" 🔒" if privado else "") + (" 📦" if r["isArchived"] else "")
    data = (r.get("pushedAt") or "")[:10]
    linhas = []
    if privado:
        desc = r.get("description") or "" if args.privados == "descricao" else ""
        linhas.append(f"- **{nome}**{selo} <span class='mapa-tenue'>· {dono} · privado (sem acesso público)"
                      f"{' · ' + data if data else ''}</span>" + (f"<br>{html.escape(desc)}" if desc else ""))
        return "\n".join(linhas) + "\n"
    repo_url = f"https://github.com/{r['nameWithOwner']}"
    cab = f"[{nome}]({repo_url}){selo}"
    desc = html.escape(r.get("description") or "")
    if not r.get("site"):
        return f"- **{cab}** <span class='mapa-tenue'>· {dono} · sem site · {data}</span><br>{desc}\n"
    pgs = r.get("paginas") or []
    if not pgs:
        return (f"- **{cab}** <span class='mapa-tenue'>· {dono} · {data}</span><br>{desc}<br>"
                f"<span class='mapa-aviso'>Site configurado, ainda sem publicação ({r['site']}).</span>\n")
    if r["nameWithOwner"] in DIVIDIR:
        return bloco_dividido(r, pgs, desc, repo_url, varios)
    out = [f"<details class='mapa-repo'><summary><strong>{nome}</strong>{selo} "
           f"<span class='mapa-tenue'>· {dono} · {resumo(pgs)} · {data}</span></summary>\n",
           f"{desc}<br>[Abrir o site]({r['site']}) · [Repositório]({repo_url})\n",
           lista_paginas(pgs, r["site"])]
    out.append("\n</details>\n")
    return "\n".join(out) + "\n"


def resumo(pgs):
    napres = sum(1 for p in pgs if p[2] == "apresentação")
    return (f"{len(pgs)} página" + ("s" if len(pgs) > 1 else "")
            + (f", {napres} apresentaç" + ("ões" if napres > 1 else "ão") if napres else ""))


def lista_paginas(pgs, base):
    """Páginas agrupadas por subpasta (relativa a base)."""
    grupos = defaultdict(list)
    for p in pgs:
        grupos[pasta(base, p[0])].append(p)
    out = []
    for g in sorted(grupos):
        if len(grupos) > 1 or g:
            out.append(f"\n**{g or 'página principal'}**\n")
        for u, t, tipo in grupos[g]:
            marca = " <span class='mapa-slide'>slides</span>" if tipo == "apresentação" else ""
            out.append(f"- [{t}]({u}){marca}")
    return "\n".join(out)


def chave(txt):
    """Ordenação alfabética que ignora acentos e maiúsculas (Álgebra junto do A)."""
    return unicodedata.normalize("NFKD", txt).encode("ascii", "ignore").decode().lower()


def bonito(nome):
    """topicos-controle -> Topicos controle (só quando a pasta não tem página que dê o título)."""
    t = nome.replace("-", " ").replace("_", " ")
    return t[:1].upper() + t[1:]


def titulo_pasta(nome, pgs, base):
    """Nome de uma pasta: título do index.html dela, ou da página principal (sem números no nome)."""
    for u, t, _ in pgs:
        rel = u[len(base):]
        if rel == f"{nome}/index.html":
            return t
    for u, t, _ in pgs:
        rel = u[len(base):]
        arq = rel.split("/")[-1]
        if rel.count("/") == 1 and not re.search(r"\d", arq):
            return t
    return bonito(nome)


def bloco_dividido(r, pgs, desc, repo_url, varios=False):
    """Site guarda-chuva (Ensino, Notas, site pessoal): uma caixa por pasta de 1º nível."""
    base = r["site"].rstrip("/") + "/"
    out = [f"### {r['name']}\n"] if varios else []
    out.append(f"{desc} · [Abrir o site]({r['site']}) · [Repositório]({repo_url})\n")
    soltas, pastas = [], defaultdict(list)
    for p in pgs:
        rel = p[0][len(base):]
        (pastas[rel.split("/")[0]] if "/" in rel else soltas).append(p)
    for u, t, _ in soltas:
        rotulo = "Página inicial" if u.endswith("/index.html") and u[len(base):] == "index.html" else t
        out.append(f"- [{rotulo}]({u})")
    blocos = []
    for nome, ps in pastas.items():
        tit = titulo_pasta(nome, ps, base)
        if len(ps) == 1:
            blocos.append((tit, f"- [{tit}]({ps[0][0]})"))
            continue
        blocos.append((tit, f"<details class='mapa-repo'><summary><strong>{tit}</strong> "
                            f"<span class='mapa-tenue'>· {resumo(ps)}</span></summary>\n\n"
                            + lista_paginas(ps, base + nome) + "\n\n</details>"))
    unicas = [b for t, b in sorted(blocos, key=lambda x: chave(x[0])) if b.startswith("- ")]
    caixas = [b for t, b in sorted(blocos, key=lambda x: chave(x[0])) if not b.startswith("- ")]
    out += unicas + [""] + caixas
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--privados", choices=["neutro", "descricao", "omitir"], default="neutro")
    args = ap.parse_args()

    repos = repositorios()
    sites = [r for r in repos if r.get("site") and r["visibility"] == "PUBLIC"]
    with ThreadPoolExecutor(6) as ex:
        for r, pg in zip(sites, ex.map(lambda r: paginas(r["site"]), sites)):
            r["paginas"] = pg
    if args.privados == "omitir":
        repos = [r for r in repos if r["visibility"] != "PRIVATE"]
    por_nome = {r["nameWithOwner"]: r for r in repos}

    total_pg = sum(len(r.get("paginas") or []) for r in repos)
    npriv = sum(r["visibility"] == "PRIVATE" for r in repos)
    hoje = dt.date.today().isoformat()

    sec, usados = [], set()
    tabela = ["| Categoria | Repositórios | Com site | Páginas |", "|---|---:|---:|---:|"]
    cats = list(CATEGORIAS.items())
    resto = [n for n in por_nome if not any(n in v for _, v in cats)]
    if resto:
        cats.append(("Outros (sem categoria em scripts/gerar_mapa.py)", resto))
    for cat, nomes in cats:
        rs = [por_nome[n] for n in nomes if n in por_nome]
        if not rs:
            continue
        usados.update(r["nameWithOwner"] for r in rs)
        npg = sum(len(r.get("paginas") or []) for r in rs)
        nsite = sum(1 for r in rs if r.get("site") and r["visibility"] == "PUBLIC")
        ancora = re.sub(r"[^a-z0-9]+", "-", cat.lower()).strip("-")
        tabela.append(f"| [{cat}](#{ancora}) | {len(rs)} | {nsite} | {npg} |")
        partes = []
        tem_dividido = any(r["nameWithOwner"] in DIVIDIR for r in rs)
        primeiro_outro = True
        for r in rs:
            if tem_dividido and len(rs) > 1 and r["nameWithOwner"] not in DIVIDIR and primeiro_outro:
                partes.append("### Outros repositórios desta categoria\n")
                primeiro_outro = False
            partes.append(bloco_repo(r, args, len(rs) > 1))
        sec.append(f"## {cat} {{#{ancora}}}\n\n" + "\n".join(partes))

    texto = f"""---
title: "Mapa"
subtitle: "Tudo o que está no GitHub: o site, os repositórios, as notas e as apresentações"
page-layout: full
---

<!-- GERADO por scripts/gerar_mapa.py em {hoje}. Não editar à mão: rode o script de novo. -->

::: {{.mapa-resumo}}
**{len(repos)} repositórios** nas contas [raphateixeira](https://github.com/raphateixeira) e
[linceufpa](https://github.com/linceufpa){f' ({npriv} privados 🔒, listados sem link)' if npriv else ''} ·
**{sum(1 for r in repos if r.get('site') and r['visibility'] == 'PUBLIC')} sites** ·
**{total_pg} páginas**. Atualizado em {dt.date.today().strftime('%d/%m/%Y')}.
:::

Clique no nome de um repositório para ver as páginas do site, agrupadas por pasta.
<span class='mapa-slide'>slides</span> marca as apresentações. 🔒 é privado e 📦 é arquivado.

{chr(10).join(tabela)}

{chr(10).join(sec)}

---

<span class='mapa-tenue'>Para atualizar: `python3 scripts/gerar_mapa.py` no repositório do site e depois commit e push.</span>
"""
    SAIDA.parent.mkdir(exist_ok=True)
    SAIDA.write_text(texto, encoding="utf-8")
    print(f"{SAIDA}: {len(repos)} repositórios, {total_pg} páginas", file=sys.stderr)


if __name__ == "__main__":
    main()
