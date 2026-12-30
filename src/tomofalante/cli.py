"""O comando tomofalante: opções, perguntas e mensagens."""
import argparse
import os
import shlex
import subprocess
import sys
import tempfile
from collections import Counter
from dataclasses import replace
from pathlib import Path

from . import capitulos
from .capitulos import Capitulo, ListaInvalida
from .dependencias import Dependencia, conferir
from .descrever import Acao, Pedido, Resposta, percorrer
from .livro import SAIDA, VOZ, Cancelado, DestinoRecusado, FaltaDependencia, LivroDiferente, Opcoes, Pasta, Resumo, com_voz, exigir, gerar_audios, pasta_do_livro, processar
from .ocr import FalhaNoOcr, LeituraRuim
from .pdf import Documento, PaginaDanificada, PdfRecusado

PLURAL = {"código": "códigos", "equação": "equações", "figura": "figuras", "tabela": "tabelas", "página": "páginas ilegíveis"}


class Terminal:
    """Conversa com a pessoa pelo terminal."""

    def __init__(self, sim: bool):
        self.sim = sim
        self.vivo = sys.stdout.isatty()

    def capitulos(self, lista: list[Capitulo], pasta: Pasta, total: int) -> list[Capitulo] | None:
        while True:
            marcados = sum(c.incluir for c in lista)
            print(f"\n{total} páginas. {_quantos(marcados, 'capítulo', 'capítulos')} para gerar:\n")
            n = 0
            for c in lista:
                n += c.incluir
                print(f"  {n if c.incluir else '-':>3}  {c.titulo[:60]:<60}  pág. {c.pagina}")
            if marcados < len(lista):
                print("\n  Os marcados com - ficam de fora. Edite a lista para incluir.")
            print(f"\nPasta: {pasta.raiz}")
            if self.sim:
                return lista
            resposta = self._perguntar("\n[Enter] gerar   [e] editar a lista   [p] trocar a pasta   [q] sair\n> ")
            if resposta in ("q", None):
                return None
            if resposta == "":
                return lista
            if resposta == "p":
                self._trocar_pasta(pasta)
            if resposta == "e":
                abrir_editor(pasta.lista)
                try:
                    lista = capitulos.ler(pasta.lista, total)
                except ListaInvalida as erro:
                    print(f"\nA lista tem um erro, na {erro}." if str(erro).startswith("linha") else f"\nA lista tem um erro: {erro}.")
                    print("Escolha [e] para corrigir. Abaixo, a última lista válida.")

    def confirmar(self, pergunta: str) -> bool:
        if not sys.stdin.isatty():
            print(f"{pergunta}\nSem um terminal para perguntar, a resposta é não.")
            return False
        return self._perguntar(f"\n{pergunta} [s/N] ") in ("s", "sim")

    def andamento(self, etapa: str, feito: int, total: int) -> None:
        if self.vivo:
            print(f"\r{etapa}: {feito} de {total}\033[K", end="\n" if feito == total else "", flush=True)
        elif feito == total:
            print(f"{etapa}: {total}")

    def _trocar_pasta(self, pasta: Pasta) -> None:
        try:
            nova = input(f"\nOnde criar a pasta \"{pasta.raiz.name}\"? [Enter] deixa como está\n> ").strip().strip("'\"")
        except EOFError:
            return
        if not nova:
            return
        try:
            pasta.mover(Path(nova))
        except DestinoRecusado as erro:
            print(f"Não mudei a pasta: {erro}.")

    def _perguntar(self, pergunta: str) -> str | None:
        try:
            return input(pergunta).strip().lower()
        except EOFError:
            return None


class Pessoa:
    """Pergunta a descrição de cada lacuna a quem está no terminal."""
    origem = "pessoa"

    def __init__(self, temporaria: Path):
        self.temporaria = temporaria
        self.mostrada = None

    def descrever(self, pedido: Pedido) -> Resposta:
        lacuna = pedido.lacuna
        if self.mostrada == lacuna.rotulo:
            print("Escreva um texto que não esteja vazio nem comece com [FALTA.")
        else:
            self.mostrada = lacuna.rotulo
            print(f"\nLacuna {pedido.posicao} de {pedido.total}, {pedido.capitulo}, página {lacuna.pagina}\n{lacuna.rotulo}")
            if pedido.antes:
                print(f"Antes: {'...' if len(pedido.antes) > 200 else ''}{pedido.antes[-200:]}")
            if pedido.legenda:
                print(f"Legenda: {pedido.legenda}")
            if pedido.imagem is None:
                print("Esta página está danificada: não há imagem para mostrar.")
            else:
                mostrar_imagem(pedido.imagem, self.temporaria / f"lacuna-{pedido.posicao}.png")
        try:
            texto = input("\nDescrição, ou [Enter] pular  [n] não descrever  [e] editor  [q] sair\n> ").strip()
        except EOFError:
            return Resposta(Acao.SAIR)
        if texto.lower() == "e":
            arquivo = self.temporaria / "descricao.txt"
            arquivo.write_text("", encoding="utf-8")
            abrir_editor(arquivo)
            return Resposta(Acao.DESCREVER, arquivo.read_text(encoding="utf-8"))
        acao = {"": Acao.PULAR, "n": Acao.DISPENSAR, "q": Acao.SAIR}.get(texto.lower(), Acao.DESCREVER)
        return Resposta(acao, texto if acao is Acao.DESCREVER else "")


def mostrar_imagem(png: bytes, arquivo: Path) -> None:
    """Dentro do terminal, se for o kitty; senão, no visualizador do sistema."""
    arquivo.write_bytes(png)
    try:
        if os.environ.get("TERM") == "xterm-kitty":
            subprocess.run(["kitten", "icat", str(arquivo)])
        else:
            subprocess.Popen(["xdg-open", str(arquivo)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as erro:
        print(f"Não consegui mostrar a imagem ({erro}). Ela está em {arquivo}.")


def abrir_editor(arquivo: Path) -> None:
    editor = shlex.split(os.environ.get("EDITOR") or "nano")
    try:
        subprocess.run([*editor, str(arquivo)])
    except OSError as erro:
        print(f"Não consegui abrir o editor {editor[0]}: {erro}. Edite {arquivo} e volte aqui.")


def _quantos(n: int, um: str, varios: str) -> str:
    return f"{n} {um if n == 1 else varios}"


def faixas(paginas: list[int]) -> str:
    """[1, 2, 3, 7] vira "1 a 3, 7"."""
    grupos: list[list[int]] = []
    for p in sorted(paginas):
        if grupos and grupos[-1][-1] == p - 1:
            grupos[-1].append(p)
        else:
            grupos.append([p])
    return ", ".join(str(g[0]) if len(g) == 1 else f"{g[0]} a {g[-1]}" for g in grupos)


def mostrar_dependencias(lista: list[Dependencia]) -> bool:
    for d in lista:
        print(f"  {'ok   ' if d.ok else 'FALTA'}  {d.nome}" + ("" if d.ok else f"\n         {d.como_instalar}"))
    return all(d.ok for d in lista)


def mostrar_lacunas(lacunas: Counter) -> str:
    return ", ".join(_quantos(n, "página ilegível" if tipo == "página" else tipo, PLURAL[tipo]) for tipo, n in lacunas.most_common())


def mostrar_resumo(resumo: Resumo, so_roteiro: bool) -> None:
    print()
    if not so_roteiro:
        minutos = round(resumo.segundos / 60)
        duracao = f"{minutos // 60} h {minutos % 60:02} min" if minutos >= 60 else f"{minutos} min" if minutos else "menos de 1 min"
        print(f"{_quantos(len(resumo.feitos), 'capítulo pronto', 'capítulos prontos')}, {duracao} de áudio.")
    if resumo.lacunas:
        print(f"Ainda sem descrição: {mostrar_lacunas(resumo.lacunas)}.")
    if resumo.ilegiveis:
        print(f"Páginas que não consegui ler: {faixas(resumo.ilegiveis)}.")
    for nome, motivo in resumo.falhas.items():
        print(f"FALHOU  {nome}: {motivo}")
    if resumo.falhas:
        print("Rode o mesmo comando de novo para tentar só os que falharam.")
    print(f"Pasta: {resumo.pasta}")


def _ritmo(texto: str) -> float:
    valor = float(texto)
    if not 0.4 <= valor <= 2.5:
        raise argparse.ArgumentTypeError("use um valor entre 0.4 e 2.5")
    return valor


def _opcoes(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="tomofalante", description="Transforma o seu livro em PDF em um audiobook, no seu computador.")
    parser.add_argument("pdf", nargs="?", type=Path, help="o livro")
    parser.add_argument("--voz", help=f"voz do Piper (padrão: a última usada no livro, ou {VOZ})")
    parser.add_argument("--ritmo", type=_ritmo, help="menor fala mais rápido: 0.8 é 25%% mais rápido (padrão: o último usado no livro, ou 1.0)")
    parser.add_argument("--saida", type=Path, help=f"onde criar a pasta do livro (padrão: a última escolhida, ou {SAIDA})")
    parser.add_argument("--so-roteiro", action="store_true", help="escreve os roteiros e para antes do áudio")
    parser.add_argument("--descrever", action="store_true", help="mostra cada figura, equação, tabela ou código e pergunta o que a voz deve dizer")
    parser.add_argument("--sim", action="store_true", help="aceita a lista de capítulos sem perguntar")
    parser.add_argument("--dependencias", action="store_true", help="confere os programas necessários e sai")
    opcoes = parser.parse_args(argv)
    if not opcoes.pdf and not opcoes.dependencias:
        parser.error("diga qual é o PDF")
    return opcoes


def descrever(pdf: Path, opcoes: Opcoes, tela: Terminal) -> Resumo | None:
    """Percorre as lacunas. Devolve o resumo só se o áudio foi refeito."""
    with Documento(pdf) as doc:
        pasta = pasta_do_livro(pdf, opcoes.saida)
        if pasta.estado["lista"] is None:
            resumo = processar(pdf, replace(opcoes, so_roteiro=True), tela)
            pasta = pasta_do_livro(pdf, resumo.pasta.parent)  # a pessoa pode ter trocado a pasta
        with tempfile.TemporaryDirectory(prefix="tomofalante-") as temporaria:
            pessoa = Pessoa(Path(temporaria))
            mudou = percorrer(pasta, doc, pessoa)
    if pessoa.mostrada is None:
        print("Nenhuma lacuna aberta neste livro.")
    if not mudou:
        return None
    if pasta.estado["audios"] and not opcoes.so_roteiro:
        if tela.confirmar(f"Refazer agora o áudio de {_quantos(len(mudou), 'capítulo que mudou', 'capítulos que mudaram')}?"):
            exigir(conferir(com_voz(opcoes, pasta).voz, com_ocr=False))
            return gerar_audios(pasta, [Capitulo(**c) for c in pasta.estado["lista"]], pdf.stem, opcoes, tela, mudou)
    print("Descrições gravadas. Para levar ao áudio, rode o comando sem --descrever.")
    return None


def main(argv: list[str] | None = None) -> int:
    pedido = _opcoes(argv)
    if pedido.dependencias:
        return 0 if mostrar_dependencias(conferir(pedido.voz or VOZ, com_ocr=True)) else 2
    if pedido.descrever and not sys.stdin.isatty():
        print("Para descrever, rode num terminal: preciso perguntar.", file=sys.stderr)
        return 2
    if not pedido.sim and not sys.stdin.isatty():
        print("Sem um terminal para mostrar a lista de capítulos. Use --sim para aceitar a que for encontrada.", file=sys.stderr)
        return 2
    os.nice(10)  # o resto do computador continua respondendo
    opcoes = Opcoes(pedido.saida, pedido.voz, pedido.ritmo, pedido.so_roteiro, pedido.sim)
    tela = Terminal(pedido.sim)
    try:
        resumo = descrever(pedido.pdf, opcoes, tela) if pedido.descrever else processar(pedido.pdf, opcoes, tela)
    except KeyboardInterrupt:
        print("\nInterrompido. Rode o mesmo comando de novo: ele continua de onde parou.", file=sys.stderr)
        return 130
    except LeituraRuim as erro:
        print(f"\nParei: {erro}, e o áudio sairia com erros demais. Páginas: {faixas(erro.paginas)}.\n"
              "Tente uma cópia do livro com imagem mais nítida.", file=sys.stderr)
        return 2
    except FaltaDependencia as erro:
        print("\nFalta instalar:", file=sys.stderr)
        for d in erro.faltam:
            print(f"  {d.nome}: {d.como_instalar}", file=sys.stderr)
        return 2
    except (PdfRecusado, PaginaDanificada, LivroDiferente, Cancelado, ListaInvalida, FalhaNoOcr, OSError) as erro:
        print(f"\nParei: {erro}.", file=sys.stderr)
        return 2
    if resumo is None:
        return 0
    mostrar_resumo(resumo, pedido.so_roteiro)
    return 1 if resumo.falhas else 0


if __name__ == "__main__":
    sys.exit(main())
