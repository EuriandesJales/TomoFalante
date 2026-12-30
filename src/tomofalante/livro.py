"""A sequência completa: do PDF à pasta de áudios, lembrando o que já foi feito."""
import hashlib
import json
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Protocol

from . import capitulos, ocr
from .capitulos import Capitulo
from .dependencias import Dependencia, conferir
from .exame import classificar, parece_portugues
from .lacunas import Lacuna, decorativas, ignorar_letra_fixa
from .limpeza import tamanho_do_corpo, tirar_margens
from .modelo import Caixa, Pagina, TipoPagina
from .pdf import Documento
from .roteiro import conferir_lacunas, dividir, montar, preparar, texto_falado
from .voz import FalhaNaVoz, Faixa, gerar

PARA_OCR = (TipoPagina.ESCANEADA, TipoPagina.QUEBRADA)


class LivroDiferente(Exception):
    """A pasta de saída já pertence a outro PDF."""


class Cancelado(Exception):
    pass


class FaltaDependencia(Exception):
    def __init__(self, faltam: list[Dependencia]):
        super().__init__(", ".join(d.nome for d in faltam))
        self.faltam = faltam


@dataclass(frozen=True)
class Opcoes:
    saida: Path
    voz: str
    ritmo: float
    so_roteiro: bool = False
    sim: bool = False


@dataclass
class Resumo:
    pasta: Path
    feitos: list[str] = field(default_factory=list)
    falhas: dict[str, str] = field(default_factory=dict)
    segundos: float = 0.0
    lacunas: Counter = field(default_factory=Counter)
    ilegiveis: list[int] = field(default_factory=list)


class Tela(Protocol):
    def capitulos(self, lista: list[Capitulo], arquivo: Path, total: int) -> list[Capitulo] | None: ...
    def confirmar(self, pergunta: str) -> bool: ...
    def andamento(self, etapa: str, feito: int, total: int) -> None: ...


def nome_de_arquivo(texto: str) -> str:
    texto = re.sub(r"\s*:\s*", " - ", texto).replace("/", "-").replace("\\", "-")
    texto = "".join(" " if c.isspace() else c for c in texto if c not in '<>"|?*' and (c.isspace() or unicodedata.category(c)[0] != "C"))
    texto = " ".join(texto.split()).strip(". ")
    while len(texto.encode()) > 180:  # sobra espaço para o número e a extensão
        texto = texto[:-1]
    return texto.strip(". ") or "sem título"


def escrever(arquivo: Path, texto: str) -> None:
    """Troca o arquivo de uma vez: uma interrupção nunca deixa metade."""
    parcial = arquivo.with_name(arquivo.name + ".parcial")
    parcial.write_text(texto, encoding="utf-8")
    parcial.replace(arquivo)


def _marca(*partes: object) -> str:
    return hashlib.sha256("\0".join(map(str, partes)).encode()).hexdigest()


class Pasta:
    """Os arquivos de um livro e o que a ferramenta lembra dele."""

    def __init__(self, raiz: Path):
        self.raiz = raiz
        self.roteiros = raiz / "roteiro"
        self.lista = self.roteiros / "capitulos.txt"
        self._estado = self.roteiros / ".estado.json"
        self._lacunas = self.roteiros / "lacunas.json"
        # pdf: marca do arquivo; lista: os capítulos dos roteiros; roteiros: nome -> marca do texto gerado;
        # audios: nome -> marca e segundos
        self.estado: dict = {"pdf": None, "lista": None, "roteiros": {}, "audios": {}}
        if self._estado.exists():
            self.estado |= json.loads(self._estado.read_text(encoding="utf-8"))

    def salvar(self) -> None:
        escrever(self._estado, json.dumps(self.estado, ensure_ascii=False, indent=1))

    def roteiro(self, nome: str) -> Path:
        return self.roteiros / f"{nome}.txt"

    def editado(self, nome: str) -> bool:
        arquivo = self.roteiro(nome)
        return arquivo.exists() and _marca(arquivo.read_text(encoding="utf-8")) != self.estado["roteiros"].get(nome)

    def gravar_roteiro(self, nome: str, texto: str) -> None:
        escrever(self.roteiro(nome), texto)
        self.estado["roteiros"][nome] = _marca(texto)

    def lacunas(self) -> dict[str, list[Lacuna]]:
        """As lacunas de cada capítulo, na ordem do livro."""
        if not self._lacunas.exists():
            return {}
        dados = json.loads(self._lacunas.read_text(encoding="utf-8"))
        return {nome: [Lacuna(**(d | {"caixa": Caixa(**d["caixa"])})) for d in lista] for nome, lista in dados.items()}

    def gravar_lacunas(self, lacunas: dict[str, list[Lacuna]]) -> None:
        dados = {nome: [asdict(l) for l in lista] for nome, lista in lacunas.items()}
        escrever(self._lacunas, json.dumps(dados, ensure_ascii=False, indent=1))


def pasta_do_livro(pdf: Path, saida: Path) -> Pasta:
    pasta = Pasta(saida.expanduser() / nome_de_arquivo(pdf.stem))
    with pdf.open("rb") as arquivo:
        marca = hashlib.file_digest(arquivo, "sha256").hexdigest()
    if pasta.estado["pdf"] not in (None, marca):
        raise LivroDiferente(f"a pasta {pasta.raiz} já é de outro PDF com o mesmo nome; mude o nome do arquivo ou use --saida")
    pasta.estado["pdf"] = marca
    return pasta


def nomear(lista: list[Capitulo]) -> list[tuple[str, Capitulo]]:
    """O nome de arquivo de cada capítulo incluído, com número para manter a ordem."""
    incluidos = [c for c in lista if c.incluir]
    casas = max(2, len(str(len(incluidos))))
    return [(f"{n:0{casas}} - {nome_de_arquivo(c.titulo)}", c) for n, c in enumerate(incluidos, 1)]


def processar(pdf: Path, opcoes: Opcoes, tela: Tela) -> Resumo:
    with Documento(pdf) as doc:
        if not opcoes.so_roteiro:
            _exigir(conferir(opcoes.voz, com_ocr=False))
        pasta = pasta_do_livro(pdf, opcoes.saida)
        paginas = None
        if pasta.lista.exists():
            lista = capitulos.ler(pasta.lista, doc.total)
        else:
            paginas = _analisar(doc, pasta, opcoes, tela)
            lista = capitulos.do_sumario(doc.sumario()) or capitulos.do_texto(paginas) or [Capitulo(1, pdf.stem)]
            if not any(c.incluir for c in lista):
                lista = [Capitulo(1, pdf.stem)]
            capitulos.gravar(lista, pasta.lista)
            pasta.salvar()
        lista = tela.capitulos(lista, pasta.lista, doc.total)
        if lista is None:
            raise Cancelado("nada foi gerado")
        if pasta.estado["lista"] != _lista_em_json(lista) or any(not pasta.roteiro(n).exists() for n, _ in nomear(lista)):
            editados = [n for n in pasta.estado["roteiros"] if pasta.editado(n)]
            if editados and not tela.confirmar("A lista mudou, e estes roteiros que você editou serão refeitos: "
                                               + ", ".join(editados) + ". Continuar? Uma cópia fica guardada."):
                raise Cancelado("os roteiros editados ficaram como estavam")
            _escrever_roteiros(lista, paginas or _analisar(doc, pasta, opcoes, tela), pasta, editados)
        capitulos.gravar(lista, pasta.lista)
    return gerar_audios(pasta, lista, pdf.stem, opcoes, tela)


def _lista_em_json(lista: list[Capitulo]) -> list[dict]:
    return [asdict(c) for c in lista]


def _exigir(lista: Iterable[Dependencia]) -> None:
    if faltam := [d for d in lista if not d.ok]:
        raise FaltaDependencia(faltam)


def _analisar(doc: Documento, pasta: Pasta, opcoes: Opcoes, tela: Tela) -> list[Pagina]:
    """Lê todas as páginas, com OCR onde precisa, e tira cabeçalhos e rodapés."""
    paginas = []
    for n in range(1, doc.total + 1):
        pagina = doc.pagina(n)
        pagina.tipo = classificar(pagina)
        paginas.append(pagina)
        tela.andamento("Lendo o PDF", n, doc.total)
    if fotos := [p for p in paginas if p.tipo in PARA_OCR]:
        _exigir(conferir(opcoes.voz, com_ocr=True) if not opcoes.so_roteiro else
                [d for d in conferir(opcoes.voz, com_ocr=True) if "tesseract" in d.nome])
        ocr.reconhecer(doc, fotos, pasta.roteiros / ".ocr", lambda feito, total: tela.andamento("Reconhecendo texto", feito, total))
        ocr.avaliar(fotos, total=doc.total)
    texto = "\n".join(l.texto for p in paginas for l in p.linhas)
    if len(texto.split()) >= 50 and not parece_portugues(texto):
        if not tela.confirmar("O texto não parece estar em português, e a voz só fala português. Continuar assim mesmo?"):
            raise Cancelado("o livro não parece estar em português")
    tirar_margens(paginas)
    ignorar_letra_fixa(paginas)
    pasta.roteiros.mkdir(parents=True, exist_ok=True)
    return paginas


def _escrever_roteiros(lista: list[Capitulo], paginas: list[Pagina], pasta: Pasta, editados: list[str]) -> None:
    for nome in editados:
        pasta.roteiro(nome).replace(pasta.roteiro(nome).with_suffix(".txt.antigo"))
    antigas = {l.rotulo: l for lista_ in pasta.lacunas().values() for l in lista_}
    folhas = preparar(paginas, tamanho_do_corpo(paginas), decorativas(paginas))
    pedacos = [p for c, p in zip(lista, dividir(lista, folhas)) if c.incluir]
    velhos, lacunas = set(pasta.estado["roteiros"]), {}
    pasta.estado["roteiros"] = {}
    for (nome, cap), pedaco in zip(nomear(lista), pedacos):
        texto, lacunas[nome] = montar(cap, pedaco, antigas)
        pasta.gravar_roteiro(nome, texto)
    for nome in velhos - set(lacunas):
        pasta.roteiro(nome).unlink(missing_ok=True)
    pasta.gravar_lacunas(lacunas)
    pasta.estado["lista"] = _lista_em_json(lista)
    pasta.salvar()


def gerar_audios(pasta: Pasta, lista: list[Capitulo], album: str, opcoes: Opcoes, tela: Tela) -> Resumo:
    """Gera o áudio que falta ou mudou. Um capítulo que falha não impede os outros."""
    resumo, nomes, lacunas = Resumo(pasta.raiz), nomear(lista), pasta.lacunas()
    textos = {}
    for nome, _ in nomes:
        roteiro = pasta.roteiro(nome).read_text(encoding="utf-8")
        conferir_lacunas(roteiro, lacunas.setdefault(nome, []))
        textos[nome] = texto_falado(roteiro, {l.rotulo: l for l in lacunas[nome]})
        abertas = [l for l in lacunas[nome] if not l.resolvida]
        resumo.lacunas.update(l.tipo for l in abertas)
        resumo.ilegiveis += [l.pagina for l in abertas if l.tipo == "página"]
    pasta.gravar_lacunas(lacunas)
    if opcoes.so_roteiro:
        return resumo
    audios = pasta.estado["audios"]
    for nome in set(audios) - set(textos):  # só apaga o que a ferramenta criou
        (pasta.raiz / f"{nome}.mp3").unlink(missing_ok=True)
        del audios[nome]
    pasta.salvar()
    for n, (nome, cap) in enumerate(nomes, 1):
        tela.andamento("Gerando a voz", n - 1, len(nomes))
        destino = pasta.raiz / f"{nome}.mp3"
        marca = _marca(textos[nome], opcoes.voz, opcoes.ritmo, album, len(nomes))
        if audios.get(nome, {}).get("marca") != marca or not destino.exists():
            try:
                segundos = gerar(textos[nome], destino, Faixa(cap.titulo, album, n, len(nomes)), opcoes.voz, opcoes.ritmo)
            except FalhaNaVoz as erro:
                resumo.falhas[nome] = str(erro)
                continue
            audios[nome] = {"marca": marca, "segundos": segundos}
            pasta.salvar()
        resumo.feitos.append(nome)
        resumo.segundos += audios[nome]["segundos"]
        _playlist(pasta, album, resumo.feitos)
    tela.andamento("Gerando a voz", len(nomes), len(nomes))
    return resumo


def _playlist(pasta: Pasta, album: str, feitos: list[str]) -> None:
    linhas = ["#EXTM3U"]
    for nome in feitos:
        linhas += [f"#EXTINF:{round(pasta.estado['audios'][nome]['segundos'])},{nome}", f"{nome}.mp3"]
    escrever(pasta.raiz / f"{nome_de_arquivo(album)}.m3u8", "\n".join(linhas) + "\n")
