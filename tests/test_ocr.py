import shutil
import subprocess

import pytest
from fabrica import I, T, criar_pdf
from tomofalante import ocr
from tomofalante.modelo import Pagina, TipoPagina
from tomofalante.ocr import FalhaNoOcr, LeituraRuim, avaliar, dpi_para, ler_tsv, reconhecer
from tomofalante.pdf import Documento

CABECALHO = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"


def palavra(bloco, linha, n, x, y, conf, texto):
    return f"5\t1\t{bloco}\t1\t{linha}\t{n}\t{x}\t{y}\t100\t40\t{conf}\t{texto}\n"


TSV_DUAS_LINHAS = (CABECALHO + "4\t1\t1\t1\t1\t0\t300\t400\t500\t40\t-1\t\n"
                   + palavra(1, 1, 1, 300, 400, 95, "Conta") + palavra(1, 1, 2, 420, 400, 90, "de") + palavra(1, 1, 3, 540, 400, 85, "usuário")
                   + palavra(1, 2, 1, 300, 460, 90, "O") + palavra(1, 2, 2, 420, 460, 90, "comando") + palavra(1, 2, 3, 540, 460, 90, "useradd"))


def vazia(numero):
    return Pagina(numero, 595, 842, tipo=TipoPagina.ESCANEADA)


def com_confianca(numero, confianca):
    p = vazia(numero)
    p.confianca = confianca
    return p


@pytest.fixture
def tesseract_falso(monkeypatch):
    class Falso:
        chamadas = 0

        def __call__(self, png):
            Falso.chamadas += 1
            return TSV_DUAS_LINHAS
    falso = Falso()
    monkeypatch.setattr(ocr, "_tesseract", falso)
    return falso


def test_tsv_vira_linhas_em_pontos():
    p = ler_tsv(TSV_DUAS_LINHAS, vazia(1), dpi=300)
    assert [l.texto for l in p.linhas] == ["Conta de usuário", "O comando useradd"]
    assert p.linhas[0].caixa.x0 == 72 and p.confianca == 90


def test_risco_de_figura_lido_como_letra_sai():
    p = ler_tsv(TSV_DUAS_LINHAS + palavra(2, 1, 1, 0, 900, 12, "~¬|"), vazia(1), dpi=300)
    assert len(p.linhas) == 2


@pytest.mark.parametrize("ruins,para", [(1, False), (2, True)])
def test_recusa_acima_de_dez_por_cento(ruins, para):
    ps = [com_confianca(n, 40 if n <= ruins else 92) for n in range(1, 11)]
    if para:
        with pytest.raises(LeituraRuim) as e:
            avaliar(ps)
        assert e.value.paginas == [1, 2]
    else:
        assert avaliar(ps) == [1] and ps[0].tipo is TipoPagina.ILEGIVEL


def test_folha_em_branco_nao_conta_como_ruim(tmp_path, monkeypatch):
    monkeypatch.setattr(ocr, "_tesseract", lambda png: CABECALHO)
    doc = Documento(criar_pdf(tmp_path / "a.pdf", [[I(0, 0, 595, 842, "white")], [I(0, 0, 595, 842, "gray")], [I(60, 60, 400, 300, "black")]]))
    ps = reconhecer(doc, [vazia(1), vazia(2), vazia(3)], tmp_path / "ocr", lambda *_: None)
    assert [p.tipo is TipoPagina.VAZIA for p in ps] == [True, True, False]


def test_nao_repete_pagina_guardada(tmp_path, tesseract_falso):
    doc = Documento(criar_pdf(tmp_path / "a.pdf", [[I(0, 0, 595, 842)]] * 3))
    andamento = []
    for _ in range(2):
        ps = reconhecer(doc, [vazia(1), vazia(3)], tmp_path / "ocr", lambda *a: andamento.append(a))
    assert tesseract_falso.chamadas == 2 and andamento[-1] == (2, 2)
    assert [p.numero for p in ps] == [1, 3] and ps[1].linhas and not ps[1].desenhos


def test_erro_do_tesseract_aparece(tmp_path, monkeypatch):
    def quebra(png):
        raise FalhaNoOcr("o Tesseract parou: sem memória")
    monkeypatch.setattr(ocr, "_tesseract", quebra)
    doc = Documento(criar_pdf(tmp_path / "a.pdf", [[I(0, 0, 595, 842)]]))
    with pytest.raises(FalhaNoOcr, match="sem memória"):
        reconhecer(doc, [vazia(1)], tmp_path / "ocr", lambda *_: None)


def test_pagina_enorme_nao_vira_imagem_enorme():
    assert dpi_para(Pagina(1, 595, 842)) == 300
    assert dpi_para(Pagina(1, 2048, 2836)) * 2836 / 72 <= 3600


tem_tesseract = shutil.which("tesseract") and "por" in subprocess.run(
    ["tesseract", "--list-langs"], capture_output=True, text=True).stdout.split()


@pytest.mark.skipif(not tem_tesseract, reason="sem o Tesseract em português")
def test_tesseract_de_verdade(tmp_path):
    doc = Documento(criar_pdf(tmp_path / "a.pdf", [[T(72, 200, "A instalação não é difícil", tamanho=20)]]))
    p, = reconhecer(doc, [vazia(1)], tmp_path / "ocr", lambda *_: None)
    assert p.linhas[0].texto == "A instalação não é difícil"
    assert p.confianca > 80 and 60 < p.linhas[0].caixa.x0 < 85


def test_capa_ruim_nao_recusa_um_livro_com_texto():
    capa = com_confianca(1, 20)
    assert avaliar([capa], total=300) == [1]


@pytest.mark.parametrize("linhas, falta", [(2, False), (30, True)])
def test_avisa_quando_o_tesseract_pula_quase_toda_a_pagina(tmp_path, tesseract_falso, linhas, falta):
    """Numa foto borrada, ele lê bem duas linhas e pula o resto sem dizer nada."""
    escrito = [T(72, 105 + 15 * n, "Conta de usuário no servidor") for n in range(linhas)]
    doc = Documento(criar_pdf(tmp_path / "a.pdf", [escrito]))
    pagina = reconhecer(doc, [vazia(1)], tmp_path / "ocr", lambda *_: None)[0]
    assert pagina.falta_ler is falta and len(pagina.linhas) == 2


def test_rotulos_ruins_de_uma_figura_nao_condenam_o_texto_bom():
    boas = "".join(palavra(1, n, k, 100 * k, 1000 + 60 * n, 95, "texto") for n in range(5) for k in range(7))
    ruins = "".join(palavra(2, n, k, 100 * k, 100 + 20 * n, 40, "x%") for n in range(20) for k in range(4))
    p = ler_tsv(CABECALHO + boas + ruins, vazia(1), 300)
    assert len(p.linhas) == 5 and p.falta_ler and avaliar([p], total=30) == []
    borrada = "".join(palavra(1, n, k, 100 * k, 60 * n, 66, "texto") for n in range(20) for k in range(7))
    assert avaliar([ler_tsv(CABECALHO + borrada, vazia(1), 300)], total=30) == [1]


def test_medida_da_tinta_fica_guardada(tmp_path, tesseract_falso, monkeypatch):
    doc = Documento(criar_pdf(tmp_path / "a.pdf", [[T(72, 105 + 15 * n, "Conta de usuário") for n in range(30)]]))
    assert reconhecer(doc, [vazia(1)], tmp_path / "ocr", lambda *_: None)[0].falta_ler
    monkeypatch.setattr(doc, "foto", lambda *a: pytest.fail("leu a imagem de novo"))
    assert reconhecer(doc, [vazia(1)], tmp_path / "ocr", lambda *_: None)[0].falta_ler
