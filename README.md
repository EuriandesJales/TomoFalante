<img src="docs/imagens/banner.webp" alt="TomoFalante" width="100%">

![Python](https://img.shields.io/badge/Python_3.13-211A3D?style=flat-square&logo=python&logoColor=FFD43B)
![Linux](https://img.shields.io/badge/Linux-211A3D?style=flat-square&logo=linux&logoColor=FCC624)
[![Licença MIT](https://img.shields.io/badge/Licença-MIT-A78BFA?style=flat-square&labelColor=211A3D)](LICENSE)

# TomoFalante

Transforma um livro em PDF que você comprou em audiobook, no seu computador e sem internet.

Muitos livros nunca ganham versão em áudio. Com um comando, quem comprou o PDF pode ouvir o seu: cada
capítulo vira um MP3 numerado, e o botão de avançar do player passa para o próximo.

> **Situação:** versão 0.1.0, em validação. A primeira etapa está pronta e foi conferida com quatro livros
> reais. Descrever figuras com IA fica para a segunda etapa, ainda não construída. O andamento está no
> [CHECKLIST.md](CHECKLIST.md).

[O que faz](#o-que-ele-faz-e-o-que-não-faz) · [Instalar](#instalar) · [Usar](#usar) ·
[Figuras e equações](#figuras-equações-tabelas-e-código) · [Limites](#limites) ·
[Onde foi testado](#onde-foi-testado) · [Testar](#testar) · [Licença](#licença)

## O que ele faz e o que não faz

| Faz | Não faz |
| --- | --- |
| Acha os capítulos e deixa você corrigir a lista | Não lê EPUB nem outros formatos |
| Lê livro escaneado, com OCR em português | Não gera áudio se a leitura do escaneado sair ruim demais |
| Tira cabeçalho, rodapé e número de página | Não abre livro com senha ou trava da loja (DRM) |
| Avisa em voz alta onde há figura, equação, tabela ou código | Não descreve sozinho o que há nelas |
| Continua de onde parou, sem refazer o que está pronto | Não envia o livro nem o áudio para lugar nenhum |

É para uso pessoal, com livros que você comprou. A voz é em português do Brasil.

## Instalar

Precisa de Linux, Git e [uv](https://docs.astral.sh/uv/), que cuida do Python e das bibliotecas.

**1. A ferramenta**

```bash
git clone https://github.com/EuriandesJales/TomoFalante.git
cd TomoFalante
uv tool install .
```

**2. A voz.** Se você usou a seção `programacao` do [KitMagoLinux](https://github.com/EuriandesJales/KitMagoLinux),
ela já está instalada. Se não, estes comandos baixam o [Piper](https://github.com/OHF-Voice/piper1-gpl) e a voz, de 60 MB:

```bash
uv tool install --python 3.13 piper-tts==1.9.3
mkdir -p ~/.local/share/piper
uvx --from piper-tts==1.9.3 --python 3.13 python -m piper.download_voices --download-dir ~/.local/share/piper pt_BR-faber-medium
```

**3. Os programas do sistema**, no openSUSE:

```bash
sudo zypper install ffmpeg tesseract-ocr tesseract-ocr-traineddata-por
```

**4. Confira:**

```bash
tomofalante --dependencias
```

O que faltar aparece com a instrução para instalar. A ferramenta não instala nada sozinha. Depois disso, a
internet não é mais usada.

| Programa | Para quê |
| --- | --- |
| Python 3.13 | Rodar a ferramenta |
| `piper-tts` e a voz `pt_BR-faber-medium` | Gerar a voz |
| `ffmpeg`, com suporte a MP3 | Criar os arquivos de áudio |
| Tesseract 5, com o português | Ler livro escaneado. Só é exigido quando o livro precisa |
| `pypdfium2` 5 | Ler o PDF. Vem com a ferramenta |

## Usar

```bash
tomofalante "meu livro.pdf"
```

Ele mostra os capítulos e espera a sua decisão:

```
6 páginas. 5 capítulos para gerar:

    1  Prefácio                                                      pág. 1
    2  O primeiro comando                                            pág. 2
    3  Arquivos e pastas                                             pág. 3
    4  Permissões                                                    pág. 4
    5  Redes                                                         pág. 5
    -  Índice remissivo                                              pág. 6

  Os marcados com - ficam de fora. Edite a lista para incluir.

Pasta: /home/voce/Músicas/TomoFalante/Grimório do Terminal

[Enter] gerar   [e] editar a lista   [p] trocar a pasta   [q] sair
>
```

*Exemplo com um livro fictício.*

No fim, a pasta do livro fica assim. Abra a playlist no seu player:

```
Grimório do Terminal/
  01 - Prefácio.mp3
  02 - O primeiro comando.mp3
  ...
  Grimório do Terminal.m3u8     playlist
  roteiro/                      o que é falado, em texto
```

| Quero | Como |
| --- | --- |
| Continuar depois de parar | Rode o mesmo comando |
| Corrigir algo que soa errado | Edite o texto em `roteiro/` e rode de novo. Só aquele capítulo é refeito |
| Escolher onde criar a pasta | `p` na tela, ou `--saida PASTA` |
| Ler os textos antes de gerar o áudio | `--so-roteiro` |
| Falar mais rápido ou mais devagar | `--ritmo 0.8` é mais rápido; acima de 1, mais devagar |
| Usar outra voz do Piper, já baixada em `~/.local/share/piper` | `--voz NOME` |
| Aceitar a lista de capítulos sem perguntar | `--sim` |
| Ver todas as opções | `tomofalante --help` |

- **Pasta:** a escolha vale para os próximos livros, e cada livro continua onde está. Com `p`, o que já existe
  do livro vai junto. Com `--saida`, um livro que já existe em outro lugar começa do zero no novo, e o antigo fica intacto.
- **Voz e ritmo:** ficam lembrados em cada livro. Mudar um deles refaz todos os capítulos.
- **Tempo e espaço:** um livro de 23 horas de áudio leva cerca de 2 horas para ficar pronto, num i5 de 2019, e
  ocupa uns 650 MB.

## Figuras, equações, tabelas e código

A voz avisa que há algo ali, com uma frase curta ou a própria legenda. No roteiro, o lugar fica marcado:

```
[FALTA figura 5.23, página 100]
```

Para dizer o que deve ser falado, descreva você mesmo:

```bash
tomofalante --descrever "meu livro.pdf"
```

Ele mostra o recorte de cada uma e pergunta. As respostas são gravadas na hora: dá para sair com `q` e
continuar outro dia. No fim, ele oferece refazer só os capítulos que mudaram. A imagem aparece dentro do
terminal no kitty; nos outros, abre no visualizador do sistema.

## Limites

- Símbolos no meio da frase podem sair errados: "φ(n)" pode virar "f(n)".
- Em livro escaneado, separar código, tabela e equação do texto é menos confiável, e comandos em itálico
  podem sair trocados.
- Em página borrada, mas ainda legível, o OCR pode pular palavras sem avisar.
- PDF sem sumário depende dos títulos impressos. Confira a lista antes de gerar.

A lista completa, com as medidas, está na [conferência](docs/conferencia-etapa1.md#limites-que-ficaram).

## Onde foi testado

| Sistema | Resultado |
| --- | --- |
| openSUSE Tumbleweed | Funciona. É onde a ferramenta foi feita e conferida |
| Fedora, Arch, Debian, Ubuntu e derivados | Devem funcionar, mas não foram testados. Os nomes dos pacotes mudam |
| Alpine | Incerto: o Piper pode não ter versão para ele |
| Windows e macOS | Não foram feitos para isso nem testados |

As instruções que a ferramenta mostra quando falta um programa usam o `zypper`, do openSUSE. Nos outros,
instale os mesmos programas pelo gerenciador do seu sistema.

## Testar

```bash
uv run pytest
```

Leva poucos segundos. Os testes criam os próprios PDFs, sem trecho de livro nenhum. Um deles usa o Tesseract
de verdade e é pulado se ele não estiver instalado. Voz, imagem e player precisam de uma pessoa: o que foi
conferido à mão está na [conferência](docs/conferencia-etapa1.md).

## Estrutura

| Caminho | O que tem |
| --- | --- |
| [`src/tomofalante/`](src/tomofalante/) | A ferramenta, um arquivo por parte |
| [`tests/`](tests/) | Os testes e a fábrica de PDFs |
| [`docs/como-funciona.md`](docs/como-funciona.md) | Guia do código: o caminho de uma página até virar voz |
| [`docs/conferencia-etapa1.md`](docs/conferencia-etapa1.md) | As medidas, os defeitos corrigidos e os limites |
| [`docs/superpowers/specs/`](docs/superpowers/specs/) | O desenho: o que foi decidido e por quê |
| [`docs/superpowers/plans/`](docs/superpowers/plans/) | O plano de construção |
| [`CHECKLIST.md`](CHECKLIST.md) | O que do plano já foi feito |
| [`oraculo.toml`](oraculo.toml) | O que só uma pessoa consegue conferir |

## Licença

[MIT](LICENSE), de Euriandes Jales. Vale para a ferramenta, não para os livros nem para os áudios feitos com
ela. O Piper e a voz são instalados à parte e têm licenças próprias.

Feito com assistência de IA; a coautoria aparece nos commits.
