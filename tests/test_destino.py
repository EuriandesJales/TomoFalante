"""Escolher onde a pasta do livro fica, e a ferramenta lembrar."""
import json
import os

import pytest
from conftest import FRASE
from fabrica import T, criar_pdf
from tomofalante import cli, livro
from tomofalante.livro import DestinoRecusado, pasta_do_livro


@pytest.fixture
def padrao(tmp_path, monkeypatch):
    monkeypatch.setattr(livro, "SAIDA", tmp_path / "padrao")
    return tmp_path / "padrao"


@pytest.fixture
def usar(pdf, padrao, gerar_falso, monkeypatch):
    respostas = []
    monkeypatch.setattr("sys.stdin.isatty", lambda: True, raising=False)
    monkeypatch.setattr("builtins.input", lambda p="": print(p) or respostas.pop(0))
    monkeypatch.setattr("os.nice", lambda n: 0)
    monkeypatch.setattr(cli, "conferir", lambda voz, com_ocr: [])
    monkeypatch.setattr(cli, "mostrar_imagem", lambda *a: None)

    def _usar(*digitado, mais=(), arquivo=pdf):
        respostas[:] = digitado
        codigo = cli.main([str(arquivo), *map(str, mais)])
        assert not respostas
        return codigo
    return _usar


def outro_livro(tmp_path):
    return criar_pdf(tmp_path / "outro.pdf", [[T(72, 100, FRASE)]])


def test_troca_a_pasta_na_tela_e_lembra(usar, padrao, tmp_path, gerar_falso, capsys):
    novo = tmp_path / "Meus Livros"
    assert usar("p", str(novo), "") == 0
    tela = capsys.readouterr().out
    assert f"Pasta: {padrao / 'livro'}" in tela and f"Pasta: {novo / 'livro'}" in tela and "[p]" in tela
    assert len(list((novo / "livro").glob("*.mp3"))) == 2 and not padrao.exists()
    feitos = gerar_falso.chamadas
    assert usar("") == 0 and gerar_falso.chamadas == feitos  # o mesmo livro continua lá
    assert usar("", arquivo=outro_livro(tmp_path)) == 0 and (novo / "outro").is_dir()  # e o próximo vai para lá


def test_saida_na_linha_de_comando_tambem_e_lembrada(usar, padrao, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    usar("", mais=["--saida", "relativa"])
    monkeypatch.chdir("/")
    usar("q", mais=["--descrever"])
    assert not padrao.exists() and (tmp_path / "relativa" / "livro").is_dir()


def test_cada_livro_continua_na_pasta_dele(usar, tmp_path, gerar_falso, padrao):
    usar("", mais=["--saida", tmp_path / "a"])
    usar("", mais=["--saida", tmp_path / "b"], arquivo=outro_livro(tmp_path))
    feitos = gerar_falso.chamadas
    usar("")
    assert gerar_falso.chamadas == feitos and not (tmp_path / "b" / "livro").exists()


def test_mudar_um_livro_pronto_leva_tudo(usar, tmp_path, padrao, gerar_falso):
    usar("")
    roteiro = next((padrao / "livro" / "roteiro").glob("01*.txt"))
    roteiro.write_text("Minha edição.")
    usar("p", str(tmp_path / "novo"), "")
    assert (tmp_path / "novo" / "livro" / "roteiro" / roteiro.name).read_text() == "Minha edição."
    assert gerar_falso.chamadas == 3 and not (padrao / "livro").exists()


def test_mudar_entre_discos(usar, tmp_path, padrao, monkeypatch):
    usar("")
    original = os.rename

    def rename(de, para, **mais):
        if os.path.basename(os.fspath(de)) == "livro":
            raise OSError(18, "Invalid cross-device link")
        return original(de, para, **mais)
    monkeypatch.setattr("os.rename", rename)
    usar("p", str(tmp_path / "pendrive"), "")
    assert len(list((tmp_path / "pendrive" / "livro").glob("*.mp3"))) == 2 and not (padrao / "livro").exists()
    assert [a.name for a in (tmp_path / "pendrive").iterdir()] == ["livro"]


def test_copia_que_falha_no_meio_nao_perde_nada(usar, tmp_path, padrao, monkeypatch, pdf):
    usar("")
    pasta = pasta_do_livro(pdf, None)
    monkeypatch.setattr("os.rename", lambda *a, **k: (_ for _ in ()).throw(OSError(18, "Invalid cross-device link")))
    monkeypatch.setattr("shutil.copy2", lambda *a, **k: (_ for _ in ()).throw(OSError(28, "No space left on device")))
    with pytest.raises(DestinoRecusado):
        pasta.mover(tmp_path / "cheio")
    assert len(list((padrao / "livro").glob("*.mp3"))) == 2 and not list((tmp_path / "cheio").iterdir())


def test_destino_ocupado_ou_proibido_pergunta_de_novo(usar, tmp_path, padrao, capsys):
    (tmp_path / "ocupada" / "livro").mkdir(parents=True)
    (tmp_path / "arquivo").write_text("x")
    assert usar("p", str(tmp_path / "ocupada"), "p", str(tmp_path / "arquivo"), "p", str(padrao / "livro" / "dentro"), "p", "", "") == 0
    assert capsys.readouterr().out.count("Não mudei a pasta") == 3
    assert len(list((padrao / "livro").glob("*.mp3"))) == 2


def test_descrever_segue_a_pasta_trocada_na_tela(usar, tmp_path, padrao):
    assert usar("p", str(tmp_path / "novo"), "", "q", mais=["--descrever", "--saida", tmp_path / "velho"]) == 0
    assert (tmp_path / "novo" / "livro" / "roteiro").is_dir() and not (tmp_path / "velho" / "livro").exists()


@pytest.mark.parametrize("conteudo", ["", "[]", '{"saida": 3, "livros": []}'])
def test_lembranca_estragada_nao_atrapalha(usar, padrao, tmp_path, conteudo):
    arquivo = livro.arquivo_de_lembranca()
    arquivo.parent.mkdir(parents=True)
    arquivo.write_text(conteudo)
    assert usar("") == 0 and (padrao / "livro").is_dir()


def test_pasta_que_sumiu_volta_para_a_ultima_escolha(usar, tmp_path, padrao, pdf):
    usar("", mais=["--saida", tmp_path / "a"])
    (tmp_path / "a" / "livro").rename(tmp_path / "guardado")
    usar("", mais=["--saida", tmp_path / "b"], arquivo=outro_livro(tmp_path))
    assert pasta_do_livro(pdf, None).raiz == tmp_path / "b" / "livro"


def test_lembranca_nao_guarda_o_nome_do_livro(usar, padrao):
    usar("")
    dados = json.loads(livro.arquivo_de_lembranca().read_text())
    assert "livro.pdf" not in json.dumps(dados)
