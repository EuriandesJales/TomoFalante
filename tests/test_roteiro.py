from tomofalante.capitulos import Capitulo
from tomofalante.lacunas import Lacuna
from tomofalante.modelo import Caixa, Desenho, Linha, Pagina, Trecho
from tomofalante.roteiro import conferir_lacunas, dividir, montar, preparar, texto_falado

C0 = Caixa(0, 0, 1, 1)
LAC = {l.rotulo: l for l in [
    Lacuna("equação 8.4, página 206", "equação", 206, C0, "8.4"), Lacuna("código, página 207", "código", 207, C0),
    Lacuna("equação, página 2", "equação", 2, C0), Lacuna("equação, página 2, nº 2", "equação", 2, C0),
    Lacuna("figura 5.23, página 100", "figura", 100, C0, "5.23", True), Lacuna("figura, página 3", "figura", 3, C0),
    Lacuna("tabela, página 3", "tabela", 3, C0), Lacuna("página 37", "página", 37, C0)]}


def test_falas_das_lacunas():
    r = "Título\n\nAntes:\n\n[FALTA equação 8.4, página 206]\n\nDepois.\n\n[FALTA código, página 207]"
    assert texto_falado(r, LAC) == "Título\nAntes:\nExpressão matemática 8.4.\nDepois.\nBloco de código."


def test_equacoes_seguidas_tem_um_aviso():
    r = "T\n\n[FALTA equação, página 2]\n\n[FALTA equação, página 2, nº 2]"
    assert texto_falado(r, LAC) == "T\nExpressões matemáticas."


def test_uma_equacao_sem_numero():
    assert texto_falado("[FALTA equação, página 2]\n\nTexto.", LAC) == "Expressão matemática.\nTexto."


def test_legenda_substitui_o_aviso():
    r = "T\n\n[FALTA figura 5.23, página 100]\n\nFigura 5.23 – AP envia OK."
    assert texto_falado(r, LAC) == "T\nFigura 5.23 – AP envia OK."


def test_sem_legenda_e_pagina_ilegivel():
    r = "[FALTA figura, página 3]\n[FALTA tabela, página 3]\n[FALTA página 37]"
    assert texto_falado(r, LAC) == "Imagem.\nTabela.\nPágina 37, ilegível."


def test_lacuna_trocada_por_texto_fica_resolvida():
    lacunas = [Lacuna("equação 8.4, página 206", "equação", 206, C0), Lacuna("código, página 207", "código", 207, C0)]
    conferir_lacunas("T\n\na elevado a fi de n.\n\n[FALTA código, página 207]", lacunas)
    assert [l.resolvida for l in lacunas] == [True, False]


def linha(texto, y, x=72.0, tam=10.0, **mais):
    caixa = Caixa(x, y, x + 5 * len(texto), y + tam)
    return Linha(texto, caixa, tam, trechos=(Trecho(texto, caixa),), **mais)


def pagina(numero, *linhas, desenhos=()):
    return Pagina(numero, 595, 842, [linha(t, 100 + 12 * n) if isinstance(t, str) else t for n, t in enumerate(linhas)], list(desenhos))


def fazer(lista, *paginas, antigas=None):
    """Um (roteiro, lacunas) por capítulo da lista."""
    lista = lista if isinstance(lista, list) else [lista]
    pedacos = dividir(lista, preparar(list(paginas), 10, set()))
    return [montar(c, p, antigas or {}) for c, p in zip(lista, pedacos)]


def test_capitulo_tem_parte_titulo_e_texto_sem_repetir_o_titulo():
    (r, _), = fazer(Capitulo(1, "Capítulo 02 Técnicas clássicas", "PARTE 1: CIFRAS"),
                 pagina(1, linha("Técnicas clássicas", 60, tam=20), "A encriptação simétrica é uma forma de criptossistema."))
    assert r == "PARTE 1: CIFRAS\n\nCapítulo 02 Técnicas clássicas\n\nA encriptação simétrica é uma forma de criptossistema.\n"


def test_dois_capitulos_na_mesma_pagina():
    p1 = pagina(1, "O primeiro capítulo começa nesta página e continua.")
    p2 = pagina(2, "Este ainda é o texto do primeiro capítulo aqui.", linha("Segundo", 200, tam=16), linha("Agora é o texto do segundo capítulo do livro.", 230))
    um, dois = Capitulo(1, "Primeiro"), Capitulo(2, "Segundo")
    (r1, _), (r2, _) = fazer([um, dois], p1, p2)
    assert "ainda é o texto" in r1 and "Agora" not in r1
    assert "Agora" in r2 and "ainda" not in r2 and r2.count("Segundo") == 1


def test_titulo_nao_achado_a_pagina_e_do_capitulo_que_comeca_nela():
    ps = pagina(1, "Texto do primeiro capítulo que ocupa esta página."), pagina(2, "Texto que já é do segundo capítulo deste livro.")
    (r1, _), (r2, _) = fazer([Capitulo(1, "Um"), Capitulo(2, "Outro nome")], *ps)
    assert "segundo" not in r1 and "segundo" in r2


def test_dois_capitulos_comecam_na_mesma_pagina_sem_titulo_achado():
    p = pagina(1, "Texto que ninguém sabe de qual dos dois capítulos é.")
    (r1, _), (r2, _) = fazer([Capitulo(1, "Alfa"), Capitulo(1, "Beta")], p)
    assert ("ninguém" in r1, "ninguém" in r2) == (True, False)


def test_capitulo_so_com_figuras():
    foto = Desenho(Caixa(100, 100, 300, 300), True, "a")
    (r, lacunas), = fazer(Capitulo(1, "Galeria"), pagina(1, desenhos=[foto]))
    assert texto_falado(r, {l.rotulo: l for l in lacunas}) == "Galeria\nImagem."


def test_figura_no_meio_da_frase_vai_para_depois_dela():
    foto = Desenho(Caixa(100, 500, 400, 700), True, "a")
    p1 = pagina(1, "Esta frase começa antes da figura e só", linha("Figura 1.1 – Um AP.", 710, tam=9), desenhos=[foto])
    p2 = pagina(2, "termina na página seguinte do livro. Fim.")
    (r, _), = fazer(Capitulo(1, "Um"), p1, p2)
    assert r.split("\n\n")[1:] == ["Esta frase começa antes da figura e só termina na página seguinte do livro. Fim.",
                                   "[FALTA figura 1.1, página 1]", "Figura 1.1 – Um AP.\n"]


def test_notas_vao_para_o_fim():
    p1 = pagina(1, "O conjunto tem uma permutação6 de", linha("6 Lembre-se do capítulo dois.", 760, tam=8))
    (r, _), = fazer(Capitulo(1, "Um"), p1, pagina(2, "todos os elementos do conjunto original."))
    assert r.split("\n\n")[1:] == ["O conjunto tem uma permutação6 de todos os elementos do conjunto original.", "Notas.", "6 Lembre-se do capítulo dois.\n"]


def test_descricao_sobrevive_ao_roteiro_refeito():
    foto = Desenho(Caixa(100, 100, 300, 300), True, "a")
    antigas = {"figura, página 1": Lacuna("figura, página 1", "figura", 1, C0, descricao="Dois blocos ligados.", origem="pessoa")}
    (r, lacunas), = fazer(Capitulo(1, "Galeria"), pagina(1, desenhos=[foto]), antigas=antigas)
    assert "Dois blocos ligados." in r and "[FALTA" not in r
    assert (lacunas[0].origem, lacunas[0].resolvida) == ("pessoa", True)


def test_nada_se_perde_nem_se_repete_na_divisao():
    ps = [pagina(n, f"Frase número {n} do livro que precisa aparecer uma vez.") for n in range(1, 7)]
    feitos = fazer([Capitulo(1, "A"), Capitulo(3, "B"), Capitulo(3, "C"), Capitulo(6, "D")], *ps)
    tudo = "".join(r for r, _ in feitos)
    assert [tudo.count(f"número {n} do") for n in range(1, 7)] == [1] * 6


def test_numero_do_capitulo_acima_do_titulo_nao_vai_para_o_anterior():
    ps = pagina(1, "Texto do primeiro capítulo que ocupa esta página."), pagina(2, linha("8", 60, tam=30), linha("Teoria dos números", 100, tam=20), linha("Aqui começa o texto do capítulo oito do livro.", 140))
    (r1, _), (r2, _) = fazer([Capitulo(1, "Um"), Capitulo(2, "Capítulo 08 Teoria dos números")], *ps)
    assert r1.rstrip().endswith("página.")
    assert r2 == "Capítulo 08 Teoria dos números\n\nAqui começa o texto do capítulo oito do livro.\n"
