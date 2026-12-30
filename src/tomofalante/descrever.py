"""A fila de lacunas abertas e a interface de quem descreve: hoje uma pessoa, na etapa 2 uma IA."""
import re
from dataclasses import dataclass
from enum import Enum, auto
from typing import Protocol

from .capitulos import Capitulo
from .lacunas import Lacuna
from .livro import Pasta, nomear
from .modelo import Caixa
from .ocr import LADO_MAIOR
from .pdf import Documento, PaginaDanificada
from .roteiro import FALTA, conferir_lacunas

FOLGA = 6   # pontos em volta do recorte
DPI = 200


class Acao(Enum):
    DESCREVER = auto()
    PULAR = auto()
    DISPENSAR = auto()
    SAIR = auto()


@dataclass(frozen=True)
class Resposta:
    acao: Acao
    texto: str = ""


@dataclass(frozen=True)
class Pedido:
    lacuna: Lacuna
    imagem: bytes | None  # PNG; None se a página está danificada
    capitulo: str
    antes: str     # o parágrafo anterior, para dar contexto
    legenda: str | None
    posicao: int
    total: int


class Descritor(Protocol):
    origem: str  # "pessoa" ou "ia"

    def descrever(self, pedido: Pedido) -> Resposta: ...


def percorrer(pasta: Pasta, doc: Documento, descritor: Descritor) -> set[int]:
    """Pergunta por cada lacuna aberta e grava a cada resposta. Devolve os capítulos alterados."""
    lacunas, fila, mudou = pasta.lacunas(), [], set()
    for n, (nome, cap) in enumerate(nomear([Capitulo(**c) for c in pasta.estado["lista"]]), 1):
        conferir_lacunas(pasta.texto(nome), lacunas.get(nome, []))
        fila += [(n, nome, cap, l) for l in lacunas.get(nome, []) if _aberta(l, descritor)]
    for posicao, (n, nome, cap, lacuna) in enumerate(fila, 1):
        roteiro = pasta.texto(nome)
        if f"[FALTA {lacuna.rotulo}]" not in map(str.strip, roteiro.splitlines()):
            continue  # a pessoa mexeu no arquivo enquanto descrevia outra
        antes, legenda = _em_volta(roteiro, lacuna)
        pedido = Pedido(lacuna, _recorte(doc, lacuna), cap.titulo, antes, legenda, posicao, len(fila))
        resposta = descritor.descrever(pedido)
        while resposta.acao is Acao.DESCREVER and not _serve(resposta.texto):
            resposta = descritor.descrever(pedido)
        if resposta.acao is Acao.SAIR:
            break
        if resposta.acao is Acao.DESCREVER:
            lacuna.descricao, lacuna.origem, lacuna.resolvida = " ".join(resposta.texto.split()), descritor.origem, True
            _trocar(pasta, nome, lacuna)
            mudou.add(n)
        elif resposta.acao is Acao.DISPENSAR:
            lacuna.dispensada = True
        pasta.gravar_lacunas(lacunas)
    return mudou


def _aberta(lacuna: Lacuna, descritor: Descritor) -> bool:
    de_pessoa = lacuna.origem == "pessoa" and descritor.origem != "pessoa"
    return not (lacuna.resolvida or lacuna.dispensada or de_pessoa)


def _serve(texto: str) -> bool:
    return bool(texto.strip()) and not texto.strip().startswith("[FALTA")


def _recorte(doc: Documento, lacuna: Lacuna) -> bytes | None:
    c = Caixa(0, 0, 1e6, 1e6) if lacuna.suposta else lacuna.caixa  # sem saber onde está, mostra a página toda
    dpi = DPI if lacuna.suposta else min(DPI, int(LADO_MAIOR * 72 / max(c.largura, c.altura, 1)))
    try:
        return doc.imagem(lacuna.pagina, dpi, Caixa(c.x0 - FOLGA, c.y0 - FOLGA, c.x1 + FOLGA, c.y1 + FOLGA))
    except PaginaDanificada:
        return None


def _em_volta(roteiro: str, lacuna: Lacuna) -> tuple[str, str | None]:
    """O parágrafo que vem antes e a legenda, que pode estar logo acima ou logo abaixo."""
    linhas = [l for l in map(str.strip, roteiro.splitlines()) if l]
    lugar = linhas.index(f"[FALTA {lacuna.rotulo}]")
    legenda = None
    if lacuna.tem_legenda and lacuna.numero:
        titulo = re.compile(rf"\w+ {re.escape(lacuna.numero)}\b")
        legenda = next((l for l in linhas[lugar + 1:lugar + 3] + linhas[max(0, lugar - 2):lugar] if titulo.match(l)), None)
    antes = next((l for l in reversed(linhas[:lugar]) if l != legenda and not FALTA.fullmatch(l)), "")
    return antes, legenda


def _trocar(pasta: Pasta, nome: str, lacuna: Lacuna) -> None:
    editado = pasta.editado(nome)
    marca = pasta.estado["roteiros"].get(nome)
    linhas = [lacuna.descricao if l.strip() == f"[FALTA {lacuna.rotulo}]" else l for l in pasta.texto(nome).split("\n")]
    pasta.gravar_roteiro(nome, "\n".join(linhas))
    if editado:  # o que a pessoa mudou no arquivo continua protegido
        pasta.estado["roteiros"][nome] = marca
    pasta.salvar()
