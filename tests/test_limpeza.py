from tomofalante.limpeza import juntar, ordenar_colunas, para_ouvir, separar_notas, tamanho_do_corpo, tirar_margens
from tomofalante.modelo import Caixa, Linha, Pagina, Trecho


def linha(texto, y, x=72.0, x1=520.0, tam=10.0):
    caixa = Caixa(x, y, x1, y + tam)
    return Linha(texto, caixa, tam, trechos=(Trecho(texto, caixa),))


def linhas(*textos, inicio=100.0, passo=12.0):
    return [linha(t, inicio + n * passo) for n, t in enumerate(textos)]


def pagina(numero, itens):
    return Pagina(numero, 595, 842, [linha(t, y, tam=8 if y < 50 or y > 800 else 10) for y, t in itens])


def textos(p):
    return [l.texto for l in p.linhas]


def test_margens_somem_e_corpo_fica():
    ps = [pagina(n, [(20, f"Capítulo 8 / Teoria {n}"), (400, "Texto do corpo."), (820, str(n))]) for n in range(1, 6)]
    tirar_margens(ps)
    assert all(textos(p) == ["Texto do corpo."] for p in ps)


def test_frase_unica_no_alto_da_pagina_fica():
    ps = [pagina(n, [(20, f"frase diferente {'abcde'[n]}"), (400, "Igual em todas.")]) for n in range(5)]
    tirar_margens(ps)
    assert textos(ps[2]) == ["frase diferente c", "Igual em todas."]


def test_palavra_cortada_e_paragrafo():
    assert juntar(linhas("o teorema de Fermat preva-", "lece. Porém, vale para", "qualquer inteiro.")) == [
        "o teorema de Fermat prevalece. Porém, vale para qualquer inteiro."]


def test_paragrafos_por_recuo_espaco_tamanho_e_lista():
    recuo = [linha("Primeiro parágrafo que termina.", 100), linha("Segundo começa recuado", 112, x=90), linha("e continua.", 124)]
    assert juntar(recuo) == ["Primeiro parágrafo que termina.", "Segundo começa recuado e continua."]
    espaco = linhas("Um texto", "de duas linhas.") + linhas("Outro texto", "separado.", inicio=130)
    assert juntar(espaco) == ["Um texto de duas linhas.", "Outro texto separado."]
    assert juntar([linha("Um título", 100, tam=16), linha("Texto normal.", 120)]) == ["Um título", "Texto normal."]
    lista = [linha("• primeiro item que", 100), linha("continua aqui;", 112, x=84), linha("• segundo item.", 124)]
    assert juntar(lista) == ["• primeiro item que continua aqui;", "• segundo item."]


def test_frase_atravessa_a_pagina():
    assert juntar([linha("esta frase não", 780), linha("acabou ainda.", 60)]) == ["esta frase não acabou ainda."]
    assert juntar([linha("Esta acabou.", 780), linha("Outra começa.", 60)]) == ["Esta acabou.", "Outra começa."]


def duas_colunas(esquerda, direita, extras=()):
    ls = []
    for x0, x1, coluna in ((50, 280, esquerda), (310, 540, direita)):
        ls += [linha(t, 200 + 12 * n, x0, x1) for n, t in enumerate(coluna)]
    return Pagina(1, 595, 842, sorted([*ls, *extras], key=lambda l: l.caixa.y0))


def test_coluna_esquerda_antes_da_direita():
    p = duas_colunas(["e1", "e2", "e3", "e4", "e5"], ["d1", "d2", "d3", "d4", "d5"], [linha("título", 100, 50, 540)])
    ordenar_colunas(p)
    assert " ".join(textos(p)) == "título e1 e2 e3 e4 e5 d1 d2 d3 d4 d5"


def test_colunas_na_mesma_altura_chegam_como_uma_linha_so():
    ls = []
    for n in range(6):
        e, d = Caixa(50, 200 + 12 * n, 280, 210 + 12 * n), Caixa(310, 200 + 12 * n, 540, 210 + 12 * n)
        ls.append(Linha(f"e{n} d{n}", e.unir(d), 10, trechos=(Trecho(f"e{n}", e), Trecho(f"d{n}", d))))
    p = Pagina(1, 595, 842, ls)
    ordenar_colunas(p)
    assert " ".join(textos(p)) == "e0 e1 e2 e3 e4 e5 d0 d1 d2 d3 d4 d5"


def test_tabela_estreita_nao_vira_coluna():
    ls = []
    for n in range(8):
        a, b = Caixa(200, 200 + 12 * n, 230, 210 + 12 * n), Caixa(330, 200 + 12 * n, 360, 210 + 12 * n)
        ls.append(Linha(f"{n} x", a.unir(b), 10, trechos=(Trecho(f"{n}", a), Trecho("x", b))))
    p = Pagina(1, 595, 842, ls)
    ordenar_colunas(p)
    assert len(p.linhas) == 8


def test_nota_de_rodape_sai_do_meio_da_frase():
    p1 = Pagina(1, 595, 842, [linha("o conjunto é uma permutação6 de", 700), linha("6 Lembre-se do que é uma", 760, tam=8), linha("permutação.", 770, tam=8)])
    notas = separar_notas(p1, 10)
    assert [l.texto for l in notas] == ["6 Lembre-se do que é uma", "permutação."]
    assert juntar([*p1.linhas, linha("todos os elementos.", 60)]) == ["o conjunto é uma permutação6 de todos os elementos."]


def test_letra_pequena_que_nao_e_nota_fica():
    p = Pagina(1, 595, 842, [linha("Texto.", 700), linha("Fonte: elaborada pelo autor.", 760, tam=8)])
    assert separar_notas(p, 10) == [] and len(p.linhas) == 2


def test_tamanho_do_corpo_e_o_mais_usado():
    assert tamanho_do_corpo([Pagina(1, 595, 842, [linha("Título", 50, tam=20), linha("Um texto bem mais longo.", 100)])]) == 10


def test_para_ouvir():
    assert para_ouvir("Veja https://lpi.org/x agora ✔") == "Veja link agora"
    assert para_ouvir("• item da lista") == "item da lista"
    assert para_ouvir("site www.lpi.org.") == "site link."


def test_subtitulo_curto_nao_gruda_no_paragrafo():
    ls = [linha("Fim do texto anterior.", 76), linha("Conta de usuário", 100, x1=170), linha("O comando useradd cria uma", 112), linha("conta nova.", 124)]
    assert juntar(ls)[1:] == ["Conta de usuário", "O comando useradd cria uma conta nova."]


def test_asterisco_de_lista_nao_e_falado():
    assert para_ouvir("* -c comentário") == "-c comentário"


def test_saida_de_comando_com_numero_nao_e_nota():
    p = Pagina(1, 595, 842, [linha("root@kali# airmon-ng check", 700, tam=8), linha("PID Name", 710, tam=8), linha("883 wpa_supplicant", 720, tam=8)])
    assert separar_notas(p, 10) == []
