# TomoFalante

Transforma um livro em PDF que você comprou em um audiobook, no seu computador e sem internet. Cada capítulo vira um
MP3 numerado, e o botão de avançar do player passa para o próximo.

É para uso pessoal: muitos livros nunca ganham versão em áudio, e esta ferramenta deixa quem comprou ouvir o seu.
Ela não abre livro com senha ou trava da loja (DRM) e não compartilha nada.

## Instalar

```bash
uv tool install .
tomofalante --dependencias   # diz o que falta e como instalar
```

| Programa | Para quê | De onde vem |
|---|---|---|
| Python 3.13 | Rodar a ferramenta | openSUSE |
| `uv` | Instalar a ferramenta e as bibliotecas dela | KitMagoLinux |
| Piper (`piper-tts`) | Gerar a voz | KitMagoLinux, seção programacao |
| Voz `pt_BR-faber-medium` | Voz em português | KitMagoLinux, seção programacao |
| `ffmpeg`, com suporte a MP3 | Criar os MP3 | openSUSE |
| Tesseract 5 | Ler livro escaneado | `sudo zypper install tesseract-ocr` |
| Português do Tesseract | Reconhecer acentos e palavras | `sudo zypper install tesseract-ocr-traineddata-por` |
| `pypdfium2` 5 | Ler o PDF | Vem com a ferramenta |

O Tesseract só é exigido quando o livro tem páginas escaneadas.

## Usar

```bash
tomofalante "meu livro.pdf"
```

## Desenvolver

```bash
uv run pytest
```

O que decidimos e as metas estão em `docs/superpowers/specs/`; o passo a passo da construção, em `docs/superpowers/plans/`.
