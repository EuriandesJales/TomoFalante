import pytest
from tomofalante.capitulos import Capitulo, ListaInvalida, do_sumario, do_texto, gravar, ler
from tomofalante.modelo import Caixa, Linha, Pagina
from tomofalante.modelo import ItemSumario as I

LISTA = [Capitulo(1, "Abertura", incluir=False), Capitulo(24, "Capítulo 01 Introdução"),
         Capitulo(39, "Capítulo 02 Técnicas", "PARTE 1: CIFRAS"), Capitulo(64, "Um | dois")]


def test_capitulos_dentro_de_partes():
    s = (I("Capítulo 01 Introdução", 24, (I("1.1 CONCEITOS", 25),)),
         I("PARTE 1: CIFRAS", 39, (I("Capítulo 02 Técnicas", 39), I("Capítulo 03 Blocos", 64))),
         I("Índice remissivo", 560))
    r = do_sumario(s)
    assert [(c.pagina, c.titulo, c.parte, c.incluir) for c in r] == [
        (1, "Abertura", None, False), (24, "Capítulo 01 Introdução", None, True),
        (39, "Capítulo 02 Técnicas", "PARTE 1: CIFRAS", True), (64, "Capítulo 03 Blocos", None, True),
        (560, "Índice remissivo", None, False)]


def test_sem_destino_e_fora_de_ordem():
    r = do_sumario((I("Capítulo 2", 30), I("Capítulo 1", 1), I("Capítulo 3", None)))
    assert [c.titulo for c in r] == ["Capítulo 1", "Capítulo 2"]


def test_um_so_item_no_topo_desce_para_os_filhos():
    r = do_sumario((I("Meu livro", 1, (I("Começo", 1), I("Meio", 9))),))
    assert [c.titulo for c in r] == ["Começo", "Meio"]


def test_sumario_vazio():
    assert do_sumario(()) == [] and do_texto([Pagina(1, 600, 800)]) == []


def test_desmarca_o_que_nao_e_capitulo():
    nomes = ["Capa", "Folha de rosto", "Sumário", "Índice", "Table of Contents", "Créditos", "Referências", "Bibliografia"]
    assert not any(c.incluir for c in do_sumario(tuple(I(n, 1) for n in nomes)))
    assert all(c.incluir for c in do_sumario((I("Capacitores", 1), I("Indiciados", 2))))


def pagina(numero, *linhas):
    return Pagina(numero, 600, 800, [Linha(t, Caixa(72, y, 400, y + tam), tam) for y, tam, t in linhas])


CORPO = [(300 + n * 15, 10, "Uma linha comum do corpo do texto deste livro de teste.") for n in range(20)]


def test_acha_titulos_no_texto_e_ignora_o_sumario_impresso():
    ps = [pagina(1, (50, 20, "Sumário"), (100, 14, "Capítulo 1 Redes 3"), (120, 14, "Capítulo 2 Discos 9"), (140, 14, "Capítulo 3 Fim 12")),
          pagina(2, *CORPO), pagina(3, (60, 14, "Capítulo 1"), (80, 14, "Redes"), *CORPO),
          pagina(4, (200, 10, "Capítulo 2 é citado aqui em letra comum."), *CORPO), pagina(5, (60, 14, "CAPÍTULO 2"), *CORPO)]
    assert [(c.pagina, c.titulo) for c in do_texto(ps)] == [(1, "Abertura"), (3, "Capítulo 1 Redes"), (5, "CAPÍTULO 2")]


def test_letra_bem_maior_no_alto_da_pagina_e_titulo():
    ps = [pagina(1, (60, 18, "Introdução"), *CORPO), pagina(2, (600, 18, "Grande, mas embaixo"), *CORPO), pagina(3, (60, 18, "Direitos do titular"), *CORPO)]
    assert [c.titulo for c in do_texto(ps)] == ["Introdução", "Direitos do titular"]


def test_lista_vai_e_volta(tmp_path):
    gravar(LISTA, tmp_path / "c.txt")
    assert ler(tmp_path / "c.txt", total=600) == LISTA[:3] + [Capitulo(64, "Um / dois")]


def test_lista_ordena_e_aceita_comentario(tmp_path):
    (tmp_path / "c.txt").write_text("# comentário\n\n[x] 9 | Dois\n[ ] 1 | Um\n")
    assert ler(tmp_path / "c.txt", total=10) == [Capitulo(1, "Um", incluir=False), Capitulo(9, "Dois")]


@pytest.mark.parametrize("linha", ["[x] 900 | Longe", "[x] 0 | Zero", "[x] abc | Nada", "capítulo solto", "[x] 3 | "])
def test_lista_errada_diz_a_linha(tmp_path, linha):
    (tmp_path / "c.txt").write_text("[x] 1 | Um\n" + linha)
    with pytest.raises(ListaInvalida, match="linha 2"):
        ler(tmp_path / "c.txt", total=600)


def test_lista_sem_nenhum_marcado(tmp_path):
    (tmp_path / "c.txt").write_text("[ ] 1 | Um\n")
    with pytest.raises(ListaInvalida, match="nenhum capítulo"):
        ler(tmp_path / "c.txt", total=600)


def test_capitulo_com_apendice_dentro_continua_inteiro():
    r = do_sumario((I("Capítulo 4 Números", 83, (I("4.1 DIVISÃO", 84), I("APÊNDICE 4A MOD", 118))), I("Capítulo 5 AES", 120)))
    assert [c.titulo for c in r if c.incluir] == ["Capítulo 4 Números", "Capítulo 5 AES"]


def test_com_capitulos_numerados_os_outros_titulos_grandes_nao_contam():
    ps = [pagina(1, (60, 14, "Tópico 101: Sistema"), *CORPO), pagina(2, (60, 18, "- Exercícios"), *CORPO), pagina(3, (60, 14, "ES mem Tópico 102: Pacotes"), *CORPO),
          pagina(4, (60, 14, "Tópico 103: Comandos"), *CORPO), pagina(5, (60, 18, "Apêndices"), *CORPO)]
    assert [c.titulo for c in do_texto(ps)] == ["Tópico 101: Sistema", "Tópico 102: Pacotes", "Tópico 103: Comandos"]
