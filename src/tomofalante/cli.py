"""O comando tomofalante."""
import argparse
import sys

from .dependencias import Dependencia, conferir

VOZ = "pt_BR-faber-medium"


def mostrar_dependencias(lista: list[Dependencia]) -> bool:
    for d in lista:
        print(f"  {'ok   ' if d.ok else 'FALTA'}  {d.nome}" + ("" if d.ok else f"\n         {d.como_instalar}"))
    return all(d.ok for d in lista)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tomofalante", description="Transforma o seu livro em PDF em um audiobook.")
    parser.add_argument("--voz", default=VOZ, help=f"voz do Piper (padrão: {VOZ})")
    parser.add_argument("--dependencias", action="store_true", help="confere os programas necessários e sai")
    opcoes = parser.parse_args(argv)
    if opcoes.dependencias:
        return 0 if mostrar_dependencias(conferir(opcoes.voz, com_ocr=True)) else 2
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
