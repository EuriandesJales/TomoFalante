"""Decide o que fazer com cada página: ler o texto dela, mandar para o OCR ou pular."""
import re
import unicodedata
from collections import Counter

from .limpeza import REPETE, molde
from .modelo import Pagina, TipoPagina

POUCO_TEXTO = 25          # letras
FOTO = 0.70               # parte da página coberta por imagem
ILUSTRACAO = 0.03
INVALIDOS = 0.10
SEM_VOGAL = 0.30
DISTINTAS_MINIMAS = 8
FRASES = 0.08             # palavras comuns que provam que há frases na página
PALAVRAS_MINIMAS = 40     # com menos que isso, não dá para julgar pelas vogais
PORTUGUES = 0.12
COMUNS = frozenset("de a o que e do da em um para com não uma os no se na por mais as dos como mas ao das à seu sua ou é".split())
VOGAIS = frozenset("aeiouy")


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if not unicodedata.combining(c))


def _quebrada(texto: str) -> bool:
    palavras = re.findall(r"[^\W\d_]+", texto.lower())
    if sum(p in COMUNS for p in palavras) >= FRASES * max(1, len(palavras)):
        return False  # tem frases em português: o estrago é só em algum rótulo de figura
    visiveis = [c for c in texto if not c.isspace()]
    ruins = sum(c == "\ufffd" or unicodedata.category(c) in ("Co", "Cn", "Cc") for c in visiveis)
    if ruins > INVALIDOS * len(visiveis):
        return True
    if len(palavras) < PALAVRAS_MINIMAS:
        return False
    distintas = {p for p in map(_sem_acento, palavras) if len(p) >= 3 and not set(p) <= set("abcdef")}
    sem_vogal = sum(not VOGAIS & set(p) for p in distintas)
    return len(distintas) >= DISTINTAS_MINIMAS and sem_vogal > SEM_VOGAL * len(distintas)


def classificar(pagina: Pagina) -> TipoPagina:
    texto = "\n".join(l.texto for l in pagina.linhas)
    if sum(c.isalpha() or unicodedata.category(c) == "Co" for c in texto) < POUCO_TEXTO:
        folha = pagina.caixa.area
        if sum(d.caixa.area for d in pagina.desenhos if d.imagem) >= FOTO * folha:
            return TipoPagina.ESCANEADA
        if sum(d.caixa.area for d in pagina.desenhos) >= ILUSTRACAO * folha:
            return TipoPagina.ILUSTRACAO
        return TipoPagina.VAZIA
    return TipoPagina.QUEBRADA if _quebrada(texto) else TipoPagina.TEXTO


def parece_portugues(texto: str) -> bool:
    palavras = re.findall(r"[^\W\d_]+", texto.lower())
    return bool(palavras) and sum(p in COMUNS for p in palavras) >= PORTUGUES * len(palavras)


def achar_carimbos(paginas: list[Pagina]) -> set[int]:
    """Linhas repetidas por cima da foto da página, como "Licenciado para Fulano": não são o texto do livro."""
    cobertas = [p for p in paginas if sum(d.caixa.area for d in p.desenhos if d.imagem) >= FOTO * p.caixa.area]
    vezes = Counter(m for p in cobertas for m in {molde(l) for l in p.linhas})
    return {id(l) for p in cobertas for l in p.linhas if vezes[molde(l)] >= REPETE}
