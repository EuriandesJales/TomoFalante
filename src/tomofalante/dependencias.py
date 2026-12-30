"""Confere os programas externos. Não instala nada: só diz como instalar."""
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

TESSERACT = "sudo zypper install tesseract-ocr tesseract-ocr-traineddata-por"
KIT = "instale pelo KitMagoLinux: ./bootstrap.sh --secoes=programacao"
FFMPEG = "sudo zypper install ffmpeg (precisa ter suporte a MP3)"


@dataclass(frozen=True)
class Dependencia:
    nome: str
    ok: bool
    como_instalar: str


def caminho_da_voz(voz: str) -> Path:
    return Path.home() / ".local/share/piper" / f"{voz}.onnx"


def _saida(*comando: str) -> str:
    """O que o programa escreveu, ou vazio se ele não existe ou falhou."""
    if not shutil.which(comando[0]):
        return ""
    try:
        return subprocess.run(comando, capture_output=True, text=True, errors="replace", timeout=20).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def conferir(voz: str, com_ocr: bool) -> list[Dependencia]:
    modelo = caminho_da_voz(voz)
    lista = [
        Dependencia("piper-tts", bool(shutil.which("piper-tts")), KIT),
        Dependencia(f"voz {voz}", modelo.is_file() and Path(f"{modelo}.json").is_file(), KIT),
        Dependencia("ffmpeg", "libmp3lame" in _saida("ffmpeg", "-hide_banner", "-encoders"), FFMPEG),
    ]
    if com_ocr:
        idiomas = _saida("tesseract", "--list-langs").split()
        lista += [
            Dependencia("tesseract", bool(shutil.which("tesseract")), TESSERACT),
            Dependencia("português do tesseract", "por" in idiomas, TESSERACT),
        ]
    return lista
