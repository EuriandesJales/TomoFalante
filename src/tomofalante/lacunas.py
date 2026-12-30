"""Separa do texto o que a voz não consegue ler: código, equação, tabela e figura."""
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, replace

from .modelo import TORTO, Caixa, Desenho, Linha, Pagina, TipoPagina

FIGURA_MINIMA = 0.03   # parte da página
DE_LADO_MINIMO = 0.01   # texto escrito de lado; um carimbo na beirada é menor
COM_LEGENDA = 0.008    # com legenda, até uma imagem pequena é figura
FUNDO = 0.70           # imagem maior que isto, com texto por cima, é o fundo da página
REPETIDA = 5           # páginas com a mesma imagem: logotipo ou enfeite
MIUDA = 0.8            # letra menor que isto, perto de um comando, é a saída dele
ENTRE_LINHAS = 14.0     # pontos entre duas linhas de texto escrito de lado
RISCOS_DE_GRAFICO = 8
PERTO = 36.0           # pontos entre a legenda e a figura, umas 3 linhas

LEGENDA = re.compile(r"(Figura|Fig\.|Tabela|Quadro)\s+([A-Z]?\d+(?:[.\-–]\d+)*)\s*[.:–—-]*\s*(.?)", re.I)
PROMPT = re.compile(r"(?:\[?[\w.-]+@[\w.-]+[^#$]{0,40}[#$]|[#$])\s+\S")
# em letra miúda, denuncia programa ou arquivo de configuração: #!/bin/sh, rede={, }, nome="valor"
SINTAXE = re.compile(r"#!/|.*\{$|\}$|(?=.*[-=(\d])[ -~]+;$|[A-Za-z_][\w.-]{2,}=\S+$")
# nome_com_sublinhado = valor não é conta em nenhum tamanho de letra
AJUSTE = re.compile(r"[A-Za-z]\w*_\w+ ?= ?\S")
NUMERO = re.compile(r"\((\d+[.\-]\d+)\)\s*$")
OPERADOR = re.compile(r"[=≡≤≥≠≈∑∏∫√×÷±∈]")
PALAVRA = re.compile(r"[^\W\d_]{4,}")


@dataclass
class Lacuna:
    rotulo: str   # identifica a lacuna no livro inteiro: "equação 8.4, página 206"
    tipo: str     # código, equação, figura, tabela ou página
    pagina: int
    caixa: Caixa
    numero: str | None = None
    tem_legenda: bool = False
    resolvida: bool = False
    descricao: str | None = None
    origem: str | None = None   # quem descreveu: pessoa ou ia
    dispensada: bool = False    # a pessoa escolheu não descrever
    suposta: bool = False       # só a legenda foi achada: a caixa é um palpite


@dataclass
class _Grupo:
    tipo: str
    caixa: Caixa
    lugar: float  # posição entre as linhas da página
    numero: str | None = None
    tem_legenda: bool = False
    suposta: bool = False


def decorativas(paginas: list[Pagina]) -> set[str]:
    vezes = Counter(m for p in paginas for m in {d.marca for d in p.desenhos if d.imagem})
    return {marca for marca, n in vezes.items() if n >= REPETIDA}


def ignorar_letra_fixa(paginas: list[Pagina]) -> None:
    """Num livro todo em letra de máquina, ela não indica código."""
    total = sum(len(l.texto) for p in paginas for l in p.linhas)
    if sum(len(l.texto) for p in paginas for l in p.linhas if l.fixa) > 0.6 * total:
        for p in paginas:
            p.linhas = [replace(l, fixa=False) for l in p.linhas]


def separar(pagina: Pagina, corpo: float, ignorar: set[str]) -> list[Linha | Lacuna]:
    if pagina.tipo is TipoPagina.ILEGIVEL:
        return [Lacuna(f"página {pagina.numero}", "página", pagina.numero, pagina.caixa)]
    if pagina.tipo is TipoPagina.ILUSTRACAO and not pagina.linhas:
        return _rotular(pagina, [_Grupo("figura", _unir([d.caixa for d in pagina.desenhos]), 0)], set())
    legendas = {n: m for n, l in enumerate(pagina.linhas) if (m := _legenda(l, corpo))}
    livres = set(range(len(pagina.linhas))) - set(legendas)
    miudas = {n for n in livres if pagina.linhas[n].tamanho <= MIUDA * corpo}
    grupos: list[_Grupo] = []
    grupos += _com_legenda(pagina, corpo, livres, legendas, ignorar)
    grupos += _grades(pagina, livres, legendas, ignorar)
    grupos += _figuras(pagina, livres, [g.caixa for g in grupos], ignorar)
    grupos += _codigos(pagina, livres, miudas)
    grupos += _tabelas(pagina, livres, legendas)
    grupos += _equacoes(pagina, livres)
    grupos += _legendas_sozinhas(pagina, legendas, grupos)
    if pagina.tipo is TipoPagina.ILUSTRACAO and not grupos:
        caixa = _unir([d.caixa for d in pagina.desenhos])
        grupos.append(_Grupo("figura", caixa, next((k for k, l in enumerate(pagina.linhas) if l.caixa.y0 >= caixa.y0), len(pagina.linhas)) - 0.5))
    if pagina.falta_ler and not any(g.tipo in ("figura", "tabela") for g in grupos):
        grupos.append(_Grupo("figura", pagina.caixa, len(pagina.linhas)))
    return _rotular(pagina, grupos, livres | set(legendas))


def _legenda(linha: Linha, corpo: float) -> re.Match | None:
    achado = LEGENDA.match(linha.texto)
    if not achado or achado.group(3) in tuple("),;"):
        return None
    # "Figura 2.3 mostra que..." é uma frase, não uma legenda. Legenda em versalete também
    # sai em minúsculas, mas a letra dela é menor que a do texto.
    return None if achado.group(3).islower() and linha.tamanho > 0.95 * corpo else achado


def _tipo(legenda: re.Match) -> str:
    return "figura" if legenda.group(1).lower().startswith("fig") else "tabela"


def _unir(caixas: list[Caixa]) -> Caixa:
    total = caixas[0]
    for caixa in caixas[1:]:
        total = total.unir(caixa)
    return total


def _vao(a: Caixa, b: Caixa) -> float:
    """Distância vertical entre duas caixas; zero se estão na mesma altura."""
    return max(0.0, a.y0 - b.y1, b.y0 - a.y1)


def _dentro(linha: Linha, caixa: Caixa) -> bool:
    x, y = (linha.caixa.x0 + linha.caixa.x1) / 2, (linha.caixa.y0 + linha.caixa.y1) / 2
    return caixa.x0 - 4 <= x <= caixa.x1 + 4 and caixa.y0 - 4 <= y <= caixa.y1 + 4


def _manchas(desenhos: list[Desenho], folga: float) -> list[Caixa]:
    """Junta os desenhos vizinhos: uma figura costuma ser feita de muitos pedaços."""
    manchas: list[Caixa] = []
    for caixa in sorted((d.caixa for d in desenhos), key=lambda c: (c.y0, c.x0)):
        while True:
            vizinhas = [m for m in manchas if m.x0 - folga <= caixa.x1 and caixa.x0 <= m.x1 + folga and _vao(m, caixa) <= folga]
            if not vizinhas:
                break
            for m in vizinhas:
                manchas.remove(m)
                caixa = caixa.unir(m)
        manchas.append(caixa)
    return manchas


# Figuras e tabelas com legenda

def _com_legenda(pagina: Pagina, corpo: float, livres: set[int], legendas: dict[int, re.Match], ignorar: set[str]) -> list[_Grupo]:
    """A figura é tudo o que há entre a legenda e o próximo trecho de texto corrido, acima ou abaixo dela."""
    linhas, grupos = pagina.linhas, []
    corrido = _texto_corrido(linhas, corpo) - set(legendas)
    desenhos = [d.caixa for d in pagina.desenhos if d.marca not in ignorar and d.caixa.area < FUNDO * pagina.caixa.area and d.caixa.largura < 0.95 * pagina.largura]
    for n, legenda in legendas.items():
        minha, tipo = linhas[n].caixa, _tipo(legenda)
        ao_lado = lambda c: _vao(c, minha) == 0 and c.altura < 2 * minha.altura  # enfeite na altura da legenda
        opcoes = []
        for acima in (True, False):
            passo = -1 if acima else 1
            k, rotulos = n + passo, []
            while k in livres and k not in corrido:
                rotulos.append(k)
                k += passo
            parede = linhas[k].caixa if 0 <= k < len(linhas) else None
            if acima:
                y0, y1 = parede.y1 if parede and parede.y1 <= minha.y0 else 0.0, minha.y0 + 2
            else:
                y0, y1 = minha.y1 - 2, parede.y0 if parede and parede.y0 >= minha.y1 else pagina.altura
            meus = [c for c in desenhos if not ao_lado(c) and y0 - 6 <= (c.y0 + c.y1) / 2 <= y1 + 6 and c.y0 >= y0 - 20 and c.y1 <= y1 + 20]
            if meus:
                rotulos = _perto_do_desenho(rotulos, linhas, _unir(meus))
            partes = meus + [linhas[r].caixa for r in rotulos]
            if not partes:
                continue
            caixa = _unir(partes)
            miudas = sum(linhas[r].tamanho < 0.95 * corpo or _estragada(linhas[r]) for r in rotulos)
            if tipo == "figura":
                vale = (bool(meus) and _unir(meus).area >= COM_LEGENDA * pagina.caixa.area) or miudas >= 2
            else:
                vale = len(rotulos) >= 2 and (miudas >= 2 or sum(len(linhas[r].trechos) > 1 for r in rotulos) >= 2)
            if vale:
                opcoes.append((min(_vao(c, minha) for c in partes), acima, caixa, rotulos))
        if not opcoes:
            continue
        _, acima, caixa, rotulos = min(opcoes, key=lambda o: o[0])
        livres -= set(rotulos)
        desenhos = [c for c in desenhos if caixa.cortar(c).area < 0.5 * c.area or c.area == 0]
        grupos.append(_Grupo(tipo, caixa, n - 0.5 if acima else n + 0.5, legenda.group(2), True))
    return grupos


def _perto_do_desenho(rotulos: list[int], linhas: list[Linha], caixa: Caixa) -> list[int]:
    """Os rótulos ligados ao desenho, de um em um. Uma frase curta longe dele é texto."""
    perto, faltam = [], list(rotulos)
    while (proximo := next((r for r in faltam if _vao(linhas[r].caixa, caixa) <= PERTO), None)) is not None:
        perto.append(proximo)
        faltam.remove(proximo)
        caixa = caixa.unir(linhas[proximo].caixa)
    return perto


def _texto_corrido(linhas: list[Linha], corpo: float) -> set[int]:
    """Linhas de parágrafo e de título, que nunca são rótulo de figura."""
    def certa(l: Linha) -> bool:
        if _estragada(l) or len(l.trechos) > 2:
            return False
        palavras = len(PALAVRA.findall(l.texto))
        return l.tamanho >= 0.95 * corpo and ((len(l.texto.split()) >= 6 and palavras >= 2) or (l.tamanho >= 1.1 * corpo and palavras >= 1))
    certas = {k for k, l in enumerate(linhas) if certa(l)}
    for ordem, passo in ((range(1, len(linhas)), -1), (range(len(linhas) - 2, -1, -1), 1)):
        for k in ordem:  # a linha curta encostada num parágrafo é o fim ou o começo dele
            vizinha = linhas[k + passo]
            if k not in certas and k + passo in certas and linhas[k].tamanho >= 0.95 * corpo and not _estragada(linhas[k]) \
                    and _vao(linhas[k].caixa, vizinha.caixa) < 0.6 * corpo and abs(linhas[k].caixa.x0 - vizinha.caixa.x0) < 3 * corpo:
                certas.add(k)
    return certas


# Figuras sem legenda

def _figuras(pagina: Pagina, livres: set[int], usadas: list[Caixa], ignorar: set[str]) -> list[_Grupo]:
    folha, grupos = pagina.caixa.area, []
    com_texto = lambda c: _tem_frases([pagina.linhas[n] for n in livres if _dentro(pagina.linhas[n], c)])
    desenhos = [d for d in pagina.desenhos if d.imagem and d.marca not in ignorar and d.caixa.area < FUNDO * folha]
    de_lado = _manchas([d for d in desenhos if d.marca.startswith(TORTO)], ENTRE_LINHAS)
    imagens = _manchas([d for d in desenhos if not d.marca.startswith(TORTO)], 6) + _graficos(pagina)
    imagens = [c for c in imagens if c.area >= FIGURA_MINIMA * folha] + [c for c in de_lado if c.area >= DE_LADO_MINIMO * folha]
    for caixa in imagens:
        if any(u.cortar(caixa).area > 0.5 * caixa.area for u in [*usadas, *(g.caixa for g in grupos)]) or com_texto(caixa):
            continue
        dentro = {k for k in livres if _dentro(pagina.linhas[k], caixa)}
        livres -= dentro
        depois = [k for k, l in enumerate(pagina.linhas) if k not in dentro and l.caixa.y0 >= caixa.y0]
        grupos.append(_Grupo("figura", caixa, (min(depois) if depois else len(pagina.linhas)) - 0.5))
    for corrida in _corridas(livres, lambda k: _estragada(pagina.linhas[k])):
        livres -= set(corrida)
        caixa = _unir([pagina.linhas[k].caixa for k in corrida])
        dona = next((g for g in grupos if _vao(g.caixa, caixa) <= PERTO), None)
        if dona:
            dona.caixa = dona.caixa.unir(caixa)
            continue
        if not any(_vao(u, caixa) <= PERTO for u in usadas):  # se há figura ao lado, é rótulo dela
            grupos.append(_Grupo("figura", caixa, corrida[0]))
    return grupos


def _graficos(pagina: Pagina) -> list[Caixa]:
    """Desenho feito de muitos riscos. Fio, moldura e fundo de título têm poucos ou são finos."""
    riscos = [d for d in pagina.desenhos if not d.imagem]
    caixas = []
    for m in _manchas(riscos, 6):
        partes = sum(m.cortar(d.caixa) == d.caixa for d in riscos)
        if partes >= RISCOS_DE_GRAFICO and min(m.largura, m.altura) >= 40 and m.area < FUNDO * pagina.caixa.area:
            caixas.append(m)
    return caixas


def _tem_frases(linhas: list[Linha]) -> bool:
    """Texto corrido por cima de um desenho: é uma caixa de destaque, e o texto deve ser lido."""
    return any(len(l.texto.split()) >= 8 for l in linhas) or sum(len(l.texto.split()) >= 5 for l in linhas) > len(linhas) / 2


def _estragada(linha: Linha) -> bool:
    visiveis = [c for c in linha.texto if not c.isspace()]
    return sum(c == "\ufffd" or unicodedata.category(c) in ("Co", "Cn", "Cc") for c in visiveis) > 0.25 * len(visiveis)


def _corridas(livres: set[int], serve) -> list[list[int]]:
    """Grupos de linhas seguidas que servem."""
    corridas: list[list[int]] = []
    for k in sorted(livres):
        if not serve(k):
            continue
        if corridas and corridas[-1][-1] == k - 1:
            corridas[-1].append(k)
        else:
            corridas.append([k])
    return corridas


# Código

def _codigos(pagina: Pagina, livres: set[int], miudas: set[int]) -> list[_Grupo]:
    linhas, grupos = pagina.linhas, []
    codigo = {k for k in livres if linhas[k].fixa or PROMPT.match(linhas[k].texto) or AJUSTE.match(linhas[k].texto) or (k in miudas and SINTAXE.match(linhas[k].texto))}
    inicio = 0  # letra miúda no alto da página: o código veio da página anterior
    while inicio in miudas & livres and len(linhas[inicio].trechos) < 2:
        inicio += 1
    if inicio >= 2 and not _tem_frases(linhas[:inicio]):
        codigo |= set(range(inicio))
    for k in range(1, len(linhas)):
        if k - 1 in codigo and k in miudas & livres and linhas[k].caixa.x0 >= linhas[k - 1].caixa.x0 - 40:
            codigo.add(k)
    for corrida in _corridas(livres, lambda k: k in codigo):
        if len(corrida) == 1 and _no_meio_da_frase(linhas, corrida[0]):
            continue
        livres -= set(corrida)
        grupos.append(_Grupo("código", _unir([linhas[k].caixa for k in corrida]), corrida[0]))
    return grupos


def _no_meio_da_frase(linhas: list[Linha], k: int) -> bool:
    antes = linhas[k - 1] if k else None
    depois = linhas[k + 1] if k + 1 < len(linhas) else None
    aberta = antes is not None and not antes.fixa and antes.texto.rstrip()[-1:] not in ".!?:;" and len(antes.texto.split()) >= 4
    return aberta and (linhas[k].texto.rstrip()[-1:] == "." or (depois is not None and depois.texto[:1].islower()))


# Tabela

def _tabela(caixa: Caixa, linhas: list[int], legendas: dict[int, re.Match]) -> _Grupo:
    vizinha = next((n for n in (linhas[0] - 1, linhas[0] - 2, linhas[-1] + 1) if n in legendas and _tipo(legendas[n]) == "tabela"), None)
    return _Grupo("tabela", caixa, linhas[0], legendas[vizinha].group(2) if vizinha is not None else None, vizinha is not None)


def _grades(pagina: Pagina, livres: set[int], legendas: dict[int, re.Match], ignorar: set[str]) -> list[_Grupo]:
    """Riscos que formam pelo menos duas colunas e duas fileiras. Moldura de uma coluna é destaque, e se lê."""
    grupos = []
    riscos = [d for d in pagina.desenhos if not d.imagem and d.marca not in ignorar and min(d.caixa.largura, d.caixa.altura) <= 3]
    for caixa in _manchas(riscos, 2):
        em_pe, deitados = Counter(), Counter()  # quanto risco há em cada coluna e em cada fileira
        for risco in (d.caixa for d in riscos if caixa.cortar(d.caixa) == d.caixa):
            em_pe[round(risco.x0 / 4)] += risco.altura if risco.altura > 3 else 0
            deitados[round(risco.y0 / 4)] += risco.largura if risco.largura > 3 else 0
        # o risco atravessa boa parte da tabela; na página com moldura, a grade de dentro não atravessa
        colunas = [c for c, tamanho in em_pe.items() if tamanho >= caixa.altura / 2]
        fileiras = [f for f, tamanho in deitados.items() if tamanho >= caixa.largura / 2]
        dentro = sorted(k for k in livres if _dentro(pagina.linhas[k], caixa))
        if len(colunas) >= 3 and len(fileiras) >= 3 and dentro:
            livres -= set(dentro)
            grupos.append(_tabela(caixa, dentro, legendas))
    return grupos


def _tabelas(pagina: Pagina, livres: set[int], legendas: dict[int, re.Match]) -> list[_Grupo]:
    linhas, grupos = pagina.linhas, []
    linha_de_tabela = lambda k: len(linhas[k].trechos) >= 2 and not NUMERO.search(linhas[k].texto)
    corridas: list[list[int]] = []
    for k in sorted(livres):
        if not linha_de_tabela(k):
            continue
        anterior = corridas[-1][-1] if corridas else None
        # célula com mais de uma linha: até duas linhas estreitas entre uma fileira e outra
        entre = range(anterior + 1, k) if anterior is not None else ()
        if anterior is not None and len(entre) <= 2 and all(j in livres and linhas[j].caixa.largura < 0.4 * pagina.largura for j in entre) \
                and _alinhadas(linhas[anterior], linhas[k]):
            corridas[-1] += [*entre, k]
        else:
            corridas.append([k])
    for corrida in corridas:
        if sum(linha_de_tabela(k) for k in corrida) < 3:
            continue
        livres -= set(corrida)
        grupos.append(_tabela(_unir([linhas[k].caixa for k in corrida]), corrida, legendas))
    return grupos


def _alinhadas(a: Linha, b: Linha) -> bool:
    return any(abs(s.caixa.x0 - t.caixa.x0) < 1.5 * a.tamanho or abs(s.caixa.x1 - t.caixa.x1) < 1.5 * a.tamanho
               for s in a.trechos[1:] for t in b.trechos[1:])


# Equação

def _equacoes(pagina: Pagina, livres: set[int]) -> list[_Grupo]:
    linhas = pagina.linhas
    corpo = [l.caixa.x0 for l in linhas if len(l.texto.split()) >= 6]
    margem = min(corpo) if corpo else 0.0

    def recuada(k: int) -> bool:
        antes = linhas[k - 1].texto.rstrip()[-1:] if k else ""
        return linhas[k].caixa.x0 > margem + 0.8 * linhas[k].tamanho or antes == ":"

    def nucleo(k: int) -> bool:
        l = linhas[k]
        return recuada(k) and len(PALAVRA.findall(l.texto)) <= 1 and bool(OPERADOR.search(l.texto) or l.simbolo or NUMERO.search(l.texto))

    def pedaco(k: int) -> bool:
        return recuada(k) and len(linhas[k].texto) <= 20 and not PALAVRA.search(linhas[k].texto)

    grupos: list[_Grupo] = []
    for corrida in _corridas(livres, lambda k: nucleo(k) or pedaco(k)):
        partes: list[list[int]] = [[]]
        for k in corrida:
            if partes[-1] and linhas[k].caixa.y0 - linhas[partes[-1][-1]].caixa.y1 > 1.5 * linhas[k].tamanho:
                partes.append([])
            partes[-1].append(k)
            if NUMERO.search(linhas[k].texto):  # o número fecha a equação
                partes.append([])
        for parte in partes:
            if not any(nucleo(k) for k in parte):
                continue
            livres -= set(parte)
            numero = next((m.group(1) for k in parte if (m := NUMERO.search(linhas[k].texto))), None)
            grupos.append(_Grupo("equação", _unir([linhas[k].caixa for k in parte]), parte[0], numero))
    return grupos


# Saída

def _legendas_sozinhas(pagina: Pagina, legendas: dict[int, re.Match], grupos: list[_Grupo]) -> list[_Grupo]:
    """Legenda sem figura reconhecida: registra o espaço em volta, para nada sumir sem aviso."""
    achados = {(g.tipo, g.numero) for g in grupos if g.tem_legenda}
    novos = []
    for n, legenda in legendas.items():
        chave = (_tipo(legenda), legenda.group(2))
        if chave in achados:
            continue
        achados.add(chave)
        minha = pagina.linhas[n].caixa
        outras = [l.caixa for k, l in enumerate(pagina.linhas) if k != n]
        teto = max((c.y1 for c in outras if c.y1 <= minha.y0), default=0.0)
        chao = min((c.y0 for c in outras if c.y0 >= minha.y1), default=pagina.altura)
        acima = minha.y0 - teto >= chao - minha.y1
        y0, y1 = (teto, minha.y0) if acima else (minha.y1, chao)
        caixa = Caixa(0, y0, pagina.largura, y1) if y1 - y0 >= PERTO else pagina.caixa
        novos.append(_Grupo(chave[0], caixa, n - 0.5 if acima else n + 0.5, chave[1], True, suposta=True))
    return novos


def casar_entre_paginas(paginas: list[list[Linha | Lacuna]]) -> None:
    """Figura no fim de uma página com a legenda no alto da seguinte: fica uma lacuna só, com o número certo."""
    for itens, seguinte in zip(paginas, paginas[1:]):
        figura = itens[-1] if itens else None
        sozinha = seguinte[0] if seguinte else None
        if not (isinstance(figura, Lacuna) and figura.tipo == "figura" and not figura.tem_legenda):
            continue
        if isinstance(sozinha, Lacuna) and sozinha.tipo == "figura" and sozinha.suposta:
            figura.numero, figura.tem_legenda = sozinha.numero, True
            figura.rotulo = f"figura {figura.numero}, página {figura.pagina}"
            del seguinte[0]


def _rotular(pagina: Pagina, grupos: list[_Grupo], ficam: set[int]) -> list[Linha | Lacuna]:
    itens = [(float(k), pagina.linhas[k]) for k in ficam] + [(g.lugar, g) for g in grupos]
    vezes: Counter[str] = Counter()
    saida: list[Linha | Lacuna] = []
    for _, item in sorted(itens, key=lambda i: i[0]):
        if isinstance(item, _Grupo):
            rotulo = f"{item.tipo}{' ' + item.numero if item.numero else ''}, página {pagina.numero}"
            vezes[rotulo] += 1
            if vezes[rotulo] > 1:
                rotulo += f", nº {vezes[rotulo]}"
            item = Lacuna(rotulo, item.tipo, pagina.numero, item.caixa, item.numero, item.tem_legenda, suposta=item.suposta)
        saida.append(item)
    return saida
