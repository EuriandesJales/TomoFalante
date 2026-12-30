"""Tudo que fala com o pypdfium2: linhas, desenhos, sumário e imagem das páginas."""
import ctypes
import re
import struct
import unicodedata
import zlib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import pypdfium2 as pdfium
import pypdfium2.raw as c

from .modelo import TORTO, Caixa, Desenho, ItemSumario, Linha, Pagina, Trecho

FIXA = re.compile(r"Courier|Mono|Consolas|Menlo|Typewriter", re.I)
SIMBOLO = re.compile(r"Symbol|Math|CMSY|CMMI|CMEX|WWDOC", re.I)
HIFEN = "\x02\ufffe\xad"  # como o PDFium entrega o hífen no fim da linha
ESPACO_GRANDE = 2.0  # em tamanhos de letra


class PaginaDanificada(Exception):
    """O PDFium não abre esta página, mas as outras podem estar boas."""


class PdfRecusado(Exception):
    """O arquivo não pode ser lido, e a mensagem diz por quê."""


@dataclass(frozen=True, slots=True)
class _Letra:
    texto: str
    caixa: Caixa
    tamanho: float
    fixa: bool
    simbolo: bool
    ordem: int
    depois_de_espaco: bool
    talvez_espaco: bool


class Documento:
    def __init__(self, caminho: Path):
        if not Path(caminho).is_file():
            raise PdfRecusado(f"não encontrei o arquivo {caminho}")
        try:
            self._pdf = pdfium.PdfDocument(str(caminho))
        except pdfium.PdfiumError as erro:
            if erro.err_code == c.FPDF_ERR_PASSWORD:
                raise PdfRecusado("este PDF pede senha para abrir, e o TomoFalante não abre livro protegido") from erro
            if erro.err_code == c.FPDF_ERR_SECURITY:
                raise PdfRecusado("este PDF tem uma trava que o TomoFalante não abre") from erro
            raise PdfRecusado("o arquivo não é um PDF ou está danificado") from erro
        self.total = len(self._pdf)

    def __enter__(self) -> "Documento":
        return self

    def __exit__(self, *_) -> None:
        self._pdf.close()

    def _abrir(self, numero: int) -> pdfium.PdfPage:
        try:
            return self._pdf[numero - 1]
        except pdfium.PdfiumError as erro:
            raise PaginaDanificada(f"a página {numero} está danificada") from erro

    def pagina(self, numero: int) -> Pagina:
        """As linhas e os desenhos de uma página. A primeira é a 1."""
        page = self._abrir(numero)
        try:
            largura, altura = page.get_size()
            resultado = Pagina(numero, largura, altura)
            if page.get_rotation():
                return _so_imagem(resultado)
            esquerda, _, _, topo = page.get_bbox()
            texto = page.get_textpage()
            try:
                letras, tortas = _letras(texto, esquerda, topo, resultado.caixa)
            finally:
                texto.close()
            if len(tortas) > len(letras):
                return _so_imagem(resultado)
            resultado.linhas = _linhas(letras)
            resultado.desenhos = _desenhos(page, esquerda, topo, resultado.caixa) + [Desenho(caixa, True, f"{TORTO}-{numero}") for caixa in tortas]
            return resultado
        finally:
            page.close()

    def imagem(self, numero: int, dpi: int = 300, recorte: Caixa | None = None) -> bytes:
        """PNG da página inteira em cinza, ou de um recorte em cores."""
        return self.foto(numero, dpi, recorte)[0]

    def foto(self, numero: int, dpi: int, recorte: Caixa | None = None) -> tuple[bytes, "Amostra | None"]:
        """O PNG e, da página inteira, uma versão pequena para medir a tinta."""
        page = self._abrir(numero)
        try:
            largura, altura = page.get_size()
            margens = (0, 0, 0, 0)
            if recorte:
                r = recorte.cortar(Caixa(0, 0, largura, altura))
                margens = (r.x0, altura - r.y1, largura - r.x1, r.y0)
            bitmap = page.render(scale=dpi / 72, crop=margens, grayscale=not recorte, rev_byteorder=True, prefer_bgrx=False)
            try:
                return _png(bitmap), None if recorte else _amostra(bitmap, dpi)
            finally:
                bitmap.close()
        finally:
            page.close()

    def sumario(self) -> tuple[ItemSumario, ...]:
        itens = []
        for marcador in self._pdf.get_toc():
            destino = marcador.get_dest()
            indice = destino.get_index() if destino else None
            titulo = " ".join(marcador.get_title().split())
            itens.append((marcador.level, titulo, None if indice is None or indice < 0 else indice + 1))
        return _arvore(itens)


def _so_imagem(pagina: Pagina) -> Pagina:
    """Página de lado: o texto do PDF não serve, mas o OCR lê a imagem dela."""
    pagina.desenhos = [Desenho(pagina.caixa, True, f"pagina-{pagina.numero}")]
    return pagina


def _letras(texto, esquerda: float, topo: float, folha: Caixa) -> tuple[list[_Letra], list[Caixa]]:
    letras, tortas, espaco, palpite, metade = [], [], False, False, 0
    nome, opcoes, matriz, ret = ctypes.create_string_buffer(256), ctypes.c_int(), c.FS_MATRIX(), c.FS_RECTF()
    total = texto.count_chars()
    for i in range(total):
        codigo = c.FPDFText_GetUnicode(texto, i)
        if 0xD800 <= codigo < 0xDC00:  # letra matemática vem em duas metades
            metade = codigo
            if i + 1 < total and 0xDC00 <= c.FPDFText_GetUnicode(texto, i + 1) < 0xE000:
                continue
        letra, metade = _caractere(codigo, metade), 0
        if letra and letra in HIFEN:
            letra = "-"
        if not letra or letra.isspace():
            if c.FPDFText_IsGenerated(texto, i) == 1:
                palpite = True  # o PDFium supôs um espaço: vale se houver alguma distância
            else:
                espaco = True
            continue
        if c.FPDFText_IsGenerated(texto, i) == 1 and letra != "-":
            continue
        if not c.FPDFText_GetLooseCharBox(texto, i, ret):
            continue
        torta = abs((c.FPDFText_GetCharAngle(texto, i) + 0.1) % 6.2832) > 0.2
        caixa = Caixa(ret.left - esquerda, topo - ret.top, ret.right - esquerda, topo - ret.bottom)
        if caixa.cortar(folha).area <= 0:
            continue
        if torta:
            tortas.append(caixa)
            continue
        c.FPDFText_GetFontInfo(texto, i, nome, 256, opcoes)
        fonte = nome.value.decode("utf-8", "replace")
        escala = abs(matriz.d) if c.FPDFText_GetMatrix(texto, i, matriz) else 1.0
        letras.append(_Letra(letra, caixa, c.FPDFText_GetFontSize(texto, i) * escala,
                             bool(opcoes.value & 1) or bool(FIXA.search(fonte)), bool(SIMBOLO.search(fonte)), i, espaco, palpite))
        espaco = palpite = False
    return letras, tortas


def _caractere(codigo: int, metade: int) -> str:
    if 0xDC00 <= codigo < 0xE000 and metade:
        codigo = 0x10000 + (metade - 0xD800) * 0x400 + codigo - 0xDC00
    if 0xD800 <= codigo < 0xE000:
        return "\ufffd"
    letra = chr(codigo) if 0 < codigo < 0x110000 else ""
    return unicodedata.normalize("NFKC", letra) if 0x1D400 <= codigo < 0x1D800 else letra  # 𝑥 é um x para a voz


def _linhas(letras: list[_Letra]) -> list[Linha]:
    """Junta as letras pela altura. O PDF pode desenhar o texto em qualquer ordem."""
    corridas: list[list[_Letra]] = []
    for letra in letras:
        anterior = corridas[-1][-1] if corridas else None
        if anterior and _mesma_altura(anterior.caixa, letra.caixa) and letra.caixa.x0 >= anterior.caixa.x0 - 1:
            corridas[-1].append(letra)
        else:
            corridas.append([letra])
    grupos: list[tuple[Caixa, list[_Letra]]] = []
    for corrida in sorted(corridas, key=lambda g: -max(l.caixa.altura for l in g)):
        caixa = _unir(corrida)
        for n, (altura, grupo) in enumerate(grupos):
            if _mesma_altura(altura, caixa):
                grupo.extend(corrida)
                break
        else:
            grupos.append((caixa, list(corrida)))
    linhas = [_linha(grupo) for _, grupo in grupos]
    return sorted(linhas, key=lambda l: (l.caixa.y0 + l.caixa.y1, l.caixa.x0))


def _mesma_altura(a: Caixa, b: Caixa) -> bool:
    comum = min(a.y1, b.y1) - max(a.y0, b.y0)
    return comum >= 0.5 * min(a.altura, b.altura)


def _unir(letras: list[_Letra]) -> Caixa:
    return Caixa(min(l.caixa.x0 for l in letras), min(l.caixa.y0 for l in letras),
                 max(l.caixa.x1 for l in letras), max(l.caixa.y1 for l in letras))


def _linha(letras: list[_Letra]) -> Linha:
    letras = sorted(letras, key=lambda l: (l.caixa.x0, l.ordem))
    tamanho = Counter(round(l.tamanho, 1) for l in letras).most_common(1)[0][0]
    grupos, textos = [[letras[0]]], [letras[0].texto]
    for antes, letra in zip(letras, letras[1:]):
        vao = letra.caixa.x0 - antes.caixa.x1
        if vao > ESPACO_GRANDE * tamanho:
            grupos.append([letra])
            textos.append(letra.texto)
            continue
        seguida = letra.ordem > antes.ordem
        if (letra.depois_de_espaco and seguida) or vao > (0.1 if letra.talvez_espaco else 0.2) * tamanho:
            textos[-1] += " "
        grupos[-1].append(letra)
        textos[-1] += letra.texto
    trechos = tuple(Trecho(t, _unir(g)) for t, g in zip(textos, grupos))
    return Linha(" ".join(textos), _unir(letras), tamanho, sum(l.fixa for l in letras) > len(letras) / 2,
                 any(l.simbolo for l in letras), trechos)


def _desenhos(page, esquerda: float, topo: float, folha: Caixa) -> list[Desenho]:
    desenhos = []
    for objeto in page.get_objects(filter=[c.FPDF_PAGEOBJ_IMAGE, c.FPDF_PAGEOBJ_PATH, c.FPDF_PAGEOBJ_SHADING]):
        try:
            limites = objeto.get_bounds()
            dono = objeto.container
            while dono:  # dentro de um grupo, a posição é relativa a ele
                limites = dono.get_matrix().on_rect(*limites)
                dono = dono.container
        except pdfium.PdfiumError:
            continue
        x0, baixo, x1, alto = limites
        caixa = Caixa(x0 - esquerda, topo - alto, x1 - esquerda, topo - baixo).cortar(folha)
        if caixa.largura <= 0 and caixa.altura <= 0:
            continue
        imagem = objeto.type == c.FPDF_PAGEOBJ_IMAGE
        desenhos.append(Desenho(caixa, imagem, _marca(objeto) if imagem else "vetor"))
    return desenhos


def _marca(objeto) -> str:
    """Tamanho em pixels e em bytes: basta para reconhecer um logotipo que se repete."""
    largura, altura = objeto.get_px_size()
    return f"{largura}x{altura}-{c.FPDFImageObj_GetImageDataRaw(objeto, None, 0)}"


def _arvore(itens: list[tuple[int, str, int | None]]) -> tuple[ItemSumario, ...]:
    resultado, i = [], 0
    while i < len(itens):
        nivel, titulo, pagina = itens[i]
        fim = i + 1
        while fim < len(itens) and itens[fim][0] > nivel:
            fim += 1
        resultado.append(ItemSumario(titulo, pagina, _arvore(itens[i + 1:fim])))
        i = fim
    return tuple(resultado)


@dataclass(frozen=True)
class Amostra:
    """Um ponto de cinza a cada poucos da página."""
    pontos: bytes
    largura: int
    altura: int
    escala: float  # pontos da amostra por ponto do PDF

    def tinta(self, lidas: list[Caixa]) -> tuple[float, float]:
        """Quanto da página é tinta, e que parte dela está fora das caixas. A cor do papel não conta."""
        papel = max(range(256), key=self.pontos.count)
        marcada = bytearray(self.pontos.translate(bytes(abs(tom - papel) > 40 for tom in range(256))))
        toda = marcada.count(1)
        for c in lidas:
            x0, x1 = max(0, int(c.x0 * self.escala) - 1), min(self.largura, int(c.x1 * self.escala) + 2)
            for y in range(max(0, int(c.y0 * self.escala) - 1), min(self.altura, int(c.y1 * self.escala) + 2)):
                marcada[y * self.largura + x0:y * self.largura + x1] = bytes(max(0, x1 - x0))
        return toda / max(1, len(marcada)), marcada.count(1) / max(1, toda)


def _amostra(bitmap, dpi: int) -> Amostra:
    salto = max(1, max(bitmap.width, bitmap.height) // 700)  # basta para medir, e é rápido
    dados = memoryview(bitmap.buffer).cast("B")
    fileiras = [bytes(dados[y * bitmap.stride:y * bitmap.stride + bitmap.width:salto]) for y in range(0, bitmap.height, salto)]
    return Amostra(b"".join(fileiras), len(fileiras[0]), len(fileiras), dpi / 72 / salto)


def _png(bitmap) -> bytes:
    linha = bitmap.width * bitmap.n_channels
    dados = memoryview(bitmap.buffer).cast("B")
    cru = b"".join(b"\0" + bytes(dados[y * bitmap.stride:y * bitmap.stride + linha]) for y in range(bitmap.height))
    def bloco(tipo: bytes, corpo: bytes) -> bytes:
        return struct.pack(">I", len(corpo)) + tipo + corpo + struct.pack(">I", zlib.crc32(tipo + corpo))
    cor = {1: 0, 3: 2, 4: 6}[bitmap.n_channels]
    cabecalho = struct.pack(">IIBBBBB", bitmap.width, bitmap.height, 8, cor, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + bloco(b"IHDR", cabecalho) + bloco(b"IDAT", zlib.compress(cru, 1)) + bloco(b"IEND", b"")
