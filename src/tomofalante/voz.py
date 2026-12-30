"""Transforma texto em MP3: o Piper fala e o ffmpeg grava, ligados um no outro."""
import json
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .dependencias import caminho_da_voz

SILENCIO = "0.3"  # segundos entre as frases


class FalhaNaVoz(Exception):
    pass


@dataclass(frozen=True)
class Faixa:
    titulo: str
    album: str
    numero: int
    total: int


def gerar(texto: str, destino: Path, faixa: Faixa, voz: str, ritmo: float) -> float:
    """Grava o MP3 e devolve a duração em segundos. O nome final só aparece quando o arquivo está completo."""
    modelo = caminho_da_voz(voz)
    try:
        taxa = json.loads(Path(f"{modelo}.json").read_text(encoding="utf-8"))["audio"]["sample_rate"]
    except (OSError, ValueError, KeyError) as erro:
        raise FalhaNaVoz(f"não consegui ler a voz {voz}: {erro}") from erro
    parcial = destino.with_name(destino.name + ".parcial")
    processos: list[subprocess.Popen] = []
    with tempfile.TemporaryDirectory(prefix="tomofalante-") as pasta:
        entrada, queixas = Path(pasta, "texto.txt"), Path(pasta, "erros.txt")
        entrada.write_text(texto, encoding="utf-8")
        try:
            with queixas.open("wb") as erros:
                piper = subprocess.Popen(
                    ["piper-tts", "-m", str(modelo), "-i", str(entrada), "--output-raw", "--sentence-silence", SILENCIO, "--length-scale", str(ritmo)],
                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=erros)
                processos.append(piper)
                ffmpeg = subprocess.Popen(
                    ["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "s16le", "-ar", str(taxa), "-ac", "1", "-i", "-",
                     "-c:a", "libmp3lame", "-b:a", "64k", "-id3v2_version", "3",
                     "-metadata", f"title={faixa.titulo}", "-metadata", f"album={faixa.album}",
                     "-metadata", f"track={faixa.numero}/{faixa.total}", "-metadata", "genre=Audiobook", "-f", "mp3", str(parcial)],
                    stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=erros)
                processos.append(ffmpeg)
                recebidos = _passar(piper, ffmpeg)
                piper_ok, ffmpeg_ok = piper.wait() == 0, ffmpeg.wait() == 0
            if not (piper_ok and ffmpeg_ok):
                recado = queixas.read_text(encoding="utf-8", errors="replace").strip()[-400:]
                raise FalhaNaVoz(f"{'o ffmpeg' if piper_ok else 'o Piper'} parou: {recado or 'sem explicação'}")
            if not recebidos:
                raise FalhaNaVoz("o Piper não gerou nenhum som")
            parcial.replace(destino)
            return recebidos / 2 / taxa
        except OSError as erro:
            raise FalhaNaVoz(str(erro)) from erro
        finally:
            for processo in processos:
                if processo.poll() is None:
                    processo.kill()
                processo.wait()
            parcial.unlink(missing_ok=True)


def _passar(piper: subprocess.Popen, ffmpeg: subprocess.Popen) -> int:
    """Leva o som de um para o outro e conta os bytes, que dão a duração."""
    total = 0
    try:
        while pedaco := piper.stdout.read(65536):
            ffmpeg.stdin.write(pedaco)
            total += len(pedaco)
    except BrokenPipeError:  # o ffmpeg caiu: o motivo está nas queixas dele
        piper.kill()
        piper.wait()
        piper.returncode = 0
    finally:
        try:
            ffmpeg.stdin.close()
        except BrokenPipeError:
            pass
    return total
