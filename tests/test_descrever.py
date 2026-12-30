import struct

import pytest
from conftest import FRASE
from fabrica import I, T, criar_pdf
from tomofalante import cli
from tomofalante.descrever import Acao, Resposta, percorrer
from tomofalante.livro import pasta_do_livro
from tomofalante.pdf import Documento

PULAR, DISPENSAR, S = Resposta(Acao.PULAR), Resposta(Acao.DISPENSAR), Resposta(Acao.SAIR)


def D(texto):
    return Resposta(Acao.DESCREVER, texto)


class Falso:
    def __init__(self, *respostas, origem="pessoa"):
        self.respostas, self.origem, self.pedidos = list(respostas), origem, []

    def descrever(self, pedido):
        self.pedidos.append(pedido)
        return self.respostas.pop(0)

    @property
    def rotulos(self):
        return [p.lacuna.rotulo for p in self.pedidos]


@pytest.fixture
def pdf(tmp_path):
    """Duas figuras no capítulo 1 e uma equação no 2."""
    return criar_pdf(tmp_path / "livro.pdf", [
        [T(72, 100, "Capítulo 1", tamanho=20), T(72, 140, FRASE), I(100, 200, 300, 200), T(72, 420, "Figura 1.1 – Um AP.", tamanho=9), T(72, 460, FRASE)],
        [T(72, 100, FRASE), I(100, 200, 300, 200, "blue"), T(72, 420, "Figura 1.2 – Dois APs.", tamanho=9), T(72, 460, FRASE)],
        [T(72, 100, "Capítulo 2", tamanho=20), T(72, 140, FRASE), T(200, 200, "x = y + z"), T(480, 200, "(2.1)"), T(72, 260, FRASE)],
    ], sumario=[(0, "Capítulo 1", 1), (0, "Capítulo 2", 3)])


@pytest.fixture
def livro(tmp_path, pdf, rodar, gerar_falso):
    rodar()

    class Livro:
        @property
        def pasta(self):
            return pasta_do_livro(pdf, tmp_path / "saida")

        def percorrer(self, *respostas, **mais):
            descritor = Falso(*respostas, **mais)
            with Documento(pdf) as doc:
                self.mudou = percorrer(self.pasta, doc, descritor)
            return descritor

        def roteiro(self, n):
            return next(self.pasta.roteiros.glob(f"{n:02} - *.txt")).read_text()

        def lacuna(self, rotulo):
            return next(l for lista in self.pasta.lacunas().values() for l in lista if l.rotulo == rotulo)
    return Livro()


def test_descricao_entra_no_roteiro_e_na_lacuna(livro):
    antes = livro.roteiro(1)
    pedido = livro.percorrer(D("Dois blocos\nligados."), S).pedidos[0]
    assert livro.mudou == {1}
    assert livro.roteiro(1) == antes.replace("[FALTA figura 1.1, página 1]", "Dois blocos ligados.")
    lacuna = livro.lacuna("figura 1.1, página 1")
    assert (lacuna.descricao, lacuna.origem, lacuna.resolvida) == ("Dois blocos ligados.", "pessoa", True)
    assert (pedido.capitulo, pedido.antes, pedido.legenda, pedido.posicao, pedido.total) == ("Capítulo 1", FRASE, "Figura 1.1 – Um AP.", 1, 3)


def test_recorte_tem_folga_em_volta(livro):
    imagem = livro.percorrer(S).pedidos[0].imagem
    largura, altura = struct.unpack(">II", imagem[16:24])
    assert largura / altura == pytest.approx(312 / 212, abs=0.02)


def test_descrever_nao_conta_como_roteiro_editado(livro):
    nome = next(iter(livro.pasta.estado["roteiros"]))
    livro.percorrer(D("Um."), S)
    assert not livro.pasta.editado(nome)
    arquivo = livro.pasta.roteiro(nome)
    arquivo.write_text(arquivo.read_text() + "\nMinha frase.\n")
    livro.percorrer(D("Dois."), S)
    assert livro.pasta.editado(nome) and "Minha frase." in livro.roteiro(1) and "Dois." in livro.roteiro(1)


def test_sair_e_voltar_continua_da_proxima(livro):
    livro.percorrer(D("Primeira."), S)
    assert livro.percorrer(S).rotulos == ["figura 1.2, página 2"]


def test_pular_volta_e_dispensar_nao(livro):
    livro.percorrer(PULAR, DISPENSAR, PULAR)
    assert livro.mudou == set() and "[FALTA figura 1.2, página 2]" in livro.roteiro(1)
    assert livro.percorrer(PULAR, PULAR).rotulos == ["figura 1.1, página 1", "equação 2.1, página 3"]


def test_marca_de_falta_nao_serve_de_descricao(livro):
    d = livro.percorrer(D("[FALTA figura 9]"), D("  "), D("Agora sim."), S)
    assert d.rotulos[:3] == ["figura 1.1, página 1"] * 3 and "Agora sim." in livro.roteiro(1)


def test_lacuna_resolvida_a_mao_no_roteiro_nao_e_perguntada(livro):
    arquivo = next(livro.pasta.roteiros.glob("01 - *.txt"))
    arquivo.write_text(arquivo.read_text().replace("[FALTA figura 1.1, página 1]", "Escrevi no editor."))
    assert livro.percorrer(S).rotulos == ["figura 1.2, página 2"]


def test_ia_nao_troca_texto_de_pessoa(livro):
    livro.percorrer(D("Texto da pessoa."), S)
    arquivo = next(livro.pasta.roteiros.glob("01 - *.txt"))
    arquivo.write_text(arquivo.read_text().replace("Texto da pessoa.", "[FALTA figura 1.1, página 1]"))  # reaberta
    assert livro.percorrer(S, origem="ia").rotulos == ["figura 1.2, página 2"]
    assert livro.percorrer(S).rotulos == ["figura 1.1, página 1"]


def test_so_o_capitulo_alterado_ganha_audio_novo(livro, rodar, gerar_falso):
    livro.percorrer(D("Um roteador."), S)
    antes = gerar_falso.chamadas
    rodar()
    assert gerar_falso.chamadas == antes + 1 and "Um roteador." in gerar_falso.textos[-1]


# Pelo terminal

@pytest.fixture
def terminal(tmp_path, pdf, monkeypatch, gerar_falso):
    respostas, imagens = [], []
    monkeypatch.setattr("sys.stdin.isatty", lambda: True, raising=False)
    monkeypatch.setattr("builtins.input", lambda pergunta="": print(pergunta) or respostas.pop(0))
    monkeypatch.setattr("os.nice", lambda n: 0)
    monkeypatch.setattr(cli, "conferir", lambda voz, com_ocr: [])
    monkeypatch.setattr(cli, "mostrar_imagem", lambda png, arquivo: imagens.append(png))

    def chamar(*digitado, mais=()):
        respostas[:] = digitado
        codigo = cli.main([str(pdf), "--descrever", "--saida", str(tmp_path / "saida"), "--voz", "v", *mais])
        assert not respostas
        return codigo
    chamar.imagens = imagens
    return chamar


def test_descreve_e_refaz_o_audio(livro, terminal, gerar_falso, capsys):
    antes = gerar_falso.chamadas
    assert terminal("Um Roteador.", "", "n", "s") == 0
    tela = capsys.readouterr().out
    assert "Lacuna 1 de 3, Capítulo 1, página 1" in tela and "Figura 1.1 – Um AP." in tela
    assert "Um Roteador." in livro.roteiro(1) and livro.lacuna("equação 2.1, página 3").dispensada
    assert gerar_falso.chamadas == antes + 1 and len(terminal.imagens) == 3


def test_editor_serve_para_texto_longo(livro, terminal, tmp_path, monkeypatch):
    editor = tmp_path / "editor"
    editor.write_text('#!/bin/sh\nprintf "Linha um.\\nLinha dois.\\n" > "$1"\n')
    editor.chmod(0o755)
    monkeypatch.setenv("EDITOR", str(editor))
    assert terminal("e", "q", "n") == 0
    assert "Linha um. Linha dois." in livro.roteiro(1)


def test_sem_roteiro_cria_antes_e_nao_gera_audio(terminal, tmp_path, gerar_falso):
    assert terminal("q", mais=["--sim"]) == 0
    assert (tmp_path / "saida/livro/roteiro/lacunas.json").exists() and gerar_falso.chamadas == 0


def test_sem_lacunas_abertas(livro, terminal, capsys):
    terminal("n", "n", "n")
    assert terminal() == 0 and "Nenhuma lacuna aberta" in capsys.readouterr().out


def test_descrever_precisa_de_terminal(livro, terminal, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    assert terminal(mais=["--sim"]) == 2 and "terminal" in capsys.readouterr().err


@pytest.mark.parametrize("term, programa", [("xterm-kitty", "kitten"), ("xterm", "xdg-open")])
def test_mostra_a_imagem_no_programa_certo(term, programa, tmp_path, monkeypatch):
    chamados = []
    monkeypatch.setenv("TERM", term)
    monkeypatch.setattr("subprocess.run", lambda c, **k: chamados.append(c[0]))
    monkeypatch.setattr("subprocess.Popen", lambda c, **k: chamados.append(c[0]))
    cli.mostrar_imagem(b"png", tmp_path / "a.png")
    assert chamados == [programa] and (tmp_path / "a.png").read_bytes() == b"png"
