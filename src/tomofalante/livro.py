"""A sequência completa: do PDF à pasta de áudios, lembrando o que já foi feito."""
import errno
import hashlib
import json
import os
import re
import shutil
import unicodedata
from collections import Counter
from collections.abc import Iterable
from contextlib import suppress
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Protocol

from . import capitulos, ocr
from .capitulos import Capitulo, ListaInvalida
from .dependencias import Dependencia, conferir
from .exame import achar_carimbos, classificar, parece_portugues
from .lacunas import Lacuna, decorativas, ignorar_letra_fixa
from .limpeza import tamanho_do_corpo, tirar_margens
from .modelo import Caixa, Pagina, TipoPagina
from .pdf import Documento, PaginaDanificada
from .roteiro import conferir_lacunas, dividir, montar, preparar, texto_falado
from .voz import FalhaNaVoz, Faixa, gerar

VOZ = "pt_BR-faber-medium"
RITMO = 1.0
SAIDA = Path("~/Músicas/TomoFalante")
PARA_OCR = (TipoPagina.ESCANEADA, TipoPagina.QUEBRADA)


FORA = ""


class LivroDiferente(Exception):
    """A pasta de saída já pertence a outro PDF."""


class DestinoRecusado(Exception):
    """A pasta do livro não pôde ir para onde a pessoa pediu."""


class Cancelado(Exception):
    pass


class FaltaDependencia(Exception):
    def __init__(self, faltam: list[Dependencia]):
        super().__init__(", ".join(d.nome for d in faltam))
        self.faltam = faltam


@dataclass(frozen=True)
class Opcoes:
    saida: Path | None  # None: onde este livro já está, ou a última escolha, ou a padrão
    voz: str | None  # None: a última usada neste livro, ou a padrão
    ritmo: float | None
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
    def capitulos(self, lista: list[Capitulo], pasta: "Pasta", total: int) -> list[Capitulo] | None: ...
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
        self._ficar_em(raiz)
        # pdf: marca do arquivo; lista: os capítulos dos roteiros; roteiros: nome -> marca do texto gerado;
        # bases: a mesma marca, sem as descrições; audios: nome -> marca e segundos; voz e ritmo: os últimos usados
        self.estado: dict = {"pdf": None, "lista": None, "roteiros": {}, "bases": {}, "audios": {}, "voz": None, "ritmo": None}
        if self._estado.exists():
            try:
                self.estado |= json.loads(self._estado.read_text(encoding="utf-8"))
            except ValueError:
                pass  # estragado: tudo o que está na pasta passa a contar como editado

    def _ficar_em(self, raiz: Path) -> None:
        self.raiz = raiz
        self.roteiros = raiz / "roteiro"
        self.lista = self.roteiros / "capitulos.txt"
        self._estado = self.roteiros / ".estado.json"
        self._lacunas = self.roteiros / "lacunas.json"

    def mover(self, saida: Path) -> None:
        """Leva tudo o que já existe do livro para dentro de outra pasta, e lembra a escolha."""
        antes, saida = self.raiz, saida.expanduser().absolute()
        depois = saida / antes.name
        if depois != antes:
            if depois.exists():
                raise DestinoRecusado(f"já existe {depois}")
            try:
                saida.mkdir(parents=True, exist_ok=True)
                _mudar(antes, depois)
            except (OSError, shutil.Error) as erro:
                raise DestinoRecusado(getattr(erro, "strerror", None) or str(erro)) from erro
            self._ficar_em(depois)
            if antes.parent == SAIDA.expanduser():
                with suppress(OSError):  # só sai se estiver vazia
                    antes.parent.rmdir()
        lembrar(self.estado["pdf"], saida, escolhida=True)

    def salvar(self) -> None:
        escrever(self._estado, json.dumps(self.estado, ensure_ascii=False, indent=1))

    def roteiro(self, nome: str) -> Path:
        return self.roteiros / f"{nome}.txt"

    def editado(self, nome: str) -> bool:
        arquivo = self.roteiro(nome)
        return arquivo.exists() and _marca(self.texto(nome)) != self.estado["roteiros"].get(nome)

    def editados(self) -> list[str]:
        nomes = sorted(a.stem for a in self.roteiros.glob("*.txt") if re.match(r"\d+ - ", a.name))
        return [n for n in nomes if self.editado(n)]

    def texto(self, nome: str) -> str:
        return capitulos.ler_texto(self.roteiro(nome))

    def gravar_roteiro(self, nome: str, texto: str) -> None:
        escrever(self.roteiro(nome), texto)
        self.estado["roteiros"][nome] = _marca(texto)

    def lacunas(self) -> dict[str, list[Lacuna]]:
        """As lacunas de cada capítulo, na ordem do livro. Em FORA, as já respondidas de quem saiu da lista."""
        if not self._lacunas.exists():
            return {}
        try:
            dados = json.loads(self._lacunas.read_text(encoding="utf-8"))
        except ValueError as erro:
            raise Cancelado(f"o arquivo {self._lacunas} está estragado; ele guarda as suas descrições, então não mexi nele") from erro
        return {nome: [Lacuna(**(d | {"caixa": Caixa(**d["caixa"])})) for d in lista] for nome, lista in dados.items()}

    def gravar_lacunas(self, lacunas: dict[str, list[Lacuna]]) -> None:
        dados = {nome: [asdict(l) for l in lista] for nome, lista in lacunas.items()}
        escrever(self._lacunas, json.dumps(dados, ensure_ascii=False, indent=1))


def _mudar(antes: Path, depois: Path) -> None:
    if depois.is_relative_to(antes):
        raise OSError(22, "a pasta nova fica dentro da pasta do próprio livro")
    try:
        os.rename(antes, depois)
        return
    except OSError as erro:
        if erro.errno != errno.EXDEV:
            raise
    copia = depois.with_name(f".{depois.name}.parcial")  # outro disco: copia tudo antes de apagar
    shutil.rmtree(copia, ignore_errors=True)
    try:
        shutil.copytree(antes, copia)
        os.rename(copia, depois)
    except BaseException:
        shutil.rmtree(copia, ignore_errors=True)
        raise
    shutil.rmtree(antes, ignore_errors=True)


def arquivo_de_lembranca() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "tomofalante" / "pastas.json"


def _lembrancas() -> dict:
    """A última pasta escolhida e a de cada livro. O livro é guardado pela marca do arquivo, não pelo nome."""
    try:
        dados = json.loads(arquivo_de_lembranca().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        dados = None
    dados = dados if isinstance(dados, dict) else {}
    ultima, livros = dados.get("saida"), dados.get("livros")
    return {"saida": ultima if isinstance(ultima, str) else None,
            "livros": {k: v for k, v in livros.items() if isinstance(v, str)} if isinstance(livros, dict) else {}}


def lembrar(marca: str, saida: Path, escolhida: bool) -> None:
    antes = _lembrancas()
    dados = {"saida": str(saida) if escolhida else antes["saida"], "livros": antes["livros"] | {marca: str(saida)}}
    if dados != antes:
        with suppress(OSError):  # sem lembrar, a ferramenta funciona do mesmo jeito
            arquivo_de_lembranca().parent.mkdir(parents=True, exist_ok=True)
            escrever(arquivo_de_lembranca(), json.dumps(dados, ensure_ascii=False, indent=1))


def _onde(marca: str, nome: str) -> Path:
    dados = _lembrancas()
    dele = dados["livros"].get(marca)
    if dele and (Path(dele) / nome).is_dir():
        return Path(dele)
    return Path(dados["saida"]) if dados["saida"] else SAIDA


def pasta_do_livro(pdf: Path, saida: Path | None) -> Pasta:
    with pdf.open("rb") as arquivo:
        marca = hashlib.file_digest(arquivo, "sha256").hexdigest()
    nome = nome_de_arquivo(pdf.stem)
    pasta = Pasta((saida or _onde(marca, nome)).expanduser().absolute() / nome)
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
        pasta = pasta_do_livro(pdf, opcoes.saida)
        opcoes = com_voz(opcoes, pasta)
        lembrar(pasta.estado["pdf"], pasta.raiz.parent, escolhida=opcoes.saida is not None)
        if not opcoes.so_roteiro:
            exigir(conferir(opcoes.voz, com_ocr=False))
        paginas = None
        if pasta.lista.exists():
            try:
                lista = capitulos.ler(pasta.lista, doc.total)
            except ListaInvalida as erro:
                raise ListaInvalida(f"{erro}; corrija o arquivo {pasta.lista}") from erro
        else:
            paginas = _analisar(doc, pasta, opcoes, tela)
            lista = capitulos.do_sumario(doc.sumario()) or capitulos.do_texto(paginas) or [Capitulo(1, pdf.stem)]
            if not any(c.incluir for c in lista):
                lista = [Capitulo(1, pdf.stem)]
            capitulos.gravar(lista, pasta.lista)
            lista = capitulos.ler(pasta.lista, doc.total)  # o título pode mudar um pouco para caber no arquivo
            pasta.salvar()
        lista = tela.capitulos(lista, pasta, doc.total)
        if lista is None:
            raise Cancelado("nada foi gerado")
        if pasta.estado["lista"] != _lista_em_json(lista) or any(not pasta.roteiro(n).exists() for n, _ in nomear(lista)):
            novos = _montar(lista, paginas or _analisar(doc, pasta, opcoes, tela), pasta)
            ficam, saem = _edicoes(pasta, novos)
            if saem and not tela.confirmar("A lista mudou, e estes roteiros que você editou serão refeitos: "
                                           + ", ".join(saem) + ". Continuar? Uma cópia fica guardada."):
                raise Cancelado("os roteiros editados ficaram como estavam")
            _escrever_roteiros(lista, novos, pasta, ficam, saem)
        capitulos.gravar(lista, pasta.lista)
    return gerar_audios(pasta, lista, pdf.stem, opcoes, tela)


def _lista_em_json(lista: list[Capitulo]) -> list[dict]:
    return [asdict(c) for c in lista]


def exigir(lista: Iterable[Dependencia]) -> None:
    if faltam := [d for d in lista if not d.ok]:
        raise FaltaDependencia(faltam)


def _analisar(doc: Documento, pasta: Pasta, opcoes: Opcoes, tela: Tela) -> list[Pagina]:
    """Lê todas as páginas, com OCR onde precisa, e tira cabeçalhos e rodapés."""
    paginas = []
    for n in range(1, doc.total + 1):
        try:
            pagina = doc.pagina(n)
        except PaginaDanificada:
            pagina = Pagina(n, 595, 842, tipo=TipoPagina.ILEGIVEL)
        paginas.append(pagina)
        tela.andamento("Lendo o PDF", n, doc.total)
    carimbos = achar_carimbos(paginas)
    for pagina in paginas:
        if pagina.tipo is not TipoPagina.ILEGIVEL:
            pagina.tipo = classificar(replace(pagina, linhas=[l for l in pagina.linhas if id(l) not in carimbos]))
    if fotos := [p for p in paginas if p.tipo in PARA_OCR]:
        exigir(conferir(opcoes.voz, com_ocr=True) if not opcoes.so_roteiro else
                [d for d in conferir(opcoes.voz, com_ocr=True) if "tesseract" in d.nome])
        ocr.reconhecer(doc, fotos, pasta.roteiros / ".ocr" / pasta.estado["pdf"][:16], lambda feito, total: tela.andamento("Reconhecendo texto", feito, total))
        ocr.avaliar(fotos, total=doc.total)
    texto = "\n".join(l.texto for p in paginas for l in p.linhas)
    if len(texto.split()) >= 50 and not parece_portugues(texto):
        if not tela.confirmar("O texto não parece estar em português, e a voz só fala português. Continuar assim mesmo?"):
            raise Cancelado("o livro não parece estar em português")
    tirar_margens(paginas)
    ignorar_letra_fixa(paginas)
    pasta.roteiros.mkdir(parents=True, exist_ok=True)
    return paginas


@dataclass
class _Novo:
    """O roteiro que a ferramenta faria hoje para um capítulo."""
    texto: str
    base: str  # marca do texto sem as descrições, para saber se o capítulo é o mesmo
    lacunas: list[Lacuna]


def _montar(lista: list[Capitulo], paginas: list[Pagina], pasta: Pasta) -> dict[str, _Novo]:
    antigas = {l.rotulo: l for lista_ in pasta.lacunas().values() for l in lista_}
    folhas = preparar(paginas, tamanho_do_corpo(paginas), decorativas(paginas))
    pedacos = [p for c, p in zip(lista, dividir(lista, folhas)) if c.incluir]
    novos = {}
    for (nome, cap), pedaco in zip(nomear(lista), pedacos):
        base = _marca(montar(cap, pedaco, {})[0])
        texto, lacunas = montar(cap, pedaco, antigas)
        novos[nome] = _Novo(texto, base, lacunas)
    return novos


def _edicoes(pasta: Pasta, novos: dict[str, _Novo]) -> tuple[dict[str, str], list[str]]:
    """Dos roteiros editados, os que continuam valendo (nome novo -> nome antigo) e os que serão refeitos."""
    ficam, saem = {}, []
    for nome in pasta.editados():
        base = pasta.estado["bases"].get(nome)
        novo = next((n for n, r in novos.items() if r.base == base and n not in ficam), None)
        if novo:
            ficam[novo] = nome
        else:
            saem.append(nome)
    return ficam, saem


def _escrever_roteiros(lista: list[Capitulo], novos: dict[str, _Novo], pasta: Pasta, ficam: dict[str, str], saem: list[str]) -> None:
    for nome in saem:
        copia, n = pasta.roteiro(nome).with_suffix(".txt.antigo"), 1
        while copia.exists():
            n += 1
            copia = pasta.roteiro(nome).with_suffix(f".txt.antigo-{n}")
        pasta.roteiro(nome).replace(copia)
    velhos, marcas = set(pasta.estado["roteiros"]), dict(pasta.estado["roteiros"])
    textos = {nome: pasta.texto(ficam[nome]) if nome in ficam else novo.texto for nome, novo in novos.items()}
    esperando = {nome: pasta.roteiro(nome).with_suffix(".txt.novo") for nome in novos}
    for nome, arquivo in esperando.items():  # primeiro grava todos: um pode ocupar o nome de outro
        arquivo.write_text(textos[nome], encoding="utf-8")
    for nome, arquivo in esperando.items():
        arquivo.replace(pasta.roteiro(nome))
    for nome in (velhos | set(ficam.values())) - set(novos):
        pasta.roteiro(nome).unlink(missing_ok=True)
    pasta.estado["roteiros"] = {nome: marcas.get(ficam[nome]) if nome in ficam else _marca(novo.texto) for nome, novo in novos.items()}
    pasta.estado["bases"] = {nome: novo.base for nome, novo in novos.items()}
    presentes = {l.rotulo for novo in novos.values() for l in novo.lacunas}
    fora = {l.rotulo: l for lista_ in pasta.lacunas().values() for l in lista_ if (l.descricao or l.dispensada) and l.rotulo not in presentes}
    pasta.gravar_lacunas({nome: novo.lacunas for nome, novo in novos.items()} | ({FORA: list(fora.values())} if fora else {}))
    pasta.estado["lista"] = _lista_em_json(lista)
    pasta.salvar()


def com_voz(opcoes: Opcoes, pasta: Pasta) -> Opcoes:
    """O que a pessoa pediu agora, ou o que o livro já usa, ou o padrão."""
    return replace(opcoes, voz=opcoes.voz or pasta.estado["voz"] or VOZ, ritmo=opcoes.ritmo or pasta.estado["ritmo"] or RITMO)


def gerar_audios(pasta: Pasta, lista: list[Capitulo], album: str, opcoes: Opcoes, tela: Tela, so: set[int] | None = None) -> Resumo:
    """Gera o áudio que falta ou mudou, de todos ou `so` dos capítulos dados. Um que falha não impede os outros."""
    opcoes = com_voz(opcoes, pasta)
    resumo, nomes, lacunas = Resumo(pasta.raiz), nomear(lista), pasta.lacunas()
    textos = {}
    for nome, _ in nomes:
        roteiro = pasta.texto(nome)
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
    pasta.estado |= {"voz": opcoes.voz, "ritmo": opcoes.ritmo}
    pasta.salvar()
    prontos = []
    for n, (nome, cap) in enumerate(nomes, 1):
        tela.andamento("Gerando a voz", n - 1, len(nomes))
        destino = pasta.raiz / f"{nome}.mp3"
        if so is not None and n not in so:
            if nome in audios and destino.exists():
                prontos.append(nome)
            continue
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
        prontos.append(nome)
        _playlist(pasta, album, prontos)
    if prontos:
        _playlist(pasta, album, prontos)
    tela.andamento("Gerando a voz", len(nomes), len(nomes))
    return resumo


def _playlist(pasta: Pasta, album: str, feitos: list[str]) -> None:
    linhas = ["#EXTM3U"]
    for nome in feitos:
        linhas += [f"#EXTINF:{round(pasta.estado['audios'][nome]['segundos'])},{nome}", f"{nome}.mp3"]
    escrever(pasta.raiz / f"{nome_de_arquivo(album)}.m3u8", "\n".join(linhas) + "\n")
