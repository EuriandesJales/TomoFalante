"""Deixa o texto pronto para ser ouvido: margens, colunas, notas e parágrafos."""
import re
import unicodedata
from collections import Counter
from dataclasses import replace
from statistics import median

from .modelo import Caixa, Linha, Pagina, Trecho


def tamanho_do_corpo(paginas: list[Pagina]) -> float:
    """O tamanho de letra mais usado no livro."""
    tamanhos: Counter[float] = Counter()
    for pagina in paginas:
        for linha in pagina.linhas:
            tamanhos[round(linha.tamanho * 2) / 2] += len(linha.texto)
    return tamanhos.most_common(1)[0][0] if tamanhos else 10.0


MARGEM = 0.08      # parte de cima e de baixo da página onde ficam cabeçalho e rodapé
REPETE = 3         # páginas
MARCADOR = re.compile(r"(?:[•●○▪■◦‣*–—-]|\d{1,2}[.)]|[a-zA-Z][.)])\s+\S")
NOTA = re.compile(r"(?:\d{1,3}|[*†‡]+)[.)]?\s*[^\W\d_]")
FIM = ".!?:;"


def tirar_margens(paginas: list[Pagina]) -> None:
    """Tira cabeçalho, rodapé e número de página."""
    vezes: Counter[str] = Counter()
    for pagina in paginas:
        vezes.update({_molde(l) for l in pagina.linhas if _na_margem(l, pagina)})
    for pagina in paginas:
        pagina.linhas = [l for l in pagina.linhas if not (
            _na_margem(l, pagina) and (vezes[_molde(l)] >= REPETE or re.fullmatch(r"\W*(\d+|[ivxlc]+)\W*", l.texto, re.I)))]


def _na_margem(linha: Linha, pagina: Pagina) -> bool:
    meio = (linha.caixa.y0 + linha.caixa.y1) / 2
    return meio < MARGEM * pagina.altura or meio > (1 - MARGEM) * pagina.altura


def _molde(linha: Linha) -> str:
    return re.sub(r"\d+", "#", re.sub(r"\s", "", linha.texto.lower()))


def ordenar_colunas(pagina: Pagina) -> None:
    """Em página de duas colunas, põe a da esquerda inteira antes da direita."""
    pecas = [(l, t) for l in pagina.linhas for t in (l.trechos or (Trecho(l.texto, l.caixa),))]
    meio = _corredor(pagina, [t.caixa for _, t in pecas])
    if meio is None:
        return
    ordem: list[Linha] = []
    lados: tuple[list[Linha], list[Linha]] = ([], [])
    for linha in pagina.linhas:
        trechos = linha.trechos or (Trecho(linha.texto, linha.caixa),)
        if any(t.caixa.x0 < meio < t.caixa.x1 for t in trechos):  # linha de largura inteira: fecha o que veio antes
            ordem += lados[0] + lados[1] + [linha]
            lados = ([], [])
            continue
        for lado, meus in ((0, [t for t in trechos if t.caixa.x1 <= meio]), (1, [t for t in trechos if t.caixa.x0 >= meio])):
            if meus:
                caixa = meus[0].caixa
                for t in meus[1:]:
                    caixa = caixa.unir(t.caixa)
                lados[lado].append(replace(linha, texto=" ".join(t.texto for t in meus), caixa=caixa, trechos=tuple(meus)))
    pagina.linhas = ordem + lados[0] + lados[1]


def _corredor(pagina: Pagina, caixas: list[Caixa]) -> float | None:
    """O meio do espaço vazio entre duas colunas, se houver."""
    livres = []
    for n in range(35, 66):
        x = pagina.largura * n / 100
        esquerda = [c for c in caixas if c.x1 <= x]
        direita = [c for c in caixas if c.x0 >= x]
        largas = all(len(lado) >= 5 and median(c.largura for c in lado) >= 0.2 * pagina.largura for lado in (esquerda, direita))
        if largas and len(esquerda) + len(direita) >= 0.6 * len(caixas):
            livres.append((len(caixas) - len(esquerda) - len(direita), x))
    if not livres:
        return None
    menos = min(cruzam for cruzam, _ in livres)
    return median(x for cruzam, x in livres if cruzam == menos)


def separar_notas(pagina: Pagina, corpo: float) -> list[Linha]:
    """Tira as notas de rodapé da página e devolve."""
    inicio = len(pagina.linhas)
    while inicio and _pode_ser_nota(pagina.linhas[inicio - 1], pagina, corpo):
        inicio -= 1
    while inicio < len(pagina.linhas) and not (NOTA.match(pagina.linhas[inicio].texto) and _afastada(pagina.linhas, inicio)):
        inicio += 1
    notas = pagina.linhas[inicio:]
    del pagina.linhas[inicio:]
    return notas


def _afastada(linhas: list[Linha], n: int) -> bool:
    """Há um respiro entre o texto e a primeira nota; na saída de um comando, não há."""
    return n == 0 or linhas[n - 1].tamanho > linhas[n].tamanho or linhas[n].caixa.y0 - linhas[n - 1].caixa.y1 > 0.8 * linhas[n].tamanho


def _pode_ser_nota(linha: Linha, pagina: Pagina, corpo: float) -> bool:
    return linha.tamanho <= 0.9 * corpo and linha.caixa.y0 > pagina.altura / 2 and len(linha.trechos) < 2 and not linha.fixa


def juntar(linhas: list[Linha]) -> list[str]:
    """Junta as linhas em parágrafos."""
    if not linhas:
        return []
    passos = [b.caixa.y0 - a.caixa.y0 for a, b in zip(linhas, linhas[1:]) if 0 < b.caixa.y0 - a.caixa.y0 < 3 * a.tamanho]
    passo = median(passos) if passos else 0
    direita = max(l.caixa.x1 for l in linhas)
    paragrafos, n = [linhas[0].texto], 1  # n: linhas no parágrafo atual
    for antes, linha in zip(linhas, linhas[1:]):
        if _continua(antes, linha, passo, direita, item=n == 1 and bool(MARCADOR.match(paragrafos[-1]))):
            paragrafos[-1] = _emendar(paragrafos[-1], linha.texto)
            n += 1
        else:
            paragrafos.append(linha.texto)
            n = 1
    return paragrafos


def _continua(antes: Linha, linha: Linha, passo: float, direita: float, item: bool) -> bool:
    if MARCADOR.match(linha.texto):
        return False
    maior, menor = max(antes.tamanho, linha.tamanho), min(antes.tamanho, linha.tamanho)
    if maior > 1.4 * menor:
        return False
    acabou = antes.texto.rstrip()[-1:] in FIM
    if not acabou and linha.texto[:1].islower():
        return True
    if maior > 1.2 * menor or linha.caixa.y0 < antes.caixa.y0:  # outro tamanho de letra, ou outra página
        return False
    if passo and linha.caixa.y0 - antes.caixa.y0 > 1.22 * passo:
        return False
    if not item and linha.caixa.x0 - antes.caixa.x0 > 0.8 * linha.tamanho:  # recuo
        return False
    curta = antes.caixa.x1 < direita - 0.25 * (direita - antes.caixa.x0)  # acabou bem antes da margem
    return not (curta and (acabou or linha.texto[:1].isupper()))


def _emendar(texto: str, seguinte: str) -> str:
    if re.search(r"\w-$", texto):
        return (texto[:-1] if seguinte[:1].islower() else texto) + seguinte
    return f"{texto} {seguinte}"


def para_ouvir(texto: str) -> str:
    """Tira o que só serve para os olhos."""
    texto = re.sub(r"<?(?:https?://|www\.)[^\s>)]*[^\s>).,;:]>?", "link", texto)
    texto = re.sub(r"\s*(?:→|->|=>)\s*", ", ", texto)
    texto = "".join(c for c in texto if unicodedata.category(c) not in ("So", "Cf", "Co", "Cc", "Cn"))
    texto = re.sub(r"^\s*[•●○▪■◦‣*]\s*", "", texto)
    return " ".join(texto.split())
