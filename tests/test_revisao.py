"""Defeitos achados na revisão final. Cada teste reproduz um deles."""
from dataclasses import replace

import pypdfium2
import pytest
from conftest import FRASE, TelaFalsa
from fabrica import I, R, T, criar_pdf
from tomofalante import cli, livro, ocr
from tomofalante.capitulos import Capitulo, ListaInvalida, do_sumario
from tomofalante.descrever import Acao, Resposta, percorrer
from tomofalante.lacunas import Lacuna, separar
from tomofalante.livro import Pasta, pasta_do_livro
from tomofalante.modelo import Caixa, Desenho, ItemSumario, Linha, Pagina, TipoPagina
from tomofalante.pdf import Documento
from tomofalante.roteiro import Folha, dividir

L1 = "figura 1.1, página 1"


class Diz:
    origem = "pessoa"

    def __init__(self, *respostas):
        self.respostas = list(respostas)

    def descrever(self, pedido):
        return self.respostas.pop(0) if self.respostas else Resposta(Acao.SAIR)


@pytest.fixture
def pasta(tmp_path):
    return lambda: Pasta(tmp_path / "saida" / "livro")


@pytest.fixture
def descrever(tmp_path, pdf):
    def _descrever(*respostas):
        with Documento(pdf) as doc:
            return percorrer(pasta_do_livro(pdf, tmp_path / "saida"), doc, Diz(*respostas))
    return _descrever


def roteiro(pasta, n):
    return next(pasta().roteiros.glob(f"{n:02} - *.txt"))


def linha(texto, y, x=72.0, tam=11):
    return Linha(texto, Caixa(x, y, x + 5 * len(texto), y + tam), tam)


# Trabalho da pessoa

def test_descricao_sobrevive_a_desmarcar_e_marcar_o_capitulo(rodar, gerar_falso, descrever, pasta):
    rodar()
    descrever(Resposta(Acao.DESCREVER, "Um roteador."), Resposta(Acao.DISPENSAR))
    rodar(tela=TelaFalsa(lambda l: [replace(l[0], incluir=False), l[1]]))
    rodar(tela=TelaFalsa(lambda l: [replace(l[0], incluir=True), l[1]]))
    assert "Um roteador." in roteiro(pasta, 1).read_text()
    assert [l.dispensada for l in pasta().lacunas()["01 - Capítulo 1"]] == [False, True]


def test_cada_copia_do_roteiro_editado_fica_guardada(rodar, gerar_falso, pasta):
    rodar()
    for n, titulo in enumerate(("Um", "Dois")):
        roteiro(pasta, 1).write_text(f"edição {n}")
        rodar(tela=TelaFalsa(lambda l: [replace(l[0], titulo=titulo), l[1]]))
    assert {a.read_text() for a in pasta().roteiros.glob("*.antigo*")} == {"edição 0", "edição 1"}
    roteiro(pasta, 1).write_text("edição 2")
    rodar(tela=TelaFalsa(lambda l: [replace(l[0], titulo="Um"), l[1]]))
    roteiro(pasta, 1).write_text("edição 3")
    rodar(tela=TelaFalsa(lambda l: [replace(l[0], titulo="Três"), l[1]]))
    assert {a.read_text() for a in pasta().roteiros.glob("*.antigo*")} == {f"edição {n}" for n in range(4)}


def test_mudar_um_titulo_mantem_a_edicao_dos_outros(rodar, gerar_falso, pasta):
    rodar()
    roteiro(pasta, 1).write_text("Minha edição.")
    tela = TelaFalsa(lambda l: [l[0], replace(l[1], titulo="Outro nome")])
    rodar(tela=tela)
    assert not tela.perguntas and roteiro(pasta, 1).read_text() == "Minha edição."
    tela = TelaFalsa(lambda l: [replace(l[0], titulo="Mudou"), l[1]])
    rodar(tela=tela)
    assert len(tela.perguntas) == 1


def test_edicao_acompanha_o_capitulo_que_muda_de_numero(rodar, gerar_falso, descrever, pasta):
    rodar()
    roteiro(pasta, 2).write_text("Minha edição.\n\n[FALTA figura, página 3]\n")
    descrever(Resposta(Acao.PULAR), Resposta(Acao.PULAR), Resposta(Acao.DESCREVER, "Azul."))
    tela = TelaFalsa(lambda l: [replace(l[0], incluir=False), l[1]])
    rodar(tela=tela)
    assert not tela.perguntas and roteiro(pasta, 1).read_text() == "Minha edição.\n\nAzul.\n"
    assert pasta().editado("01 - Capítulo 2")


@pytest.mark.parametrize("estrago", ["", "{", None])
def test_estado_estragado_nao_apaga_edicao(rodar, gerar_falso, pasta, estrago):
    rodar()
    roteiro(pasta, 1).write_text("Minha edição.")
    estado = pasta().roteiros / ".estado.json"
    estado.unlink() if estrago is None else estado.write_text(estrago)
    tela = TelaFalsa(resposta=False)
    with pytest.raises(livro.Cancelado):
        rodar(tela=tela)
    assert tela.perguntas and roteiro(pasta, 1).read_text() == "Minha edição."


def test_titulo_com_barra_nao_parece_lista_mudada(rodar, gerar_falso, tmp_path, pasta):
    arquivo = criar_pdf(tmp_path / "livro.pdf", [[T(72, 100, FRASE)]], sumario=[(0, "Redes | Cabos", 1)])
    rodar(arquivo)
    roteiro(pasta, 1).write_text("Minha edição.")
    tela = TelaFalsa()
    rodar(arquivo, tela)
    assert not tela.perguntas and gerar_falso.textos[-1] == "Minha edição."


def test_roteiro_salvo_em_latin1(rodar, gerar_falso, pasta):
    rodar()
    roteiro(pasta, 1).write_bytes("Expressão à mão.".encode("latin-1"))
    rodar()
    assert gerar_falso.textos[-1] == "Expressão à mão."


def test_linha_apagada_enquanto_descreve(rodar, gerar_falso, descrever, pasta):
    rodar()
    arquivo = roteiro(pasta, 1)

    class Edita(Diz):
        def descrever(self, pedido):
            arquivo.write_text("Apaguei tudo.")
            return Resposta(Acao.PULAR)
    with Documento(pasta().raiz.parent.parent / "livro.pdf") as doc:
        percorrer(pasta(), doc, Edita())
    assert arquivo.read_text() == "Apaguei tudo."


def test_lista_invalida_diz_o_arquivo(rodar, gerar_falso, pasta):
    rodar()
    pasta().lista.write_text("[x] 99 | Longe\n")
    with pytest.raises(ListaInvalida, match="capitulos.txt"):
        rodar()


# Voz

def test_descrever_refaz_so_o_capitulo_e_com_a_voz_do_livro(rodar, gerar_falso, pdf, tmp_path, monkeypatch, pasta):
    vozes = []
    monkeypatch.setattr(livro, "gerar", lambda texto, destino, faixa, voz, ritmo: vozes.append((faixa.titulo, voz, ritmo)) or destino.write_text("x") and 60.0)
    rodar(voz="outra", ritmo=0.8)
    (pasta().raiz / "02 - Capítulo 2.mp3").unlink()
    vozes.clear()
    respostas = ["Um roteador.", "q", "s"]
    monkeypatch.setattr("sys.stdin.isatty", lambda: True, raising=False)
    monkeypatch.setattr("builtins.input", lambda p="": respostas.pop(0))
    monkeypatch.setattr("os.nice", lambda n: 0)
    monkeypatch.setattr(cli, "mostrar_imagem", lambda *a: None)
    monkeypatch.setattr(cli, "conferir", lambda voz, com_ocr: [])
    assert cli.main([str(pdf), "--descrever", "--saida", str(tmp_path / "saida")]) == 0
    assert vozes == [("Capítulo 1", "outra", 0.8)]


# Livro escaneado

def test_leitura_de_um_pdf_nao_serve_para_outro_com_o_mesmo_nome(rodar, gerar_falso, tmp_path, monkeypatch):
    linhas = lambda conf, texto: "cab\n" + "".join(f"5\t1\t1\t1\t{n}\t1\t300\t{300 + 60 * n}\t100\t40\t{conf}\t{texto}\n" for n in range(30))
    foto = lambda cor: [[I(0, 0, 595, 842), I(60, 60, 60 + n, 300, cor)] for n in range(4)]
    monkeypatch.setattr(ocr, "_tesseract", lambda png: linhas(40, "borrado"))
    with pytest.raises(ocr.LeituraRuim):
        rodar(criar_pdf(tmp_path / "livro.pdf", foto("black")))
    monkeypatch.setattr(ocr, "_tesseract", lambda png: linhas(95, "nítido"))
    rodar(criar_pdf(tmp_path / "livro.pdf", foto("blue")))
    assert "nítido" in gerar_falso.textos[0]


@pytest.mark.parametrize("y", [820, 400])
def test_carimbo_de_texto_em_livro_escaneado_nao_impede_o_ocr(rodar, gerar_falso, tmp_path, monkeypatch, y):
    monkeypatch.setattr(ocr, "_tesseract", lambda png: "cab\n5\t1\t1\t1\t1\t1\t300\t400\t1000\t40\t95\treconhecido\n")
    carimbo = T(72, y, "Licenciado para Fulano de Tal, compra 1234, uso pessoal")
    rodar(criar_pdf(tmp_path / "livro.pdf", [[I(0, 0, 595, 842), carimbo]] * 4))
    assert "reconhecido" in gerar_falso.textos[0]


# Nada some sem aviso

def pdf_com_letra_matematica(caminho, unicode_hex):
    mapa = f"/CIDInit /ProcSet findresource begin begincmap 1 begincodespacerange <00> <FF> endcodespacerange 1 beginbfchar <78> <{unicode_hex}> endbfchar endcmap end"
    texto = "BT /F1 12 Tf 72 700 Td (x) Tj 20 0 Td (abc) Tj ET"
    objetos = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
               "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
               f"<< /Length {len(texto)} >>\nstream\n{texto}\nendstream",
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /ToUnicode 6 0 R >>", f"<< /Length {len(mapa)} >>\nstream\n{mapa}\nendstream"]
    corpo, lugares = "%PDF-1.4\n", []
    for n, o in enumerate(objetos, 1):
        lugares.append(len(corpo))
        corpo += f"{n} 0 obj\n{o}\nendobj\n"
    tabela = "".join(f"{l:010} 00000 n \n" for l in lugares)
    caminho.write_text(f"{corpo}xref\n0 7\n0000000000 65535 f \n{tabela}trailer << /Size 7 /Root 1 0 R >>\nstartxref\n{len(corpo)}\n%%EOF")
    return caminho


@pytest.mark.parametrize("codigo, inicio", [("D835DC65", "x"), ("D835", "\ufffd")])
def test_letra_matematica_nao_derruba_o_livro(tmp_path, codigo, inicio):
    texto = Documento(pdf_com_letra_matematica(tmp_path / "a.pdf", codigo)).pagina(1).linhas[0].texto
    texto.encode()
    assert texto.startswith(inicio) and texto.endswith("abc")


def test_pagina_com_figura_e_pouco_texto_mantem_o_texto(rodar, gerar_falso, tmp_path):
    rodar(criar_pdf(tmp_path / "livro.pdf", [[T(72, 100, FRASE)], [T(72, 100, "o mordomo."), I(100, 200, 300, 200), T(72, 420, "Figura 1.2 – AP.")]]))
    assert "o mordomo." in gerar_falso.textos[0] and "Figura 1.2 – AP." in gerar_falso.textos[0]


def test_texto_de_lado_vira_lacuna(tmp_path):
    from reportlab.pdfgen import canvas
    c = canvas.Canvas(str(tmp_path / "a.pdf"), pagesize=(595, 842))
    for n in range(8):
        c.drawString(72, 800 - 14 * n, FRASE)
    c.translate(300, 200)
    c.rotate(90)
    for n in range(8):
        c.drawString(0, -14 * n, "Coluna um    dois    três")
    c.save()
    pagina = Documento(tmp_path / "a.pdf").pagina(1)
    itens = separar(pagina, 12, set())
    assert [i.tipo for i in itens if isinstance(i, Lacuna)] == ["figura"] and len(itens) == 9


def test_grafico_vetorial_sem_legenda_vira_lacuna_e_moldura_nao():
    riscos = [Desenho(Caixa(100 + 20 * n, 300, 116 + 20 * n, 500 - 10 * n), False, "vetor") for n in range(12)]
    p = Pagina(1, 595, 842, [linha(FRASE, 100), linha("Vendas", 400, x=200), linha(FRASE, 600)], riscos)
    assert [i.rotulo if isinstance(i, Lacuna) else i.texto for i in separar(p, 11, set())] == [FRASE, "figura, página 1", FRASE]
    moldura = [Desenho(Caixa(60, 90 + 40 * n, 540, 91 + 40 * n), False, "vetor") for n in range(12)]
    p = Pagina(1, 595, 842, [linha(FRASE, 100 + 40 * n) for n in range(12)], moldura)
    assert not [i for i in separar(p, 11, set()) if isinstance(i, Lacuna)]


def test_abertura_da_parte_vai_para_o_primeiro_capitulo_dela():
    S = ItemSumario
    lista = do_sumario((S("Sumário", 1, ()), S("Parte I", 2, (S("Capítulo 1", 4, ()), S("Capítulo 2", 6, ())))))
    assert [(c.pagina, c.titulo) for c in lista] == [(1, "Sumário"), (2, "Capítulo 1"), (6, "Capítulo 2")]
    folhas = [Folha(2, [linha("Parte I", 80), linha("Texto de abertura.", 120)]), Folha(4, [linha("Capítulo 1", 80), linha("Começo.", 120)]), Folha(6, [linha("Capítulo 2", 80)])]
    assert [i.texto for i in dividir(lista, folhas)[1].itens] == ["Texto de abertura.", "Começo."]


def test_dois_capitulos_na_mesma_pagina_em_ordem_trocada():
    folhas = [Folha(1, [linha("Redes", 80), linha("Sobre redes.", 120), linha("Cabos", 200), linha("Sobre cabos.", 240)])]
    cabos, redes = dividir([Capitulo(1, "Cabos"), Capitulo(1, "Redes")], folhas)
    assert [i.texto for i in cabos.itens] == ["Sobre cabos."] and [i.texto for i in redes.itens] == ["Sobre redes."]


def test_pagina_danificada_nao_impede_o_resto(rodar, gerar_falso, monkeypatch):
    original = pypdfium2.PdfDocument.__getitem__

    def pagina(self, n):
        if n == 1:
            raise pypdfium2.PdfiumError("Failed to load page.")
        return original(self, n)
    monkeypatch.setattr(pypdfium2.PdfDocument, "__getitem__", pagina)
    resumo = rodar()
    assert resumo.ilegiveis == [2] and len(resumo.feitos) == 2
