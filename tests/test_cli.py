import pytest
from conftest import FRASE
from fabrica import I, T, criar_pdf
from tomofalante import cli, livro, ocr
from tomofalante.dependencias import Dependencia

TSV_RUIM = "cab\n5\t1\t1\t1\t1\t1\t300\t400\t100\t40\t45\tborrado\n"


@pytest.fixture
def teclado(monkeypatch):
    """Finge um terminal e responde o que foi combinado."""
    respostas = []
    monkeypatch.setattr("sys.stdin.isatty", lambda: True, raising=False)
    monkeypatch.setattr("builtins.input", lambda pergunta="": print(pergunta) or respostas.pop(0))
    monkeypatch.setattr("os.nice", lambda n: 0)
    return respostas


@pytest.fixture
def chamar(tmp_path, monkeypatch):
    monkeypatch.setattr("os.nice", lambda n: 0)
    return lambda arquivo, *mais: cli.main([str(arquivo), "--saida", str(tmp_path / "saida"), *mais])


def test_mostra_a_lista_e_gera(chamar, pdf, teclado, gerar_falso, capsys):
    teclado.append("")
    assert chamar(pdf) == 0
    tela = capsys.readouterr().out
    assert "Capítulo 1" in tela and "pág. 3" in tela and "[Enter] gerar" in tela
    assert "2 capítulos" in tela and "2 min" in tela and "2 figuras" in tela and "1 código" in tela
    assert str(gerar_falso.chamadas) == "2"


def test_sair_na_lista(chamar, pdf, teclado, gerar_falso):
    teclado.append("q")
    assert chamar(pdf) == 2 and gerar_falso.chamadas == 0


def test_editar_a_lista_e_corrigir_o_erro(chamar, pdf, teclado, gerar_falso, tmp_path, monkeypatch, capsys):
    editor = tmp_path / "editor"
    editor.write_text('#!/bin/sh\nif [ -e "$0.ja" ]; then echo "[x] 3 | Só este" > "$1"; else touch "$0.ja"; echo "[x] 99 | Longe" > "$1"; fi\n')
    editor.chmod(0o755)
    monkeypatch.setenv("EDITOR", str(editor))
    teclado += ["e", "e", ""]
    assert chamar(pdf) == 0
    assert "linha 1" in capsys.readouterr().out
    assert (tmp_path / "saida/livro/01 - Só este.mp3").exists()


def test_capitulo_com_falha_sai_com_1(chamar, pdf, gerar_falso, capsys):
    gerar_falso.falhar = {"Capítulo 1"}
    assert chamar(pdf, "--sim") == 1
    assert "disco cheio" in capsys.readouterr().out


def test_pdf_com_senha(chamar, tmp_path, gerar_falso, capsys):
    assert chamar(criar_pdf(tmp_path / "s.pdf", [[T(72, 100, "x")]], senha="abc"), "--sim") == 2
    assert "senha" in capsys.readouterr().err


def test_escaneamento_ruim_lista_as_paginas(chamar, tmp_path, gerar_falso, monkeypatch, capsys):
    monkeypatch.setattr(ocr, "_tesseract", lambda png: TSV_RUIM)
    assert chamar(criar_pdf(tmp_path / "f.pdf", [[I(0, 0, 595, 842), I(60, 60, 400, 300, "black")]] * 4), "--sim") == 2
    assert "1 a 4" in capsys.readouterr().err and gerar_falso.chamadas == 0


def test_livro_em_ingles_com_resposta_nao(chamar, tmp_path, teclado, gerar_falso):
    ingles = "The network is what makes it possible for users to share files with others."
    teclado.append("n")
    assert chamar(criar_pdf(tmp_path / "i.pdf", [[T(72, 100 + 14 * n, ingles) for n in range(9)]])) == 2


def test_sem_tesseract_num_livro_escaneado(chamar, tmp_path, gerar_falso, monkeypatch, capsys):
    monkeypatch.setattr(livro, "conferir", lambda voz, com_ocr: [Dependencia("tesseract", False, "sudo zypper install tesseract-ocr")] if com_ocr else [])
    assert chamar(criar_pdf(tmp_path / "f.pdf", [[I(0, 0, 595, 842)]]), "--sim") == 2
    assert "sudo zypper install tesseract-ocr" in capsys.readouterr().err


def test_sem_terminal_e_sem_sim(chamar, pdf, gerar_falso, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin.isatty", lambda: False, raising=False)
    assert chamar(pdf) == 2
    assert "--sim" in capsys.readouterr().err


def test_ctrl_c(chamar, pdf, gerar_falso, monkeypatch, capsys):
    def interromper(*_):
        raise KeyboardInterrupt
    monkeypatch.setattr(livro, "gerar", interromper)
    assert chamar(pdf, "--sim") == 130
    assert "continua de onde parou" in capsys.readouterr().err


@pytest.mark.parametrize("ritmo", ["0", "-1", "abc", "9"])
def test_ritmo_absurdo(chamar, pdf, ritmo):
    with pytest.raises(SystemExit):
        chamar(pdf, "--ritmo", ritmo)


def test_faixas_de_paginas():
    assert cli.faixas([1, 2, 3, 7, 9, 10]) == "1 a 3, 7, 9 a 10"
