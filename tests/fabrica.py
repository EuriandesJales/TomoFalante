"""Cria PDFs pequenos para os testes. Medidas em pontos, com origem no alto à esquerda."""
from dataclasses import dataclass

from reportlab.lib import pdfencrypt
from reportlab.lib.colors import toColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

LARGURA, ALTURA = 595, 842


@dataclass
class T:
    x: float
    y: float  # base da letra
    texto: str
    fonte: str = "Helvetica"
    tamanho: float = 11


@dataclass
class I:
    x: float
    y: float
    largura: float
    altura: float
    cor: str = "red"


@dataclass
class R:
    x: float
    y: float
    largura: float
    altura: float


def imagem(cor):
    from PIL import Image
    return ImageReader(Image.new("RGB", (40, 40), cor))


def criar_pdf(caminho, paginas, sumario=(), senha=None, girar=0):
    c = canvas.Canvas(str(caminho), pagesize=(LARGURA, ALTURA),
                      encrypt=pdfencrypt.StandardEncryption(senha) if senha else None)
    imagens = {}
    for numero, itens in enumerate(paginas, 1):
        c.bookmarkPage(f"p{numero}")
        for item in itens:
            if isinstance(item, T):
                c.setFont(item.fonte, item.tamanho)
                c.drawString(item.x, ALTURA - item.y, item.texto)
            elif isinstance(item, I):
                img = imagens.setdefault(item.cor, imagem(item.cor))
                c.drawImage(img, item.x, ALTURA - item.y - item.altura, item.largura, item.altura)
            else:
                c.setStrokeColor(toColor("black"))
                c.rect(item.x, ALTURA - item.y - item.altura, item.largura, item.altura)
        c.showPage()
    for nivel, titulo, pagina in sumario:
        c.addOutlineEntry(titulo, f"p{pagina}", nivel)
    c.save()
    return caminho
