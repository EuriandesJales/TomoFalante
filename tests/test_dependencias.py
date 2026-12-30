from tomofalante import cli
from tomofalante.dependencias import conferir

VOZ = "pt_BR-faber-medium"


def test_tesseract_so_e_cobrado_com_ocr(monkeypatch):
    monkeypatch.setattr("shutil.which", lambda nome: None)
    nomes = lambda ocr: {d.nome for d in conferir(VOZ, ocr)}
    assert nomes(False) == {"piper-tts", "voz pt_BR-faber-medium", "ffmpeg"}
    assert nomes(True) - nomes(False) == {"tesseract", "português do tesseract"}


def test_diz_como_instalar(monkeypatch):
    monkeypatch.setattr("shutil.which", lambda nome: None)
    faltam = {d.nome: d.como_instalar for d in conferir(VOZ, True) if not d.ok}
    assert faltam["tesseract"] == "sudo zypper install tesseract-ocr tesseract-ocr-traineddata-por"
    assert "KitMagoLinux" in faltam["piper-tts"]


def test_voz_precisa_dos_dois_arquivos(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    pasta = tmp_path / ".local/share/piper"
    pasta.mkdir(parents=True)
    voz = lambda: next(d.ok for d in conferir(VOZ, False) if d.nome.startswith("voz"))
    (pasta / f"{VOZ}.onnx").touch()
    assert not voz()
    (pasta / f"{VOZ}.onnx.json").touch()
    assert voz()


def test_comando_sai_com_2_se_faltar(monkeypatch, capsys):
    monkeypatch.setattr("shutil.which", lambda nome: None)
    assert cli.main(["--dependencias"]) == 2
    assert "sudo zypper install" in capsys.readouterr().out
