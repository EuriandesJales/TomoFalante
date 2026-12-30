import shutil
from dataclasses import replace

import pytest
from conftest import FRASE, TelaFalsa
from fabrica import T, criar_pdf
from tomofalante.livro import Cancelado, LivroDiferente, nome_de_arquivo


def nomes(pasta):
    return sorted(a.name for a in pasta.iterdir())


def test_livro_completo(rodar, gerar_falso):
    r = rodar()
    assert nomes(r.pasta) == ["01 - Capítulo 1.mp3", "02 - Capítulo 2.mp3", "livro.m3u8", "roteiro"]
    assert (r.pasta / "livro.m3u8").read_text().splitlines()[-1] == "02 - Capítulo 2.mp3"
    assert r.feitos == ["01 - Capítulo 1", "02 - Capítulo 2"] and r.segundos == 120
    assert dict(r.lacunas) == {"figura": 2, "código": 1} and r.falhas == {}
    assert "Bloco de código." in gerar_falso.textos[0] and gerar_falso.textos[1].endswith("Imagem.")


def test_rodar_de_novo_nao_refaz(rodar, gerar_falso):
    rodar()
    r = rodar()
    assert gerar_falso.chamadas == 2 and len(r.feitos) == 2 and r.segundos == 120


def test_mudar_o_ritmo_refaz(rodar, gerar_falso):
    rodar()
    rodar(ritmo=0.8)
    assert gerar_falso.chamadas == 4


def test_editar_um_roteiro_refaz_so_ele(rodar, gerar_falso):
    r = rodar()
    roteiro = r.pasta / "roteiro/02 - Capítulo 2.txt"
    roteiro.write_text(roteiro.read_text() + "\nFrase minha.\n")
    rodar()
    assert gerar_falso.chamadas == 3 and gerar_falso.textos[2].endswith("Frase minha.")
    assert "Frase minha." in roteiro.read_text()


def test_falha_em_um_nao_para_os_outros(rodar, gerar_falso):
    gerar_falso.falhar = {"Capítulo 1"}
    r = rodar()
    assert r.falhas == {"01 - Capítulo 1": "disco cheio"} and r.feitos == ["02 - Capítulo 2"]
    assert "01" not in (r.pasta / "livro.m3u8").read_text()
    gerar_falso.falhar = set()
    assert rodar().falhas == {} and gerar_falso.chamadas == 2


def test_so_roteiro_nao_gera_audio(rodar, gerar_falso):
    r = rodar(so_roteiro=True)
    assert gerar_falso.chamadas == 0 and nomes(r.pasta) == ["roteiro"]


def test_outro_pdf_com_o_mesmo_nome_para(rodar, gerar_falso, tmp_path):
    r = rodar()
    antes = {a: a.read_bytes() for a in r.pasta.rglob("*") if a.is_file()}
    (tmp_path / "outra").mkdir()
    outro = criar_pdf(tmp_path / "outra/livro.pdf", [[T(72, 100, FRASE)]])
    with pytest.raises(LivroDiferente):
        rodar(outro)
    assert antes == {a: a.read_bytes() for a in r.pasta.rglob("*") if a.is_file()}


def tirar_o_primeiro(lista):
    return [replace(lista[0], incluir=False), *lista[1:]]


def test_mudar_a_lista_pergunta_antes_de_trocar_roteiro_editado(rodar, gerar_falso):
    r = rodar()
    roteiro = r.pasta / "roteiro/01 - Capítulo 1.txt"
    roteiro.write_text("Minha versão.\n")
    tela = TelaFalsa(editar=tirar_o_primeiro, resposta=False)
    with pytest.raises(Cancelado):
        rodar(tela=tela)
    assert "01 - Capítulo 1" in tela.perguntas[0] and roteiro.read_text() == "Minha versão.\n"
    assert (r.pasta / "01 - Capítulo 1.mp3").exists()


def test_trocar_roteiro_editado_com_permissao_guarda_o_antigo(rodar, gerar_falso):
    r = rodar()
    (r.pasta / "roteiro/01 - Capítulo 1.txt").write_text("Minha versão.\n")
    rodar(tela=TelaFalsa(editar=tirar_o_primeiro))
    assert (r.pasta / "roteiro/01 - Capítulo 1.txt.antigo").read_text() == "Minha versão.\n"


def test_capitulo_que_sai_da_lista_leva_so_o_audio_da_ferramenta(rodar, gerar_falso):
    r = rodar()
    (r.pasta / "03 - meu.mp3").write_text("não é da ferramenta")
    r = rodar(tela=TelaFalsa(editar=tirar_o_primeiro))
    assert nomes(r.pasta) == ["01 - Capítulo 2.mp3", "03 - meu.mp3", "livro.m3u8", "roteiro"]
    assert [a for a in nomes(r.pasta / "roteiro") if a.endswith(".txt")] == ["01 - Capítulo 2.txt", "capitulos.txt"]


def test_cancelar_na_lista(rodar, gerar_falso):
    with pytest.raises(Cancelado):
        rodar(tela=TelaFalsa(editar=lambda lista: None))
    assert gerar_falso.chamadas == 0


def test_a_lista_editada_e_lembrada(rodar, gerar_falso):
    rodar(tela=TelaFalsa(editar=tirar_o_primeiro))
    vistas = []
    rodar(tela=TelaFalsa(editar=lambda lista: vistas.append(lista) or lista))
    assert [c.incluir for c in vistas[0]] == [False, True] and gerar_falso.chamadas == 1


def test_texto_em_ingles_pergunta(rodar, gerar_falso, tmp_path):
    ingles = "The network is what makes it possible for users to share files with others."
    livro = criar_pdf(tmp_path / "ingles.pdf", [[T(72, 100 + 14 * n, ingles) for n in range(9)]])
    tela = TelaFalsa(resposta=False)
    with pytest.raises(Cancelado):
        rodar(livro, tela=tela)
    assert "português" in tela.perguntas[0]


def test_livro_sem_titulos_vira_um_capitulo_so(rodar, gerar_falso, tmp_path):
    r = rodar(criar_pdf(tmp_path / "simples.pdf", [[T(72, 100, FRASE)]] * 2))
    assert r.feitos == ["01 - simples"]


def test_livro_sem_texto_nenhum(rodar, gerar_falso, tmp_path):
    r = rodar(criar_pdf(tmp_path / "vazio.pdf", [[]]), tela=TelaFalsa())
    assert r.feitos == ["01 - vazio"]


@pytest.mark.parametrize("titulo,nome", [("TCP/IP: o básico", "TCP-IP - o básico"), ("..", "sem título"), ('O "que"?\n*', "O que")])
def test_nome_de_arquivo(titulo, nome):
    assert nome_de_arquivo(titulo) == nome


def test_nome_longo_cabe_no_disco():
    assert len(nome_de_arquivo("ç" * 400).encode()) <= 200


def test_pasta_movida_continua_valendo(rodar, gerar_falso, tmp_path):
    rodar()
    shutil.move(tmp_path / "saida", tmp_path / "nova")
    rodar(saida=tmp_path / "nova")
    assert gerar_falso.chamadas == 2
