"""Tipos usados por todas as partes. Medidas em pontos, com origem no alto à esquerda da página."""
from dataclasses import dataclass, field
from enum import Enum


TORTO = "torto"  # começo da marca de um desenho que é, na verdade, letra escrita de lado


class TipoPagina(Enum):
    TEXTO = "com texto"
    ESCANEADA = "escaneada"
    QUEBRADA = "texto quebrado"
    ILUSTRACAO = "só ilustração"
    VAZIA = "vazia"
    ILEGIVEL = "ilegível"


@dataclass(frozen=True)
class Caixa:
    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def largura(self) -> float:
        return self.x1 - self.x0

    @property
    def altura(self) -> float:
        return self.y1 - self.y0

    @property
    def area(self) -> float:
        return max(0.0, self.largura) * max(0.0, self.altura)

    def unir(self, outra: "Caixa") -> "Caixa":
        return Caixa(min(self.x0, outra.x0), min(self.y0, outra.y0), max(self.x1, outra.x1), max(self.y1, outra.y1))

    def cortar(self, outra: "Caixa") -> "Caixa":
        """A parte em comum. Sem parte em comum, a área é zero."""
        return Caixa(max(self.x0, outra.x0), max(self.y0, outra.y0), min(self.x1, outra.x1), min(self.y1, outra.y1))


@dataclass(frozen=True)
class Trecho:
    """Parte de uma linha separada das outras por um espaço grande, como a célula de uma tabela."""
    texto: str
    caixa: Caixa


@dataclass(frozen=True)
class Linha:
    texto: str
    caixa: Caixa
    tamanho: float
    fixa: bool = False     # a maioria das letras é de largura fixa, como em código
    simbolo: bool = False  # tem letra de fonte de símbolos, como em equação
    trechos: tuple[Trecho, ...] = ()


@dataclass(frozen=True)
class Desenho:
    caixa: Caixa
    imagem: bool  # False: desenho vetorial, como um retângulo
    marca: str    # marca igual quer dizer a mesma imagem


@dataclass
class Pagina:
    numero: int
    largura: float
    altura: float
    linhas: list[Linha] = field(default_factory=list)
    desenhos: list[Desenho] = field(default_factory=list)
    tipo: TipoPagina = TipoPagina.TEXTO
    confianca: float | None = None  # do OCR, de 0 a 100
    falta_ler: bool = False          # o OCR deixou quase tudo de fora: figura ou foto ruim

    @property
    def caixa(self) -> Caixa:
        return Caixa(0, 0, self.largura, self.altura)


@dataclass(frozen=True)
class ItemSumario:
    titulo: str
    pagina: int | None
    filhos: tuple["ItemSumario", ...] = ()
