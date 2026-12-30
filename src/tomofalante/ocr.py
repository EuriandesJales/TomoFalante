"""Tudo que fala com o Tesseract: transforma a foto de uma página em linhas de texto."""
import os
import subprocess
from collections.abc import Callable
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import replace
from pathlib import Path

from .modelo import Caixa, Linha, Pagina, TipoPagina, Trecho
from .pdf import Amostra, Documento

CORTE = 70            # confiança média abaixo disto: página ruim
MAXIMO_RUINS = 0.10   # do livro; acima disto, ele é recusado
RISCO = 30            # linha com confiança menor é traço de figura lido como letra
TINTA = "tinta"       # última linha do arquivo guardado: quanto há de tinta e quanto dela ficou fora
EM_BRANCO = 0.002     # parte da folha com tinta; menos que isto é só poeira
PULADA = 0.7          # parte da tinta fora do que foi lido: página boa fica perto de zero
OTIMA = 90            # linha longa assim só existe em página nítida
PROCESSOS = 4         # com 8 não ficou mais rápido no i5-9300HF
LADO_MAIOR = 3520     # pontos: uma folha A4 em 300 por polegada


class FalhaNoOcr(Exception):
    pass


class LeituraRuim(Exception):
    def __init__(self, paginas: list[int]):
        super().__init__(f"não consegui ler bem {len(paginas)} páginas escaneadas")
        self.paginas = paginas


def dpi_para(pagina: Pagina) -> int:
    return min(300, int(LADO_MAIOR * 72 / max(pagina.largura, pagina.altura)))


def _tesseract(png: bytes) -> str:
    ambiente = dict(os.environ, OMP_THREAD_LIMIT="1")
    fim = subprocess.run(["tesseract", "-", "-", "-l", "por", "--psm", "3", "tsv"], input=png, capture_output=True, env=ambiente)
    if fim.returncode:
        raise FalhaNoOcr(f"o Tesseract parou: {fim.stderr.decode('utf-8', 'replace').strip()[-300:]}")
    return fim.stdout.decode("utf-8", "replace")


def ler_tsv(tsv: str, pagina: Pagina, dpi: int) -> Pagina:
    escala = 72 / dpi
    grupos: dict[tuple, list[tuple[Caixa, float, str]]] = {}
    for registro in tsv.splitlines()[1:]:
        campos = registro.split("\t")
        if len(campos) < 12 or campos[0] != "5" or not campos[11].strip():
            continue
        x, y, largura, altura = (int(v) * escala for v in campos[6:10])
        grupos.setdefault(tuple(campos[1:5]), []).append((Caixa(x, y, x + largura, y + altura), float(campos[10]), campos[11].strip()))
    palavras = [p for grupo in grupos.values() for p in grupo]
    pagina.confianca = _media(palavras)
    minima = RISCO
    otimas = sum(len(grupo) >= 6 and _media(grupo) >= OTIMA for grupo in grupos.values())
    if pagina.confianca < CORTE and otimas >= 5:  # texto bom ao lado de uma figura; a foto borrada não tem linha ótima
        minima, pagina.falta_ler = CORTE, True
        pagina.confianca = _media([p for grupo in grupos.values() if _media(grupo) >= minima for p in grupo])
    pagina.linhas = [_linha(grupo) for grupo in grupos.values() if _media(grupo) >= minima]
    pagina.desenhos = []  # a foto da página inteira não é uma figura
    return pagina


def _media(palavras: list[tuple[Caixa, float, str]]) -> float:
    return round(sum(c for _, c, _ in palavras) / len(palavras), 1) if palavras else 0.0


def _linha(palavras: list[tuple[Caixa, float, str]]) -> Linha:
    alturas = sorted(c.altura for c, _, _ in palavras)
    tamanho = alturas[len(alturas) * 3 // 4]
    trechos: list[Trecho] = []
    for caixa, _, texto in palavras:
        if trechos and caixa.x0 - trechos[-1].caixa.x1 <= 2 * tamanho:
            trechos[-1] = Trecho(f"{trechos[-1].texto} {texto}", trechos[-1].caixa.unir(caixa))
        else:
            trechos.append(Trecho(texto, caixa))
    caixa = trechos[0].caixa
    for t in trechos[1:]:
        caixa = caixa.unir(t.caixa)
    return Linha(" ".join(t.texto for t in trechos), caixa, round(tamanho, 1), trechos=tuple(trechos))


def _guardada(arquivo: Path) -> bool:
    return arquivo.exists() and f"\n{TINTA}\t" in arquivo.read_text(encoding="utf-8")


def reconhecer(doc: Documento, paginas: list[Pagina], cache: Path, avisar: Callable[[int, int], None]) -> list[Pagina]:
    """Preenche as linhas das páginas. O que já foi lido fica guardado e não é lido de novo."""
    cache.mkdir(parents=True, exist_ok=True)
    arquivo = lambda p: cache / f"pagina-{p.numero:04}.tsv"
    faltam = [p for p in paginas if not _guardada(arquivo(p))]
    feitas = len(paginas) - len(faltam)
    avisar(feitas, len(paginas))

    def concluir(prontos: set[Future]) -> None:
        nonlocal feitas
        for futuro in prontos:
            pagina, amostra = andando.pop(futuro)
            tsv = futuro.result()
            lida = ler_tsv(tsv, replace(pagina), dpi_para(pagina))
            toda, fora = amostra.tinta([t.caixa for l in lida.linhas for t in l.trechos])
            provisorio = arquivo(pagina).with_suffix(".parcial")
            provisorio.write_text(f"{tsv.rstrip()}\n{TINTA}\t{toda:.4f}\t{fora:.4f}\n", encoding="utf-8")
            provisorio.replace(arquivo(pagina))
            feitas += 1
            avisar(feitas, len(paginas))

    andando: dict[Future, tuple[Pagina, Amostra]] = {}
    with ThreadPoolExecutor(PROCESSOS) as equipe:
        try:
            for p in faltam:  # só esta linha de execução usa o PDF: o PDFium não aceita duas ao mesmo tempo
                while len(andando) >= 2 * PROCESSOS:
                    concluir(wait(andando, return_when=FIRST_COMPLETED).done)
                png, amostra = doc.foto(p.numero, dpi_para(p))
                andando[equipe.submit(_tesseract, png)] = (p, amostra)
            while andando:
                concluir(wait(andando, return_when=FIRST_COMPLETED).done)
        except BaseException:
            equipe.shutdown(wait=False, cancel_futures=True)
            raise
    for p in paginas:
        tsv = arquivo(p).read_text(encoding="utf-8")
        ler_tsv(tsv, p, dpi_para(p))
        toda, fora = map(float, tsv.rstrip().rsplit("\n", 1)[1].split("\t")[1:])
        if toda < EM_BRANCO and p.confianca < CORTE:
            p.tipo = TipoPagina.VAZIA
        p.falta_ler |= toda >= EM_BRANCO and fora > PULADA
    return paginas


def avaliar(paginas: list[Pagina], total: int | None = None) -> list[int]:
    """Marca as páginas ruins. Recusa se passarem de 10% do livro, que tem `total` páginas."""
    ruins = [p for p in paginas if p.tipo is not TipoPagina.VAZIA and (p.confianca or 0) < CORTE]
    if len(ruins) > max(1 if total else 0, MAXIMO_RUINS * (total or len(paginas))):
        raise LeituraRuim([p.numero for p in ruins])
    for p in ruins:
        p.tipo = TipoPagina.ILEGIVEL
    return [p.numero for p in ruins]
