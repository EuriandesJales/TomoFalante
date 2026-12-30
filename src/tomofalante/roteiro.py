"""O roteiro: um texto por capítulo com o que será falado e as lacunas marcadas."""
import re
import unicodedata
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from .capitulos import NUMERADO, Capitulo
from .lacunas import LEGENDA, Lacuna, casar_entre_paginas, separar
from .limpeza import juntar, ordenar_colunas, para_ouvir, separar_notas
from .modelo import Linha, Pagina

FALTA = re.compile(r"\[FALTA (.+)\]")
Item = Linha | Lacuna


@dataclass
class Folha:
    """Uma página já separada em texto, lacunas e notas."""
    numero: int
    itens: list[Item]
    notas: list[Linha] = field(default_factory=list)


def preparar(paginas: list[Pagina], corpo: float, ignorar: set[str]) -> list[Folha]:
    folhas = []
    for pagina in paginas:
        ordenar_colunas(pagina)
        notas = separar_notas(pagina, corpo)
        folhas.append(Folha(pagina.numero, separar(pagina, corpo, ignorar), notas))
    casar_entre_paginas([f.itens for f in folhas])
    return folhas


def montar(cap: Capitulo, pedaco: "Pedaco", antigas: dict[str, Lacuna]) -> tuple[str, list[Lacuna]]:
    """O roteiro de um capítulo. As lacunas já descritas antes entram com a descrição."""
    lacunas = [i for i in pedaco.itens if isinstance(i, Lacuna)]
    for l in lacunas:
        if velha := antigas.get(l.rotulo):
            l.descricao, l.origem, l.dispensada = velha.descricao, velha.origem, velha.dispensada
            l.resolvida = bool(velha.descricao)
    paragrafos = [p for p in (cap.parte, cap.titulo) if p]
    for bloco in _blocos(pedaco.itens):
        if isinstance(bloco, Lacuna):
            paragrafos.append(bloco.descricao or f"[FALTA {bloco.rotulo}]")
        else:
            paragrafos += _falar(bloco)
    if pedaco.notas:
        paragrafos += ["Notas.", *_falar(pedaco.notas)]
    return "\n\n".join(paragrafos) + "\n", lacunas


def _falar(linhas: list[Linha]) -> list[str]:
    return [t for t in map(para_ouvir, juntar(linhas)) if re.search(r"\w", t)]


# Onde cada capítulo começa e termina

@dataclass
class Pedaco:
    """A parte do livro que pertence a um capítulo."""
    itens: list[Item] = field(default_factory=list)
    notas: list[Linha] = field(default_factory=list)


def dividir(lista: list[Capitulo], folhas: list[Folha]) -> list[Pedaco]:
    """Reparte o livro entre os capítulos, sem perder nem repetir nada depois do primeiro."""
    por_numero = {f.numero: f for f in folhas}
    inicios: list[tuple[int, int]] = []
    impressos: set[int] = set()  # os itens do título impresso, que já é falado
    depois = 0
    trocados = _fora_de_ordem(lista, por_numero)
    for n, cap in enumerate(lista):
        itens = por_numero[cap.pagina].itens if cap.pagina in por_numero else []
        if n in trocados:
            de, ate = trocados[n]
            impressos |= {id(i) for i in itens[de:ate]}
            inicios.append((cap.pagina, de))
            continue
        if cap.parte:
            impressos |= _titulo_depois_da_abertura(cap, folhas)
        divide = n > 0 and lista[n - 1].pagina == cap.pagina
        achado = _achar_titulo(itens, cap.titulo, depois if divide else 0)
        if not achado:
            # título não achado: a página é de quem começa nela; se dois começam, é do primeiro
            inicios.append((cap.pagina, len(itens) if divide else 0))
            depois = len(itens) if divide else 0
            continue
        de, ate = achado
        impressos |= {id(i) for i in itens[de:ate]}
        if not divide and all(isinstance(i, Linha) and len(i.texto.split()) < 6 for i in itens[:de]):
            # só o número do capítulo ou uma palavra solta acima do título
            impressos |= {id(i) for i in itens[:de] if _chave(i.texto) in _chave(cap.titulo)}
            de = 0
        inicios.append((cap.pagina, de))
        depois = ate
    pedacos = [Pedaco() for _ in lista]
    for folha in folhas:
        for n, item in enumerate(folha.itens):
            dono = _dono(inicios, (folha.numero, n))
            if dono is not None and id(item) not in impressos:
                pedacos[dono].itens.append(item)
        dono = _dono(inicios, (folha.numero, max(0, len(folha.itens) - 1)))
        if dono is not None:
            pedacos[dono].notas += folha.notas
    return pedacos


def _dono(inicios: list[tuple[int, int]], lugar: tuple[int, int]) -> int | None:
    donos = [(inicio, n) for n, inicio in enumerate(inicios) if inicio <= lugar]
    return max(donos)[1] if donos else None


def _fora_de_ordem(lista: list[Capitulo], por_numero: dict[int, Folha]) -> dict[int, tuple[int, int]]:
    """Capítulos da mesma página impressos em ordem diferente da lista: vale o lugar de cada título."""
    trocados = {}
    for pagina in {c.pagina for c in lista} & set(por_numero):
        juntos = [n for n, c in enumerate(lista) if c.pagina == pagina]
        lugares = [_achar_titulo(por_numero[pagina].itens, lista[n].titulo) for n in juntos]
        if None not in lugares and len(set(lugares)) == len(lugares) and lugares != sorted(lugares):
            trocados |= dict(zip(juntos, lugares))
    return trocados


def _titulo_depois_da_abertura(cap: Capitulo, folhas: list[Folha]) -> set[int]:
    """O capítulo que abre uma parte começa na página dela: tira dali o nome da parte e, adiante, o título."""
    perto = [f for f in folhas if cap.pagina <= f.numero <= cap.pagina + 4]
    abertura = perto[0].itens if perto and perto[0].numero == cap.pagina else []
    achado = None if _achar_titulo(abertura, cap.titulo) else next(((f, a) for f in perto[1:] if (a := _achar_titulo(f.itens, cap.titulo))), None)
    if not achado:
        return set()
    folha, (de, ate) = achado
    nome = _achar_titulo(abertura, cap.parte)
    return {id(i) for i in folha.itens[de:ate]} | ({id(i) for i in abertura[nome[0]:nome[1]]} if nome else set())


def _chave(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in sem_acento if c.isalnum())


def _achar_titulo(itens: list[Item], titulo: str, desde: int = 0) -> tuple[int, int] | None:
    """Onde o título está impresso: o primeiro item dele e o primeiro depois dele."""
    alvos = {_chave(titulo), _chave(NUMERADO.sub("", titulo, count=1))} - {""}
    for n in range(desde, len(itens)):
        junto = ""
        for k in range(n, min(n + 4, len(itens))):
            if not isinstance(itens[k], Linha):
                break
            junto += _chave(itens[k].texto)
            if any(SequenceMatcher(None, junto, alvo).ratio() >= 0.85 for alvo in alvos):
                return n, k + 1
    return None


# Do texto para a voz

def _blocos(itens: list[Item]) -> list[Lacuna | list[Linha]]:
    """Agrupa as linhas seguidas. Figura no meio de uma frase espera a frase acabar."""
    blocos: list[Lacuna | list[Linha]] = []
    texto: list[Linha] = []
    espera: list[Lacuna | list[Linha]] = []

    def soltar() -> None:
        nonlocal texto, espera
        blocos.extend(([texto] if texto else []) + espera)
        texto, espera = [], []

    n = 0
    while n < len(itens):
        item = itens[n]
        legenda = _fim_da_legenda(itens, n)
        if legenda:
            espera.append(itens[n:legenda])
            n = legenda
            continue
        if isinstance(item, Lacuna):
            if item.tipo in ("figura", "tabela", "página"):
                espera.append(item)
            else:
                soltar()
                blocos.append(item)
        else:
            if espera and not (texto and texto[-1].texto.rstrip()[-1:] not in ".!?:;" and item.texto[:1].islower()):
                soltar()
            texto.append(item)
        n += 1
    soltar()
    return blocos


def _fim_da_legenda(itens: list[Item], n: int) -> int | None:
    """Se em n começa a legenda de uma figura ou tabela vizinha, onde ela termina."""
    linha = itens[n]
    achado = LEGENDA.match(linha.texto) if isinstance(linha, Linha) else None
    vizinhas = [i for i in itens[max(0, n - 1):n + 2] if isinstance(i, Lacuna) and i.tem_legenda]
    if not achado or not any(v.numero == achado.group(2) for v in vizinhas):
        return None
    n += 1
    while n < len(itens) and isinstance(itens[n], Linha):  # a legenda pode ocupar mais de uma linha
        antes, seguinte = itens[n - 1], itens[n]
        perto = 0 < seguinte.caixa.y0 - antes.caixa.y0 < 1.6 * antes.tamanho
        if not (perto and seguinte.tamanho == antes.tamanho and antes.texto.rstrip()[-1:] not in ".!?:;"):
            break
        n += 1
    return n


def texto_falado(roteiro: str, lacunas: dict[str, Lacuna]) -> str:
    """O que o Piper recebe: uma fala por linha, com um aviso no lugar de cada lacuna aberta."""
    falas: list[str] = []
    equacoes: list[str | None] = []

    def avisar_equacoes() -> None:
        if len(equacoes) == 1:
            falas.append(f"Expressão matemática {equacoes[0]}." if equacoes[0] else "Expressão matemática.")
        elif equacoes:
            falas.append("Expressões matemáticas.")
        equacoes.clear()

    for linha in filter(None, map(str.strip, roteiro.splitlines())):
        achado = FALTA.fullmatch(linha)
        lacuna = lacunas.get(achado.group(1)) if achado else None
        if lacuna and lacuna.tipo == "equação":
            equacoes.append(lacuna.numero)
            continue
        avisar_equacoes()
        if not achado:
            falas.append(linha)
        elif lacuna and not lacuna.tem_legenda:
            falas.append({"código": "Bloco de código.", "tabela": "Tabela.", "figura": "Imagem.",
                          "página": f"Página {lacuna.pagina}, ilegível."}[lacuna.tipo])
    avisar_equacoes()
    return "\n".join(falas)


def conferir_lacunas(roteiro: str, lacunas: list[Lacuna]) -> None:
    """A lacuna cuja linha saiu do roteiro foi resolvida, pela ferramenta ou à mão."""
    abertas = {m.group(1) for linha in roteiro.splitlines() if (m := FALTA.fullmatch(linha.strip()))}
    for lacuna in lacunas:
        lacuna.resolvida = lacuna.rotulo not in abertas
