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

A ferramenta mostra os capítulos que achou e espera: `Enter` gera, `e` abre a lista para editar, `q` sai. O resultado fica
em `~/Músicas/TomoFalante/<livro>/`: um MP3 por capítulo, a playlist e a pasta `roteiro/`, com o que será falado.

- **Parou no meio?** Rode o mesmo comando. Ele continua do capítulo que faltava.
- **Algo soa errado?** Corrija o texto em `roteiro/` e rode de novo. Só aquele capítulo é refeito.
- **Figura, equação, tabela ou código:** a voz avisa, e o lugar fica marcado no roteiro como `[FALTA ...]`. Para dizer o que
  deve ser falado ali, use `--descrever`: ele mostra cada recorte e pergunta. Dá para sair e continuar outro dia.

| Opção | O que faz |
|---|---|
| `--descrever` | Mostra cada lacuna e pergunta a descrição |
| `--so-roteiro` | Escreve os roteiros e para antes do áudio |
| `--voz NOME` | Usa outra voz do Piper |
| `--ritmo 0.8` | Fala mais rápido; acima de 1, mais devagar |
| `--saida PASTA` | Cria a pasta do livro em outro lugar |
| `--sim` | Aceita a lista de capítulos sem perguntar |
| `--dependencias` | Confere os programas necessários |

A voz e o ritmo ficam lembrados em cada livro. Mudar um deles refaz todos os capítulos.

Um livro de 23 horas leva cerca de 2 horas para ficar pronto e ocupa uns 650 MB. Os limites conhecidos estão em
[docs/conferencia-etapa1.md](docs/conferencia-etapa1.md).

## Testar

```bash
uv run pytest
```

Leva poucos segundos. Os testes criam os próprios PDFs. Um deles usa o Tesseract de verdade e é pulado se ele não existir.

## Estrutura

```
src/tomofalante/   a ferramenta, um arquivo por parte
tests/             testes e a fábrica de PDFs
docs/              desenho, plano e conferência
CHECKLIST.md       o que do plano já foi feito
```

O que decidimos e as metas estão em `docs/superpowers/specs/`; o passo a passo da construção, em `docs/superpowers/plans/`.

## Licença

[MIT](LICENSE). Vale para a ferramenta, não para os livros nem para os áudios feitos com ela.
