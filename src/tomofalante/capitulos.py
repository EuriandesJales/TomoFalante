"""Acha os capítulos e guarda a lista num arquivo que a pessoa pode editar."""
import re
from dataclasses import dataclass, replace
from pathlib import Path

from .limpeza import tamanho_do_corpo
from .modelo import ItemSumario, Linha, Pagina

TITULO = re.compile(r"\s*(cap[ií]tulo|t[oó]pico|ap[eê]ndice|unidade|aula|li[cç][aã]o)\b", re.I)
NUMERADO = re.compile(TITULO.pattern + r"\s*(\d+|[ivxlc]+|[a-z])\b", re.I)
# até duas palavrinhas antes do título: é como o OCR lê um ícone ao lado dele
SUJEIRA = re.compile(r"(?:\W*\w{1,3}\W+){0,2}(?=" + NUMERADO.pattern + ")", re.I)
FORA = re.compile(r"\s*(capa|contracapa|folha de rosto|sum[aá]rio|[ií]ndice|table of contents|contents|cr[eé]ditos|refer[eê]ncias|bibliografia)\b", re.I)
ITEM = re.compile(r"\[([xX ])\]\s*(\d+)\s*\|\s*([^|]*[^|\s])\s*(?:\|\s*(.*\S)\s*)?")
CABECALHO = """\
# Um capítulo por linha: [x] página | título | parte (opcional)
# [x] entra no audiobook, [ ] fica de fora. Mude, apague ou acrescente linhas à vontade.
"""


@dataclass(frozen=True)
class Capitulo:
    pagina: int
    titulo: str
    parte: str | None = None
    incluir: bool = True


class ListaInvalida(Exception):
    pass


def do_sumario(itens: tuple[ItemSumario, ...]) -> list[Capitulo]:
    while len(itens) == 1 and itens[0].filhos:
        itens = itens[0].filhos
    lista: list[Capitulo] = []

    def descer(itens: tuple[ItemSumario, ...], parte: str | None) -> None:
        for item in itens:
            if not TITULO.match(item.titulo) and any(TITULO.match(f.titulo) for f in item.filhos):
                primeiro = len(lista)
                descer(item.filhos, item.titulo)
                if item.pagina and len(lista) > primeiro and item.pagina < lista[primeiro].pagina:
                    lista[primeiro] = replace(lista[primeiro], pagina=item.pagina)  # a abertura da parte vai junto
            elif item.pagina:
                lista.append(Capitulo(item.pagina, item.titulo or f"Página {item.pagina}", parte))
            else:
                continue
            parte = None  # o nome da parte só é falado no primeiro capítulo dela

    descer(itens, None)
    return _arrumar(lista)


def _arrumar(lista: list[Capitulo]) -> list[Capitulo]:
    lista = [replace(c, incluir=not FORA.match(c.titulo)) for c in sorted(lista, key=lambda c: c.pagina)]
    if lista and lista[0].pagina > 1:
        lista.insert(0, Capitulo(1, "Abertura", incluir=False))
    return lista


def do_texto(paginas: list[Pagina]) -> list[Capitulo]:
    """Acha os títulos pelo tamanho da letra. Havendo "Capítulo 1", "Capítulo 2"..., só eles contam."""
    corpo = tamanho_do_corpo(paginas)
    numerados, grandes = [], []
    for pagina in paginas:
        if sum(bool(NUMERADO.match(l.texto)) for l in pagina.linhas) >= 3:
            continue  # é o sumário impresso
        for n, linha in enumerate(pagina.linhas):
            sujeira = SUJEIRA.match(linha.texto)
            if sujeira and linha.tamanho >= 1.2 * corpo:
                titulo = _titulo_inteiro(pagina.linhas[n:n + 3], corpo)[sujeira.end():]
                numerados.append(Capitulo(pagina.numero, titulo))
                break
        for n, linha in enumerate(pagina.linhas):
            if linha.caixa.y0 < pagina.altura / 3 and linha.tamanho >= 1.6 * corpo and _tem_palavra(linha):
                grandes.append(Capitulo(pagina.numero, _titulo_inteiro(pagina.linhas[n:n + 3], corpo)))
                break
    if len(numerados) >= 3:
        return _arrumar(numerados)
    com_numero = {c.pagina for c in numerados}
    return _arrumar(numerados + [c for c in grandes if c.pagina not in com_numero])


def _tem_palavra(linha: Linha) -> bool:
    return bool(re.search(r"[^\W\d_]{3}", linha.texto))


def _titulo_inteiro(linhas: list[Linha], corpo: float) -> str:
    partes = [linhas[0].texto]
    for antes, linha in zip(linhas, linhas[1:]):
        if linha.tamanho < 1.2 * corpo or linha.caixa.y0 - antes.caixa.y1 > 2 * linha.tamanho:
            break
        partes.append(linha.texto)
    return " ".join(partes)


def ler_texto(arquivo: Path) -> str:
    """O que a pessoa salvou: alguns editores não usam UTF-8."""
    dados = arquivo.read_bytes()
    try:
        return dados.decode("utf-8-sig")
    except UnicodeDecodeError:
        return dados.decode("cp1252", "replace")


def gravar(lista: list[Capitulo], arquivo: Path) -> None:
    limpo = lambda texto: texto.replace("|", "/")
    linhas = [f"[{'x' if c.incluir else ' '}] {c.pagina} | {limpo(c.titulo)}" + (f" | {limpo(c.parte)}" if c.parte else "") for c in lista]
    arquivo.write_text(CABECALHO + "\n".join(linhas) + "\n", encoding="utf-8")


def ler(arquivo: Path, total: int) -> list[Capitulo]:
    lista = []
    for numero, linha in enumerate(ler_texto(arquivo).splitlines(), 1):
        linha = linha.strip()
        if not linha or linha.startswith("#"):
            continue
        achado = ITEM.fullmatch(linha)
        if not achado:
            raise ListaInvalida(f"linha {numero}: use o formato [x] página | título")
        marca, pagina, titulo, parte = achado.groups()
        if not 1 <= int(pagina) <= total:
            raise ListaInvalida(f"linha {numero}: o livro vai da página 1 à {total}")
        lista.append(Capitulo(int(pagina), titulo, parte, marca != " "))
    if not any(c.incluir for c in lista):
        raise ListaInvalida("nenhum capítulo está marcado com [x]")
    return sorted(lista, key=lambda c: c.pagina)
