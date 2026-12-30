"""Deixa o texto pronto para ser ouvido: margens, colunas, notas e parágrafos."""
from collections import Counter

from .modelo import Pagina


def tamanho_do_corpo(paginas: list[Pagina]) -> float:
    """O tamanho de letra mais usado no livro."""
    tamanhos: Counter[float] = Counter()
    for pagina in paginas:
        for linha in pagina.linhas:
            tamanhos[round(linha.tamanho * 2) / 2] += len(linha.texto)
    return tamanhos.most_common(1)[0][0] if tamanhos else 10.0
