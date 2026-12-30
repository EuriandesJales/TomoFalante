import pytest
from tomofalante.exame import classificar, parece_portugues
from tomofalante.modelo import Caixa, Desenho, Linha, Pagina, TipoPagina


def pagina_com(textos, desenhos=()):
    linhas = [Linha(t, Caixa(72, 50 + n, 500, 60 + n), 10) for n, t in enumerate(textos)]
    return Pagina(1, 600, 800, linhas, list(desenhos))


FOTO = Desenho(Caixa(0, 0, 600, 800), True, "a")


@pytest.mark.parametrize("textos,desenhos,tipo", [
    (["Uma frase comum com texto suficiente para ser lida."], [], TipoPagina.TEXTO),
    (["12"], [FOTO], TipoPagina.ESCANEADA),
    ([], [Desenho(Caixa(100, 100, 300, 300), True, "a")], TipoPagina.ILUSTRACAO),
    (["12"], [], TipoPagina.VAZIA),
    ([], [Desenho(Caixa(10, 10, 20, 20), True, "a")], TipoPagina.VAZIA),
    (["\ue001\ue002\ue003 \ue004\ue005 abc def ghi"] * 10, [], TipoPagina.QUEBRADA),
    (["Rfzt gdxt mnpq sdfg hjkl zxcv bnmq wrtp"] * 10, [], TipoPagina.QUEBRADA),
    (["Uma frase comum com texto suficiente para ser lida."], [FOTO], TipoPagina.TEXTO),
])
def test_tipos(textos, desenhos, tipo):
    assert classificar(pagina_com(textos, desenhos)) is tipo


def test_foto_em_tiras_tambem_e_escaneada():
    tiras = [Desenho(Caixa(0, y, 600, y + 100), True, str(y)) for y in range(0, 800, 100)]
    assert classificar(pagina_com([], tiras)) is TipoPagina.ESCANEADA


def test_pagina_de_comandos_nao_e_quebrada():
    assert classificar(pagina_com(["ls -l /etc/passwd", "chmod 755 script.sh"] * 30)) is TipoPagina.TEXTO


def test_idioma():
    assert parece_portugues("O sistema de arquivos é a parte que organiza os dados em um disco para o uso. " * 5)
    assert not parece_portugues("The file system is the part that organizes data on a disk for later use. " * 5)


def test_figura_com_fonte_estragada_nao_condena_a_pagina():
    frases = ["O texto da página é bom e pode ser lido em voz alta sem problema."] * 5
    assert classificar(pagina_com(frases + ["\ue001\ue002\ue003\ue004\ue005\ue006 PLVVRU KDYH"] * 12)) is TipoPagina.TEXTO


def test_siglas_repetidas_e_hexadecimal_nao_sao_texto_quebrado():
    assert classificar(pagina_com(["canal 1 2412 MHz 20 dBm"] * 40)) is TipoPagina.TEXTO
    assert classificar(pagina_com(["bcb fcd dfb ffc bff cdd bbd ccf dcb"] * 10)) is TipoPagina.TEXTO
