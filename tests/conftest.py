import pytest
from fabrica import I, T, criar_pdf
from tomofalante import livro
from tomofalante.livro import Opcoes, processar

FRASE = "Este é um texto comum que fala de uma rede e do que ela faz para o usuário."


@pytest.fixture(autouse=True)
def configuracao_separada(tmp_path, monkeypatch):
    """Os testes não mexem nas escolhas de quem usa a ferramenta."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))


class TelaFalsa:
    def __init__(self, editar=None, resposta=True):
        self.editar, self.resposta, self.perguntas = editar, resposta, []

    def capitulos(self, lista, pasta, total):
        return self.editar(lista) if self.editar else lista

    def confirmar(self, pergunta):
        self.perguntas.append(pergunta)
        return self.resposta

    def andamento(self, etapa, feito, total):
        pass


@pytest.fixture
def gerar_falso(monkeypatch):
    class Gerar:
        def __init__(self):
            self.textos, self.falhar = [], set()

        @property
        def chamadas(self):
            return len(self.textos)

        def __call__(self, texto, destino, faixa, voz, ritmo):
            if faixa.titulo in self.falhar:
                raise livro.FalhaNaVoz("disco cheio")
            self.textos.append(texto)
            destino.write_text(texto)
            return 60.0
    falso = Gerar()
    monkeypatch.setattr(livro, "gerar", falso)
    monkeypatch.setattr(livro, "conferir", lambda voz, com_ocr: [])
    return falso


@pytest.fixture
def pdf(tmp_path):
    """Dois capítulos; o primeiro tem uma figura com legenda e um bloco de código."""
    return criar_pdf(tmp_path / "livro.pdf", [
        [T(72, 100, "Capítulo 1", tamanho=20), T(72, 140, FRASE), I(100, 200, 300, 200), T(72, 420, "Figura 1.1 – Um AP.", tamanho=9), T(72, 460, FRASE)],
        [T(72, 100, FRASE), T(72, 140, "ls -l", fonte="Courier"), T(72, 180, FRASE)],
        [T(72, 100, "Capítulo 2", tamanho=20), T(72, 140, FRASE), I(100, 200, 300, 200, "blue")],
    ], sumario=[(0, "Capítulo 1", 1), (0, "Capítulo 2", 3)])


@pytest.fixture
def rodar(tmp_path, pdf):
    def _rodar(arquivo=pdf, tela=None, **mais):
        opcoes = Opcoes(**{"saida": tmp_path / "saida", "voz": "v", "ritmo": 1.0, "so_roteiro": False, "sim": True, **mais})
        return processar(arquivo, opcoes, tela or TelaFalsa())
    return _rodar
