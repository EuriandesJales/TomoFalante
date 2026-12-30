import json
import os
import shutil
import signal
import subprocess
import sys
import time

import pytest
from tomofalante.dependencias import caminho_da_voz
from tomofalante.voz import FalhaNaVoz, Faixa, gerar

VOZ = "pt_BR-faber-medium"
FAIXA = Faixa("Capítulo 1", "Livro", 1, 3)


@pytest.fixture
def programas(tmp_path, monkeypatch):
    """Troca o Piper e o ffmpeg por roteiros de shell."""
    pasta = tmp_path / "bin"
    pasta.mkdir()
    casa = tmp_path / "casa"
    modelo = casa / ".local/share/piper"
    modelo.mkdir(parents=True)
    (modelo / f"{VOZ}.onnx").touch()
    (modelo / f"{VOZ}.onnx.json").write_text(json.dumps({"audio": {"sample_rate": 22050}}))
    monkeypatch.setenv("HOME", str(casa))
    monkeypatch.setenv("PATH", f"{pasta}:{os.environ['PATH']}")

    def escrever(piper="head -c 44100 /dev/zero", ffmpeg='for a; do f="$a"; done; cat > "$f"'):
        for nome, corpo in (("piper-tts", piper), ("ffmpeg", ffmpeg)):
            (pasta / nome).write_text(f"#!/bin/sh\n{corpo}\n")
            (pasta / nome).chmod(0o755)
    return escrever


@pytest.fixture
def saida(tmp_path):
    (tmp_path / "saida").mkdir()
    return tmp_path / "saida"


def test_duracao_e_nome_final(programas, saida):
    programas()
    assert gerar("Oi.", saida / "01.mp3", FAIXA, VOZ, 1.0) == 1.0
    assert [a.name for a in saida.iterdir()] == ["01.mp3"]


def test_falha_do_ffmpeg_nao_deixa_arquivo(programas, saida):
    programas(ffmpeg='echo "No space left on device" >&2; exit 1')
    with pytest.raises(FalhaNaVoz, match="No space left"):
        gerar("Oi.", saida / "01.mp3", FAIXA, VOZ, 1.0)
    assert list(saida.iterdir()) == []


def test_falha_do_piper_com_ffmpeg_ok(programas, saida):
    programas(piper='head -c 1000 /dev/zero; echo "modelo ruim" >&2; exit 1')
    with pytest.raises(FalhaNaVoz, match="modelo ruim"):
        gerar("Oi.", saida / "01.mp3", FAIXA, VOZ, 1.0)
    assert list(saida.iterdir()) == []


def test_piper_mudo_e_falha(programas, saida):
    programas(piper="true")
    with pytest.raises(FalhaNaVoz, match="nenhum som"):
        gerar("Oi.", saida / "01.mp3", FAIXA, VOZ, 1.0)
    assert list(saida.iterdir()) == []


def test_falha_mantem_o_audio_antigo(programas, saida):
    (saida / "01.mp3").write_text("antigo")
    programas(piper="exit 1")
    with pytest.raises(FalhaNaVoz):
        gerar("Oi.", saida / "01.mp3", FAIXA, VOZ, 1.0)
    assert (saida / "01.mp3").read_text() == "antigo" and len(list(saida.iterdir())) == 1


def test_interromper_encerra_os_processos(programas, saida, tmp_path):
    programas(piper=f'echo $$ > {tmp_path}/pid; exec sleep 60')
    codigo = f"from pathlib import Path; from tomofalante.voz import *; gerar('Oi.', Path({str(saida / '01.mp3')!r}), Faixa('a','b',1,1), {VOZ!r}, 1.0)"
    filho = subprocess.Popen([sys.executable, "-c", codigo], stderr=subprocess.DEVNULL)
    for _ in range(100):
        if (tmp_path / "pid").exists() and (tmp_path / "pid").read_text().strip():
            break
        time.sleep(0.05)
    pid = int((tmp_path / "pid").read_text())
    filho.send_signal(signal.SIGINT)
    filho.wait(10)
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)
    assert list(saida.iterdir()) == []


def test_texto_chega_inteiro_ao_piper(programas, saida, tmp_path):
    programas(piper=f'while [ "$1" != "-i" ]; do shift; done; cat "$2" > {tmp_path}/texto; head -c 44100 /dev/zero')
    longo = "Uma frase com acento é lida.\n" * 5000
    gerar(longo, saida / "01.mp3", FAIXA, VOZ, 1.0)
    assert (tmp_path / "texto").read_text() == longo


@pytest.mark.skipif(not (shutil.which("piper-tts") and shutil.which("ffprobe") and caminho_da_voz(VOZ).exists()), reason="sem Piper ou ffmpeg")
def test_mp3_de_verdade(saida):
    destino = saida / "01.mp3"
    d = gerar("Este é um teste.", destino, FAIXA, VOZ, 1.0)
    i = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(destino)],
                                  capture_output=True, text=True).stdout)
    assert 0.5 < d < 10 and i["streams"][0]["channels"] == 1 and i["streams"][0]["bit_rate"] == "64000"
    marcas = i["format"]["tags"]
    assert (marcas["title"], marcas["album"], marcas["track"]) == ("Capítulo 1", "Livro", "1/3")
