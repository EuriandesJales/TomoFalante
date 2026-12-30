from tomofalante.lacunas import Lacuna, casar_entre_paginas, decorativas, ignorar_letra_fixa, separar
from tomofalante.modelo import Caixa, Desenho, Linha, Pagina, TipoPagina, Trecho

FRASE = "Esta é uma frase comum do corpo do livro, longa o bastante."


def linha(texto, y, x=72.0, x1=None, tam=9.5, **mais):
    caixa = Caixa(x, y, x1 or x + 5 * len(texto), y + tam)
    return Linha(texto, caixa, tam, **{"trechos": (Trecho(texto, caixa),), **mais})


def celulas(y, *textos, xs=(100, 250, 400)):
    ts = tuple(Trecho(t, Caixa(x, y, x + 5 * len(t), y + 9)) for t, x in zip(textos, xs))
    return Linha(" ".join(textos), Caixa(xs[0], y, ts[-1].caixa.x1, y + 9), 9.5, trechos=ts)


def pagina(*linhas, numero=1, desenhos=()):
    return Pagina(numero, 595, 842, list(linhas), list(desenhos))


def rotulos(r):
    return [x.rotulo for x in r if isinstance(x, Lacuna)]


def textos(r):
    return [x.texto for x in r if isinstance(x, Linha)]


def test_equacao_numerada():
    p = pagina(linha("que sejam relativamente primos:", 100), linha("af(n) ; 1(mod n) (8.4)", 115, x=250),
               linha("Prova: a equação é verdadeira", 130), numero=206)
    r = separar(p, 9.5, set())
    assert rotulos(r) == ["equação 8.4, página 206"]
    assert textos(r) == ["que sejam relativamente primos:", "Prova: a equação é verdadeira"]
    assert isinstance(r[1], Lacuna) and r[1].numero == "8.4"


def test_frase_com_igual_continua_texto():
    assert rotulos(separar(pagina(linha("Se axi mod n = axj mod n, então os valores são iguais.", 100)), 9.5, set())) == []


def test_fim_de_paragrafo_com_igual_continua_texto():
    p = pagina(linha("Cada elemento é um inteiro positivo e menor que n com", 100), linha("mdc(x, n) = 1.", 112))
    assert rotulos(separar(p, 9.5, set())) == []


def test_pedacos_de_uma_equacao_empilhada_sao_uma_lacuna():
    p = pagina(linha(FRASE, 100), linha("n", 115, x=250), linha("∑ xi = 10", 125, x=250), linha("i = 1", 135, x=250), linha(FRASE, 160))
    r = separar(p, 9.5, set())
    assert rotulos(r) == ["equação, página 1"] and textos(r) == [FRASE, FRASE]


def test_duas_equacoes_numeradas_seguidas():
    p = pagina(linha("C = E(k, p) (2.1)", 100, x=250), linha("p = D(k, C) (2.2)", 115, x=250))
    assert rotulos(separar(p, 9.5, set())) == ["equação 2.1, página 1", "equação 2.2, página 1"]


def test_codigo_em_bloco_e_comando_na_frase():
    p = pagina(linha("Veja os arquivos com ls -l e continue.", 100), *[linha(f"$ comando {n}", 120 + 12 * n, fixa=True) for n in range(3)], linha(FRASE, 170))
    r = separar(p, 9.5, set())
    assert rotulos(r) == ["código, página 1"] and textos(r) == ["Veja os arquivos com ls -l e continue.", FRASE]


def test_linha_de_codigo_no_meio_da_frase_continua_texto():
    p = pagina(linha("As definições ficam guardadas no arquivo", 100), linha("/etc/adduser.conf, e", 112, fixa=True), linha("podem ser mudadas.", 124))
    assert rotulos(separar(p, 9.5, set())) == []


def test_prompt_e_codigo_mesmo_sem_letra_fixa():
    p = pagina(linha("Digite:", 100), linha("root@kali:~# airmon-ng start wlan0", 115), linha(FRASE, 130))
    assert rotulos(separar(p, 9.5, set())) == ["código, página 1"]


def test_dois_codigos_na_pagina_tem_rotulos_diferentes():
    p = pagina(linha("ls", 100, fixa=True), linha(FRASE, 120), linha("cd", 140, fixa=True))
    assert rotulos(separar(p, 9.5, set())) == ["código, página 1", "código, página 1, nº 2"]


def test_livro_inteiro_em_letra_fixa_nao_e_codigo():
    p = pagina(linha(FRASE, 100, fixa=True), linha(FRASE, 112, fixa=True))
    ignorar_letra_fixa([p])
    assert rotulos(separar(p, 9.5, set())) == []


def test_tabela():
    p = pagina(linha("Tabela 8.2 Valores da função.", 80), *[celulas(100 + 12 * n, str(n), "abc", "def") for n in range(4)], linha(FRASE, 170))
    r = separar(p, 9.5, set())
    assert rotulos(r) == ["tabela 8.2, página 1"]
    assert textos(r) == ["Tabela 8.2 Valores da função.", FRASE] and r[1].tem_legenda


def test_fluxograma_vetorial_com_legenda():
    caixas = [Desenho(Caixa(100, 100, 300, 160), False, "vetor"), Desenho(Caixa(100, 165, 300, 230), False, "vetor")]
    p = pagina(linha(FRASE, 80), linha("Início", 130, x=180), linha("Fim", 190, x=180), linha("Figura 5.23 – AP envia OK", 240), linha(FRASE, 260), desenhos=caixas)
    r = separar(p, 9.5, set())
    assert rotulos(r) == ["figura 5.23, página 1"]
    assert textos(r) == [FRASE, "Figura 5.23 – AP envia OK", FRASE]
    lac = r[1]
    assert lac.tem_legenda and lac.caixa.y0 <= 100 and lac.caixa.y1 >= 230


def test_legenda_em_cima_da_figura():
    p = pagina(linha("Figura 2.3 Força bruta", 90), linha("Chave", 130, x=180), linha(FRASE, 260), desenhos=[Desenho(Caixa(100, 110, 300, 240), False, "vetor")])
    r = separar(p, 9.5, set())
    assert rotulos(r) == ["figura 2.3, página 1"] and textos(r) == ["Figura 2.3 Força bruta", FRASE]


def test_frase_que_cita_a_figura_nao_e_legenda():
    p = pagina(linha("Figura 2.3 mostra os resultados da aplicação desta estratégia.", 100))
    assert rotulos(separar(p, 9.5, set())) == []


def test_caixa_de_destaque_e_lida():
    p = pagina(linha(FRASE, 120), linha(FRASE, 132), desenhos=[Desenho(Caixa(60, 100, 500, 200), False, "vetor"), Desenho(Caixa(60, 100, 500, 200), True, "fundo")])
    r = separar(p, 9.5, set())
    assert rotulos(r) == [] and len(textos(r)) == 2


def test_imagem_sem_legenda():
    r = separar(pagina(linha(FRASE, 80), linha(FRASE, 400), desenhos=[Desenho(Caixa(100, 100, 300, 300), True, "a")]), 9.5, set())
    assert [type(x).__name__ for x in r] == ["Linha", "Lacuna", "Linha"]
    assert rotulos(r) == ["figura, página 1"] and not r[1].tem_legenda


def test_imagem_em_tiras_e_uma_figura():
    tiras = [Desenho(Caixa(100, 100 + 10 * n, 300, 110 + 10 * n), True, str(n)) for n in range(20)]
    assert rotulos(separar(pagina(linha(FRASE, 80), desenhos=tiras), 9.5, set())) == ["figura, página 1"]


def test_foto_da_pagina_atras_do_texto_nao_e_figura():
    assert rotulos(separar(pagina(linha("Olá", 80), desenhos=[Desenho(Caixa(0, 0, 595, 842), True, "a")]), 9.5, set())) == []


def test_logotipo_repetido_e_ignorado():
    logo = Desenho(Caixa(100, 100, 300, 300), True, "logo")
    ps = [pagina(linha(FRASE, 80), numero=n, desenhos=[logo]) for n in range(1, 6)]
    assert decorativas(ps) == {"logo"} and decorativas(ps[:4]) == set()
    assert rotulos(separar(ps[0], 9.5, {"logo"})) == []


def test_rotulo_com_fonte_estragada_vira_figura():
    p = pagina(linha("Figura 2.3 Criptoanálise.", 90), linha("\ue001\ue002\ue003\ue004 J\\Q", 110), linha("\ue001\ue002\ue003\ue004 K]R", 122), linha(FRASE, 150))
    r = separar(p, 9.5, set())
    assert rotulos(r) == ["figura 2.3, página 1"] and textos(r) == ["Figura 2.3 Criptoanálise.", FRASE]


def test_paginas_sem_texto():
    ilegivel = Pagina(37, 595, 842, [linha("xx", 1)], tipo=TipoPagina.ILEGIVEL)
    assert rotulos(separar(ilegivel, 9.5, set())) == ["página 37"] and textos(separar(ilegivel, 9.5, set())) == []
    ilustracao = Pagina(2, 595, 842, [], [Desenho(Caixa(100, 100, 300, 300), False, "vetor")], TipoPagina.ILUSTRACAO)
    assert rotulos(separar(ilustracao, 9.5, set())) == ["figura, página 2"]


def test_legenda_em_versalete_sai_em_minusculas():
    p = pagina(linha("tabela 8.2 alguns valores da função.", 80, tam=8.5), *[celulas(100 + 12 * n, str(n), "abc", "def") for n in range(4)])
    assert rotulos(separar(p, 9.5, set())) == ["tabela 8.2, página 1"]


def test_citacao_entre_parenteses_nao_e_legenda():
    assert rotulos(separar(pagina(linha("Figura 5.23).", 100), linha("Figura 5.24, e depois", 112)), 9.5, set())) == []


def test_saida_do_comando_faz_parte_do_codigo():
    p = pagina(linha("Veja o canal:", 80, tam=15), linha("root@kali# iw reg get", 100, x=93, tam=11), linha("country BO:", 112, x=93, tam=11),
               linha("(2402 - 2482 @ 40), (N/A, 20)", 124, x=101, tam=11), linha("Agora o canal 13 é suportado:", 140, tam=15))
    r = separar(p, 15, set())
    assert rotulos(r) == ["código, página 1"] and textos(r) == ["Veja o canal:", "Agora o canal 13 é suportado:"]


def test_codigo_que_continua_da_pagina_anterior():
    p = pagina(linha("Capabilities: 0x1072", 80, x=93, tam=11), linha("RX HT20 SGI", 92, x=101, tam=11), linha(FRASE, 140, tam=15))
    assert rotulos(separar(p, 15, set())) == ["código, página 1"]


def test_figura_no_fim_da_pagina_e_legenda_na_seguinte():
    foto = Desenho(Caixa(100, 500, 300, 750), True, "a")
    p1 = separar(pagina(linha(FRASE, 80), numero=1, desenhos=[foto]), 9.5, set())
    p2 = separar(pagina(linha("Figura 5.21 – Challenge.", 80), linha(FRASE, 100), numero=2), 9.5, set())
    casar_entre_paginas([p1, p2])
    assert rotulos(p1) == ["figura 5.21, página 1"] and p1[-1].tem_legenda and p1[-1].caixa.y0 == 500
    assert rotulos(p2) == [] and textos(p2)[0] == "Figura 5.21 – Challenge."


def test_figura_com_dona_na_propria_pagina_nao_casa_com_a_seguinte():
    p1 = separar(pagina(linha(FRASE, 80), numero=1), 9.5, set())
    p2 = separar(pagina(linha("Figura 5.21 – Challenge.", 80), linha(FRASE, 400), numero=2), 9.5, set())
    casar_entre_paginas([p1, p2])
    assert rotulos(p2) == ["figura 5.21, página 2"]


def test_rotulos_soltos_e_barra_ao_lado_da_legenda():
    vetor = lambda *c: Desenho(Caixa(*c), False, "vetor")
    p = pagina(linha(FRASE, 80), linha("curta.", 91), linha("Figura 9.4 Criptossistema de chave.", 120, tam=8.5), linha("2ULJHP$", 150, x=185),
               linha("38E 35E", 250, x=271), linha("SDUGHFKDYHV", 330, x=175, tam=7.4), linha("Aplicações", 370, tam=11.5), linha(FRASE, 390),
               desenhos=[vetor(300, 118, 500, 130), vetor(120, 160, 180, 200), vetor(400, 180, 500, 220), vetor(200, 300, 260, 325)])
    r = separar(p, 9.5, set())
    assert rotulos(r) == ["figura 9.4, página 1"]
    assert textos(r) == [FRASE, "curta.", "Figura 9.4 Criptossistema de chave.", "Aplicações", FRASE]
    k = r[3].caixa
    assert k.y0 <= 150 and k.y1 >= 330 and k.x1 >= 500


def test_duas_figuras_seguidas_com_legenda_embaixo():
    foto = lambda y: Desenho(Caixa(100, y, 400, y + 150), True, str(y))
    p = pagina(linha(FRASE, 80), linha("Figura 1.1 – Um", 260), linha("Figura 1.2 – Dois", 440), linha(FRASE, 460), desenhos=[foto(100), foto(280)])
    r = separar(p, 9.5, set())
    assert [(x.rotulo, round(x.caixa.y0)) for x in r if isinstance(x, Lacuna)] == [("figura 1.1, página 1", 100), ("figura 1.2, página 1", 280)]


def test_tabela_com_frases_curtas_nas_celulas():
    p = pagina(linha("Tabela 3.1 – Padrões", 80, tam=15), linha("Padrão", 100, tam=10), linha("Opera em 2,4 GHz com taxa de até 11 Mbps", 112, x=150, tam=10),
               linha("Outro", 124, tam=10), linha(FRASE, 160, tam=15))
    r = separar(p, 15, set())
    assert rotulos(r) == ["tabela 3.1, página 1"] and textos(r) == ["Tabela 3.1 – Padrões", FRASE]


def test_figura_larga_no_alto_da_pagina_nao_some_ao_casar_paginas():
    p1 = separar(pagina(linha(FRASE, 80), numero=1, desenhos=[Desenho(Caixa(100, 500, 300, 750), True, "a")]), 9.5, set())
    p2 = separar(pagina(linha("Figura 2.1 – Larga", 300), linha(FRASE, 320), numero=2, desenhos=[Desenho(Caixa(0, 60, 500, 290), True, "b")]), 9.5, set())
    casar_entre_paginas([p1, p2])
    assert rotulos(p1) == ["figura, página 1"] and rotulos(p2) == ["figura 2.1, página 2"]


def test_faixa_da_largura_da_pagina_nao_faz_parte_da_figura():
    vetor = lambda *c: Desenho(Caixa(*c), False, "vetor")
    p = pagina(linha("Figura 1.1 – Um", 100), linha(FRASE, 400), desenhos=[vetor(0, 130, 595, 135), vetor(100, 140, 300, 350)])
    assert next(x for x in separar(p, 9.5, set()) if isinstance(x, Lacuna)).caixa.x0 == 100


def test_imagem_pequena_com_legenda_e_achada():
    p = pagina(linha(FRASE, 80), linha("Figura 8.2 – Inserindo a senha.", 190), linha(FRASE, 210), desenhos=[Desenho(Caixa(200, 110, 400, 150), True, "a")])
    r = separar(p, 9.5, set())
    assert not r[1].suposta and r[1].caixa.x0 == 200


def test_arquivo_de_configuracao_e_codigo_e_nao_equacao():
    r = separar(pagina(linha("O arquivo contém as informações da rede a ser conectada agora:", 100),
                       linha("network={", 120, x=93, tam=7), linha('ssid="REDE_1"', 130, x=101, tam=7), linha("scan_ssid=1", 140, x=101, tam=7), linha("}", 150, x=93, tam=7),
                       linha("O programa deverá ter o seguinte conteúdo no começo do arquivo:", 180),
                       linha("#!/bin/bash", 200, x=93, tam=7), linha("dhclient wlan0", 210, x=93, tam=7),
                       linha("Uma frase comum fecha a página sem mais nenhum comando nela.", 240)), 9.5, set())
    assert rotulos(r) == ["código, página 1", "código, página 1, nº 2"] and len(textos(r)) == 3


def test_item_de_lista_com_ponto_e_virgula_continua_texto():
    r = separar(pagina(linha(FRASE, 80), linha("Realçar contraste em cores;", 100, x=93, tam=7), linha("Aumentar o cursor;", 110, x=93, tam=7)), 9.5, set())
    assert rotulos(r) == []


def grade(xs, ys):
    """Os riscos de uma tabela, um pedaço por célula, como o Word e o InDesign gravam."""
    deitados = [Desenho(Caixa(a, y, b, y + 1), False, "") for y in ys for a, b in zip(xs, xs[1:])]
    return deitados + [Desenho(Caixa(x, a, x + 1, b), False, "") for x in xs for a, b in zip(ys, ys[1:])]


def test_tabela_riscada_sem_legenda():
    p = pagina(linha(FRASE, 80), linha("Risco do tratamento", 105, x=110), linha("P I", 120, x=310), linha(FRASE, 180), desenhos=grade((100, 300, 400), (100, 115, 130, 150)))
    r = separar(p, 9.5, set())
    assert rotulos(r) == ["tabela, página 1"] and textos(r) == [FRASE, FRASE]
    assert isinstance(r[1], Lacuna) and r[1].caixa.y1 >= 150


def test_moldura_de_uma_coluna_continua_texto():
    p = pagina(linha(FRASE, 105, x=110), linha(FRASE, 120, x=110), desenhos=grade((100, 400), (100, 115, 130, 150)))
    assert rotulos(separar(p, 9.5, set())) == []


def test_configuracao_com_espacos_em_volta_do_igual():
    p = pagina(linha(FRASE[:-1] + ":", 80), linha("default_storage = file://", 100, x=93, tam=7), linha("limit = 0", 110, x=93, tam=7),
               linha("rpc_clients = 192.168.1.2 192.168.1.5", 120, x=93), linha("rpc_server = true", 132, x=93), linha("size = 75000", 145, x=93, tam=7), linha(FRASE, 170))
    assert rotulos(separar(p, 9.5, set())) == ["código, página 1"]


def test_pagina_de_exercicios_com_moldura_e_uma_grade_dentro_continua_texto():
    moldura = grade((60, 540), (60, 160, 400, 700))
    p = pagina(linha(FRASE, 80), linha("M F H", 175, x=70), linha("U N O", 190, x=70), *[linha(FRASE, y) for y in range(300, 660, 30)],
               desenhos=moldura + grade((60, 80, 100, 120), (160, 185, 210)))
    r = separar(p, 9.5, set())
    assert textos(r).count(FRASE) == 13


def test_o_que_o_ocr_pulou_vira_lacuna_e_o_que_ele_leu_continua():
    p = pagina(linha(FRASE, 100))
    p.falta_ler = True
    r = separar(p, 9.5, set())
    assert textos(r) == [FRASE] and rotulos(r) == ["figura, página 1"] and r[1].caixa == p.caixa
