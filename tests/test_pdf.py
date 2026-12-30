import struct

import pytest
from fabrica import I, R, T, criar_pdf
from tomofalante.modelo import Caixa
from tomofalante.pdf import Documento, PdfRecusado


def abrir(pasta, paginas, **mais):
    return Documento(criar_pdf(pasta / "a.pdf", paginas, **mais))


def test_linha_tem_posicao_tamanho_e_acentos(tmp_path):
    p = abrir(tmp_path, [[T(72, 100, "Capítulo de introdução", tamanho=18), T(72, 140, "ls -l /dev", fonte="Courier")]])
    a, b = p.pagina(1).linhas
    assert (a.texto, round(a.tamanho), a.fixa) == ("Capítulo de introdução", 18, False)
    assert b.fixa and a.caixa.y0 < b.caixa.y0 and round(a.caixa.x0) == 72


def test_espaco_grande_separa_trechos(tmp_path):
    p = abrir(tmp_path, [[T(72, 100, "nome"), T(300, 100, "valor")]])
    assert [t.texto for t in p.pagina(1).linhas[0].trechos] == ["nome", "valor"]


def test_ordem_e_de_cima_para_baixo_mesmo_desenhado_fora_de_ordem(tmp_path):
    p = abrir(tmp_path, [[T(72, 300, "segunda"), T(72, 100, "primeira")]])
    assert [l.texto for l in p.pagina(1).linhas] == ["primeira", "segunda"]


def test_expoente_fica_na_linha(tmp_path):
    p = abrir(tmp_path, [[T(72, 100, "x"), T(78, 96, "2", tamanho=7), T(86, 100, "+ 1")]])
    assert [l.texto for l in p.pagina(1).linhas] == ["x2 + 1"]


def test_fonte_de_simbolos(tmp_path):
    p = abrir(tmp_path, [[T(72, 100, "α", fonte="Symbol"), T(72, 130, "texto")]])
    assert [l.simbolo for l in p.pagina(1).linhas] == [True, False]


def test_conta_so_a_imagem_desenhada(tmp_path):
    p = abrir(tmp_path, [[I(0, 0, 595, 842, "red")], [I(0, 0, 595, 842, "blue")]])
    assert [len(p.pagina(n).desenhos) for n in (1, 2)] == [1, 1]


def test_desenho_tem_lugar_e_marca(tmp_path):
    p = abrir(tmp_path, [[I(50, 60, 100, 80), R(200, 300, 50, 40)], [I(50, 60, 100, 80)]])
    img, ret = p.pagina(1).desenhos
    assert (img.imagem, ret.imagem) == (True, False)
    assert [round(v) for v in (img.caixa.x0, img.caixa.y0, img.caixa.x1, img.caixa.y1)] == [50, 60, 150, 140]
    assert p.pagina(2).desenhos[0].marca == img.marca


def test_sumario_em_arvore(tmp_path):
    p = abrir(tmp_path, [[T(72, 100, "a")], [T(72, 100, "b")]], sumario=[(0, "Parte 1", 1), (1, "Capítulo 1", 2), (0, "Fim", 2)])
    s = p.sumario()
    assert [(i.titulo, i.pagina, len(i.filhos)) for i in s] == [("Parte 1", 1, 1), ("Fim", 2, 0)]
    assert s[0].filhos[0].pagina == 2 and p.total == 2


def test_imagem_da_pagina_e_do_recorte(tmp_path):
    p = abrir(tmp_path, [[T(72, 100, "a")]])
    tamanho = lambda png: struct.unpack(">II", png[16:24])
    assert tamanho(p.imagem(1, dpi=72)) == (595, 842)
    assert tamanho(p.imagem(1, dpi=144, recorte=Caixa(50, 60, 150, 100))) == (200, 80)
    assert p.imagem(1).startswith(b"\x89PNG")


def test_senha_e_arquivo_invalido_sao_recusados(tmp_path):
    criar_pdf(tmp_path / "s.pdf", [[T(72, 100, "x")]], senha="abc")
    (tmp_path / "n.pdf").write_text("não sou um PDF")
    with pytest.raises(PdfRecusado, match="senha"):
        Documento(tmp_path / "s.pdf")
    with pytest.raises(PdfRecusado, match="não é um PDF"):
        Documento(tmp_path / "n.pdf")
    with pytest.raises(PdfRecusado, match="não encontrei"):
        Documento(tmp_path / "x.pdf")


def test_espaco_apertado_na_troca_de_fonte(tmp_path):
    # "OK" termina em 87,9; a palavra seguinte começa 2,1 pontos depois, sem espaço escrito
    p = abrir(tmp_path, [[T(72, 100, "OK"), T(90, 100, "para", fonte="Helvetica-Oblique")]])
    assert p.pagina(1).linhas[0].texto == "OK para"
