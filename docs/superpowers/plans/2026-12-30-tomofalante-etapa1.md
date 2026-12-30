# TomoFalante, etapa 1: plano de construção

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** o comando `tomofalante livro.pdf` cria uma pasta com um MP3 por capítulo, playlist e roteiros editáveis.

**Architecture:** o PDF vira páginas com linhas posicionadas (do próprio PDF ou do OCR). As linhas são limpas, separadas em texto e lacunas, e viram um roteiro por capítulo. O áudio é gerado só a partir do roteiro, e um arquivo de estado permite continuar de onde parou.

**Tech Stack:** Python 3.13, `uv`, `pypdfium2`, Tesseract 5, `piper-tts`, `ffmpeg`. Nos testes: `pytest` e `reportlab`.

**Spec:** `docs/superpowers/specs/2026-12-30-tomofalante-etapa1-design.md` (objetivos, decisões e métricas)

**Situação:** construída em 2026-12-30. O Euriandes ouviu e aprovou os trechos.

## Global Constraints

- Python 3.13. Única biblioteca de execução: `pypdfium2` 5. Versões fixadas em `uv.lock`.
- Nada do livro sai do computador. O código não faz nenhum acesso à internet.
- A ferramenta não instala nada sozinha: mostra o comando.
- PDF que pede senha é recusado. Não há código para contornar senha ou DRM.
- Livro, roteiro e áudio nunca entram no repositório. Testes usam PDFs criados por eles mesmos, sem trechos de livros.
- Mensagens, nomes e documentação em português simples.
- Programas externos são chamados com lista de argumentos, nunca com `shell=True`.
- Voz padrão `pt_BR-faber-medium`; MP3 mono de 64 kbps; saída em `~/Músicas/TomoFalante/<livro>/`.
- Commits locais ao fim de cada tarefa, na branch atual. Sem push. Adicionar arquivos pelo caminho.

## Review Focus

1. **Título com `/`, `:` ou muito longo:** o arquivo é criado com nome válido (Tarefa 10).
2. **Dois livros diferentes com o mesmo nome de arquivo:** a ferramenta avisa e para, sem misturar as pastas (Tarefa 10).
3. **Ctrl+C ou disco cheio no meio de um capítulo:** não sobra MP3 com nome final nem processo rodando (Tarefa 9).
4. **Sumário com dois capítulos na mesma página, fora de ordem ou sem destino:** nenhum trecho repetido ou perdido (Tarefas 5 e 8).
5. **Capítulo só com figuras:** gera um áudio curto com o título e os avisos, sem erro (Tarefa 8).

## Arquivos

| Arquivo | Responsabilidade |
|---|---|
| `pyproject.toml`, `uv.lock`, `.gitignore`, `README.md` | Projeto, dependências e uso |
| `src/tomofalante/modelo.py` | Tipos usados por todos |
| `src/tomofalante/dependencias.py` | Conferir programas externos |
| `src/tomofalante/pdf.py` | Tudo que fala com o `pypdfium2` |
| `src/tomofalante/exame.py` | Tipo de cada página e idioma |
| `src/tomofalante/ocr.py` | Tudo que fala com o Tesseract |
| `src/tomofalante/capitulos.py` | Achar, gravar e ler a lista de capítulos |
| `src/tomofalante/limpeza.py` | Margens, colunas, parágrafos e notas |
| `src/tomofalante/lacunas.py` | Separar código, equação, tabela e figura do texto |
| `src/tomofalante/roteiro.py` | Montar o roteiro e o texto falado |
| `src/tomofalante/voz.py` | Piper e `ffmpeg` |
| `src/tomofalante/descrever.py` | Fila de lacunas e a interface de quem descreve |
| `src/tomofalante/livro.py` | Pasta, estado e sequência completa |
| `src/tomofalante/cli.py` | Terminal: opções, perguntas e mensagens |
| `tests/fabrica.py` | Criar PDFs de teste |

---

### Task 1: Base do projeto e dependências

**Files:** Create `pyproject.toml`, `.gitignore`, `README.md`, `src/tomofalante/{__init__,dependencias,cli}.py`; Test `tests/test_dependencias.py`

**Interfaces — Produces:**
- `Dependencia(nome: str, ok: bool, como_instalar: str)`
- `conferir(voz: str, com_ocr: bool) -> list[Dependencia]`
- `cli.main(argv: list[str] | None = None) -> int`; comando instalado `tomofalante`

- [x] **Step 1:** criar o projeto. `pyproject.toml` com `requires-python = ">=3.13"`, layout `src`, comando `tomofalante = "tomofalante.cli:main"`, grupo `dev` com `pytest` e `reportlab`. `.gitignore` com `*.pdf`, `*.mp3`, `*.wav`, `*.m3u8`, `roteiro/`, `.venv/`, `__pycache__/`.
- [x] **Step 2:** escrever os testes que falham.

```python
def test_tesseract_so_e_cobrado_com_ocr(monkeypatch):
    monkeypatch.setattr("shutil.which", lambda nome: None)
    nomes = lambda ocr: {d.nome for d in conferir("pt_BR-faber-medium", ocr)}
    assert nomes(False) == {"piper-tts", "voz pt_BR-faber-medium", "ffmpeg"}
    assert nomes(True) - nomes(False) == {"tesseract", "português do tesseract"}

def test_diz_como_instalar(monkeypatch):
    monkeypatch.setattr("shutil.which", lambda nome: None)
    faltam = {d.nome: d.como_instalar for d in conferir("pt_BR-faber-medium", True) if not d.ok}
    assert faltam["tesseract"] == "sudo zypper install tesseract-ocr tesseract-ocr-traineddata-por"
    assert "KitMagoLinux" in faltam["piper-tts"]
```

- [x] **Step 3:** `uv run pytest tests/test_dependencias.py`. Esperado: falha por módulo inexistente.
- [x] **Step 4:** implementar. A voz existe quando há `.onnx` e `.onnx.json` em `~/.local/share/piper`. O português é conferido com `tesseract --list-langs`. `ffmpeg` só está ok se `ffmpeg -encoders` listar `libmp3lame`. `tomofalante --dependencias` mostra a lista e sai com 0, ou 2 se faltar algo.
- [x] **Step 5:** README com o objetivo, uso pessoal, instalação (`uv tool install .`), exemplo de uso e a tabela de dependências do documento.
- [x] **Step 6:** `uv run pytest` passa e `uv run tomofalante --dependencias` mostra o estado real da máquina. Commit.

### Task 2: Ler o PDF

**Files:** Create `src/tomofalante/modelo.py`, `src/tomofalante/pdf.py`, `tests/fabrica.py`; Test `tests/test_pdf.py`

**Interfaces — Produces** (medidas em pontos, origem no alto à esquerda):

```python
class TipoPagina(Enum): TEXTO; ESCANEADA; QUEBRADA; ILUSTRACAO; VAZIA; ILEGIVEL
@dataclass(frozen=True)
class Caixa: x0: float; y0: float; x1: float; y1: float
@dataclass(frozen=True)
class Linha:
    texto: str; caixa: Caixa; tamanho: float
    fixa: bool = False            # maioria das letras em fonte de largura fixa
    simbolo: bool = False         # tem letra de fonte de símbolos
    trechos: tuple[Caixa, ...] = ()   # partes separadas por espaço maior que 2x a letra
@dataclass(frozen=True)
class Desenho: caixa: Caixa; imagem: bool; marca: str   # marca igual = mesma imagem
@dataclass
class Pagina:
    numero: int; largura: float; altura: float
    linhas: list[Linha]; desenhos: list[Desenho]
    tipo: TipoPagina = TipoPagina.TEXTO; confianca: float | None = None
@dataclass(frozen=True)
class ItemSumario: titulo: str; pagina: int | None; filhos: tuple["ItemSumario", ...] = ()

class PdfRecusado(Exception): ...
class Documento:                  # usado com "with"
    def __init__(self, caminho: Path); total: int
    def pagina(self, numero: int) -> Pagina          # numero começa em 1
    def imagem(self, numero: int, dpi: int = 300, recorte: Caixa | None = None) -> bytes   # PNG; cinza na página inteira, colorido no recorte
    def sumario(self) -> tuple[ItemSumario, ...]
```

`fabrica.criar_pdf(caminho, paginas, sumario=(), senha=None)`: cada página é uma lista de `T(x, y, texto, fonte="Helvetica", tamanho=11)`, `I(x, y, largura, altura, cor)` e `R(x, y, largura, altura)` (retângulo vetorial). `sumario` é uma lista de `(nível, título, página)`.

- [x] **Step 1:** escrever os testes que falham.

```python
def test_linha_tem_posicao_tamanho_e_acentos(tmp_path):
    p = abrir(tmp_path, [[T(72, 100, "Capítulo de introdução", tamanho=18), T(72, 140, "ls -l /dev", fonte="Courier")]])
    a, b = p.pagina(1).linhas
    assert (a.texto, round(a.tamanho), a.fixa) == ("Capítulo de introdução", 18, False)
    assert b.fixa and a.caixa.y0 < b.caixa.y0 and round(a.caixa.x0) == 72

def test_espaco_grande_separa_trechos(tmp_path):
    p = abrir(tmp_path, [[T(72, 100, "nome"), T(300, 100, "valor")]])
    assert len(p.pagina(1).linhas[0].trechos) == 2

def test_conta_so_a_imagem_desenhada(tmp_path):   # caso do LPI Linux Pro
    p = abrir(tmp_path, [[I(0, 0, 595, 842, "red")], [I(0, 0, 595, 842, "blue")]])
    assert [len(p.pagina(n).desenhos) for n in (1, 2)] == [1, 1]

def test_senha_e_arquivo_invalido_sao_recusados(tmp_path):
    criar_pdf(tmp_path / "s.pdf", [[T(72, 100, "x")]], senha="abc")
    (tmp_path / "n.pdf").write_text("não sou um PDF")
    with pytest.raises(PdfRecusado, match="senha"): Documento(tmp_path / "s.pdf")
    with pytest.raises(PdfRecusado, match="não é um PDF"): Documento(tmp_path / "n.pdf")
```

- [x] **Step 2:** rodar e ver falhar.
- [x] **Step 3:** implementar. Tamanho da letra = `FPDFText_GetFontSize` × escala vertical de `FPDFText_GetMatrix`. Largura fixa: bit 1 das opções de `FPDFText_GetFontInfo`, ou nome com `Courier`, `Mono`, `Consolas`, `Menlo`, `Typewriter`. Símbolo: nome com `Symbol`, `Math`, `CMSY`, `CMMI`, `CMEX`, `WWDOC`. Letras entram na mesma linha quando metade da altura coincide, o que mantém expoentes na linha.
- [x] **Step 4:** `uv run pytest tests/test_pdf.py` passa.
- [x] **Step 5:** conferir a página 206 do livro de Criptografia: a linha do teorema de Euler sai inteira, com acentos e tamanho 9,5. Commit.

### Task 3: Examinar as páginas

**Files:** Create `src/tomofalante/exame.py`; Test `tests/test_exame.py`

**Interfaces — Produces:** `classificar(pagina: Pagina) -> TipoPagina`; `parece_portugues(texto: str) -> bool`

Regras iniciais:
- Pouco texto: menos de 25 letras. Com imagem cobrindo 70% da página, `ESCANEADA`; com outro desenho de 3% ou mais, `ILUSTRACAO`; senão, `VAZIA`.
- `QUEBRADA`: mais de 10% de caracteres inválidos ou de uso privado, ou mais de 30% das palavras de 3 letras ou mais sem vogal, com pelo menos 40 palavras.
- Português: pelo menos 12% das palavras em uma lista de 30 comuns (`de, a, o, que, e, do, da, em, um, para, ...`).

- [x] **Step 1:** testes que falham, um por tipo, montando `Pagina` à mão, mais estes:

```python
def test_pagina_de_comandos_nao_e_quebrada():
    assert classificar(pagina_com(["ls -l /etc/passwd", "chmod 755 script.sh"] * 30)) is TipoPagina.TEXTO

def test_idioma():
    assert parece_portugues("O sistema de arquivos é a parte que organiza os dados em um disco para o uso. " * 5)
    assert not parece_portugues("The file system is the part that organizes data on a disk for later use. " * 5)
```

- [x] **Step 2:** ver falhar, implementar, ver passar.
- [x] **Step 3:** rodar nos quatro livros. Esperado: LPI Linux Pro quase todo `ESCANEADA`; os outros quase todos `TEXTO`. Ajustar os limites se não for assim e registrar aqui o valor final. Commit.

### Task 4: OCR

**Files:** Create `src/tomofalante/ocr.py`; Test `tests/test_ocr.py`

**Interfaces — Consumes:** `Documento.imagem`, `Pagina`. **Produces:**
- `ler_tsv(tsv: str, pagina: Pagina, dpi: int) -> Pagina` (linhas e `confianca` preenchidas)
- `reconhecer(doc: Documento, paginas: list[Pagina], cache: Path, avisar: Callable[[int, int], None]) -> list[Pagina]`
- `CORTE = 70`, `MAXIMO_RUINS = 0.10`
- `avaliar(paginas: list[Pagina]) -> list[int]`: marca as ruins como `ILEGIVEL` e devolve os números; levanta `LeituraRuim(paginas: list[int])` se passarem de 10%

- [x] **Step 1:** testes que falham.

```python
def test_tsv_vira_linhas_em_pontos():
    p = ler_tsv(TSV_DUAS_LINHAS, vazia(1), dpi=300)      # palavra em x=300 px
    assert [l.texto for l in p.linhas] == ["Conta de usuário", "O comando useradd"]
    assert p.linhas[0].caixa.x0 == 72 and p.confianca == 90

@pytest.mark.parametrize("ruins,para", [(1, False), (2, True)])
def test_recusa_acima_de_dez_por_cento(ruins, para):
    ps = [com_confianca(n, 40 if n <= ruins else 92) for n in range(1, 11)]
    if para:
        with pytest.raises(LeituraRuim) as e: avaliar(ps)
        assert e.value.paginas == [1, 2]
    else:
        assert avaliar(ps) == [1] and ps[0].tipo is TipoPagina.ILEGIVEL

def test_nao_repete_pagina_guardada(tmp_path, tesseract_falso):
    reconhecer(doc, paginas, tmp_path, lambda *_: None); reconhecer(doc, paginas, tmp_path, lambda *_: None)
    assert tesseract_falso.chamadas == len(paginas)
```

- [x] **Step 2:** ver falhar.
- [x] **Step 3:** implementar com `tesseract - - -l por --psm 3 tsv`, imagem pela entrada padrão, 4 processos ao mesmo tempo e `OMP_THREAD_LIMIT=1`. O cache é um TSV por página, gravado com nome provisório e renomeado. Página sem nenhuma palavra tem confiança 0, exceto se a imagem for quase toda branca, que vira `VAZIA`.
- [x] **Step 4:** testes passam. Um teste com o Tesseract de verdade é pulado se ele não estiver instalado.
- [x] **Step 5:** usar 4 processos (8 não foi mais rápido). Medir 16 páginas do LPI Linux Pro com o modelo instalado e com o `tessdata_best`, em tempo e em letras certas em 3 páginas transcritas à mão fora do repositório. Levar os números ao Euriandes se o `tessdata_best` acertar mais e ficar abaixo de 1 s por página. Registrar no documento. Commit.

### Task 5: Capítulos

**Files:** Create `src/tomofalante/capitulos.py`; Test `tests/test_capitulos.py`

**Interfaces — Produces:**
- `Capitulo(pagina: int, titulo: str, parte: str | None = None, incluir: bool = True)`
- `do_sumario(itens: tuple[ItemSumario, ...]) -> list[Capitulo]`
- `do_texto(paginas: list[Pagina]) -> list[Capitulo]`
- `gravar(lista: list[Capitulo], arquivo: Path)`, `ler(arquivo: Path, total: int) -> list[Capitulo]` (levanta `ListaInvalida` com o número da linha)

Regras:
- `TITULO` = começa com capítulo, tópico, apêndice, unidade, aula ou lição, sem diferenciar maiúsculas.
- Item com algum filho direto que case com `TITULO` é uma parte: os filhos viram capítulos, e o nome dela vai para `parte` do primeiro. Os outros itens são capítulos, sem descer nos filhos. Se só existe um item no topo e ele tem filhos, começar pelos filhos.
- Itens sem destino são ignorados. A lista é ordenada por página, mantendo a ordem original no empate.
- Se o primeiro capítulo não começa na página 1, entra "Abertura", desmarcada, na página 1.
- Desmarcados: capa, folha de rosto, sumário, índice, table of contents, créditos, referências, bibliografia.
- Pelo texto: linha que case com `TITULO` seguida de número e com letra 1,2 vez maior que a do corpo, ou qualquer linha 1,6 vez maior no terço de cima da página. Página com três ou mais títulos é o sumário impresso e não conta.
- Formato de `capitulos.txt`: `[x] 39 | Capítulo 02 Técnicas clássicas | PARTE 1: CIFRAS SIMÉTRICAS`. A terceira coluna é opcional, `[ ]` desmarca, e linha com `#` é comentário.

- [x] **Step 1:** testes que falham.

```python
def test_capitulos_dentro_de_partes():
    s = (I("Capítulo 01 Introdução", 24, (I("1.1 CONCEITOS", 25),)),
         I("PARTE 1: CIFRAS", 39, (I("Capítulo 02 Técnicas", 39), I("Capítulo 03 Blocos", 64))),
         I("Índice remissivo", 560))
    r = do_sumario(s)
    assert [(c.pagina, c.titulo, c.parte, c.incluir) for c in r] == [
        (1, "Abertura", None, False), (24, "Capítulo 01 Introdução", None, True),
        (39, "Capítulo 02 Técnicas", "PARTE 1: CIFRAS", True), (64, "Capítulo 03 Blocos", None, True),
        (560, "Índice remissivo", None, False)]

def test_sem_destino_e_fora_de_ordem():
    r = do_sumario((I("Capítulo 2", 30), I("Capítulo 1", 1), I("Capítulo 3", None)))
    assert [c.titulo for c in r] == ["Capítulo 1", "Capítulo 2"]

def test_lista_vai_e_volta(tmp_path):
    gravar(LISTA, tmp_path / "c.txt"); assert ler(tmp_path / "c.txt", total=600) == LISTA

@pytest.mark.parametrize("linha", ["[x] 900 | Longe", "[x] abc | Nada", "capítulo solto"])
def test_lista_errada_diz_a_linha(tmp_path, linha):
    (tmp_path / "c.txt").write_text("[x] 1 | Um\n" + linha)
    with pytest.raises(ListaInvalida, match="linha 2"): ler(tmp_path / "c.txt", total=600)
```

Também: `do_texto` acha "Capítulo 1" e "Capítulo 2" em letra grande e ignora a página de sumário impresso.

- [x] **Step 2:** ver falhar, implementar, ver passar.
- [x] **Step 3:** conferir nos livros: Pentest com 24 capítulos, o primeiro na página 15; Criptografia com os capítulos 00 a 20. Commit.

### Task 6: Limpeza do texto

**Files:** Create `src/tomofalante/limpeza.py`; Test `tests/test_limpeza.py`

**Interfaces — Produces:**
- `tirar_margens(paginas: list[Pagina]) -> None` (altera as páginas)
- `ordenar_colunas(pagina: Pagina) -> None`
- `separar_notas(pagina: Pagina, corpo: float) -> list[Linha]` (tira da página e devolve)
- `tamanho_do_corpo(paginas: list[Pagina]) -> float` (o mais comum, pesado por letras)
- `juntar(linhas: list[Linha]) -> list[str]` (parágrafos)
- `para_ouvir(texto: str) -> str`

Regras:
- Margem: linha nos 8% de cima ou de baixo que, com os números trocados por `#`, aparece em 3 páginas ou mais, ou que é só um número.
- Duas colunas: uma faixa vertical vazia perto do centro em 60% das linhas, com 5 linhas ou mais de cada lado. Linha de largura inteira separa blocos.
- Nota: linhas do pé da página com letra até 0,9 do corpo, a primeira começando com número ou asterisco.
- Parágrafo novo: recuo, espaço vertical maior que o normal, mudança de tamanho, ou marcador de lista. Texto que atravessa a página continua se a linha anterior não termina em `.!?:;` e a seguinte começa com minúscula.
- `para_ouvir`: endereço vira "link", e caracteres das categorias `So`, `Cf`, `Co` e `Cc` saem.

- [x] **Step 1:** testes que falham.

```python
def test_margens_somem_e_corpo_fica():
    ps = [pagina(n, [(20, f"Capítulo 8 / Teoria {n}"), (400, "Texto do corpo."), (830, str(n))]) for n in range(1, 6)]
    tirar_margens(ps)
    assert all([l.texto for l in p.linhas] == ["Texto do corpo."] for p in ps)

def test_palavra_cortada_e_paragrafo():
    assert juntar(linhas("o teorema de Fermat preva-", "lece. Porém, vale para", "qualquer inteiro.")) == [
        "o teorema de Fermat prevalece. Porém, vale para qualquer inteiro."]

def test_coluna_esquerda_antes_da_direita():
    p = duas_colunas(esquerda=["e1", "e2", "e3", "e4", "e5"], direita=["d1", "d2", "d3", "d4", "d5"])
    ordenar_colunas(p)
    assert " ".join(l.texto for l in p.linhas) == "e1 e2 e3 e4 e5 d1 d2 d3 d4 d5"

def test_para_ouvir():
    assert para_ouvir("Veja https://lpi.org/x agora ✔") == "Veja link agora"
```

Também: nota de rodapé sai do meio da frase que atravessa a página.

- [x] **Step 2:** ver falhar, implementar, ver passar. Commit.

### Task 7: Lacunas

**Files:** Create `src/tomofalante/lacunas.py`; Test `tests/test_lacunas.py`

**Interfaces — Consumes:** `Pagina`, `Linha`, `Desenho`. **Produces:**

```python
@dataclass
class Lacuna:
    rotulo: str      # "equação 8.4, página 206"; é o identificador, único no livro
    tipo: str        # "código" | "equação" | "figura" | "tabela" | "página"
    pagina: int; caixa: Caixa
    numero: str | None = None; tem_legenda: bool = False; resolvida: bool = False
    descricao: str | None = None; origem: str | None = None   # origem: "pessoa" ou "ia"
    dispensada: bool = False   # "não descrever"

def decorativas(paginas: list[Pagina]) -> set[str]                 # marcas em 5 páginas ou mais
def separar(pagina: Pagina, corpo: float, ignorar: set[str]) -> list[Linha | Lacuna]   # na ordem de leitura
```

Sem número no livro, o rótulo é "código, página 40"; do segundo em diante, "código, página 40, nº 2".

Regras:
- **Código:** linhas seguidas com `fixa`. Comando no meio de uma frase continua sendo texto.
- **Equação:** linha própria, com no máximo uma palavra de 4 letras ou mais, e com símbolo matemático (`= ≡ ≤ ≥ ∑ ∏ ∫ √ × ÷ ± ∈`), fonte de símbolos ou número final como `(8.4)`. Linhas curtas coladas nela, sem palavras, são parte da mesma equação.
- **Tabela:** 3 linhas seguidas ou mais com 2 trechos ou mais alinhados.
- **Figura:** imagem com 3% da página ou mais que não seja decorativa. Desenho vetorial só conta com uma legenda "Figura" logo acima ou abaixo, e o texto dentro dele faz parte da figura. Assim, caixas de destaque com texto continuam sendo lidas.
- **Legenda:** `^(Figura|Fig\.|Tabela|Quadro)\s+[A-Z]?\d+([.\-–]\d+)*`. Fica como texto e marca `tem_legenda`.
- **Página ilegível:** uma lacuna do tipo "página" no lugar da página inteira.

- [x] **Step 1:** testes que falham.

```python
def test_equacao_numerada():
    r = separar(pagina_206(["que sejam relativamente primos:", "af(n) ; 1(mod n) (8.4)", "Prova: a equação é verdadeira"]), 9.5, set())
    assert [x.rotulo for x in r if isinstance(x, Lacuna)] == ["equação 8.4, página 206"]
    assert [x.texto for x in r if isinstance(x, Linha)] == ["que sejam relativamente primos:", "Prova: a equação é verdadeira"]

def test_frase_com_igual_continua_texto():
    r = separar(uma_linha("Se axi mod n = axj mod n, então os valores são iguais."), 9.5, set())
    assert isinstance(r[0], Linha)

def test_codigo_em_bloco_e_comando_na_frase(): ...
    # 3 linhas em Courier: uma lacuna "código, página 1"; frase com uma palavra em Courier: texto

def test_dois_codigos_na_pagina_tem_rotulos_diferentes(): ...
    # "código, página 1" e "código, página 1, nº 2"

def test_fluxograma_vetorial_com_legenda(): ...
    # retângulos com "Início" e "Fim" e a legenda "Figura 5.23 – AP envia OK":
    # uma lacuna "figura 5.23, página 1", a legenda como texto, "Início" e "Fim" fora do texto

def test_caixa_de_destaque_e_lida(): ...
    # retângulo com frase dentro e sem legenda: nenhuma lacuna, frase mantida

def test_logotipo_repetido_e_ignorado(): ...
    # mesma imagem em 5 páginas: nenhuma lacuna
```

- [x] **Step 2:** ver falhar, implementar, ver passar.
- [x] **Step 3:** conferir a página 206 do Criptografia e a 100 do Pentest: as equações e a figura saem do texto, e nenhuma frase some. Commit.

### Task 8: Roteiro

**Files:** Create `src/tomofalante/roteiro.py`; Test `tests/test_roteiro.py`

**Interfaces — Consumes:** `Capitulo`, `Pagina`, `separar`, `juntar`, `separar_notas`, `para_ouvir`. **Produces:**
- `montar(cap: Capitulo, fim: Capitulo | None, paginas: list[Pagina], corpo: float, ignorar: set[str], antigas: dict[str, Lacuna]) -> tuple[str, list[Lacuna]]` (lacuna com `descricao` em `antigas` já entra no roteiro com esse texto)
- `texto_falado(roteiro: str, lacunas: dict[str, Lacuna]) -> str` (uma fala por linha)
- `conferir_lacunas(roteiro: str, lacunas: list[Lacuna]) -> None` (marca `resolvida` quando a linha não está mais lá)

O roteiro começa com a parte (se houver) e o título, um parágrafo por bloco, separados por linha em branco. As notas ficam no fim, depois de "Notas.". O título impresso não é repetido logo após o falado. Quando dois capítulos dividem uma página, o corte é na linha do título do segundo; se ela não for achada, a página fica inteira no primeiro.

Falas: código, "Bloco de código."; equação, "Expressão matemática." ou "Expressão matemática 8.4."; equações seguidas, "Expressões matemáticas."; com legenda, nada; sem legenda, "Imagem." ou "Tabela."; página, "Página 37, ilegível.".

- [x] **Step 1:** testes que falham.

```python
def test_falas_das_lacunas():
    r = "Título\n\nAntes:\n\n[FALTA equação 8.4, página 206]\n\nDepois.\n\n[FALTA código, página 207]"
    assert texto_falado(r, LAC) == "Título\nAntes:\nExpressão matemática 8.4.\nDepois.\nBloco de código."

def test_equacoes_seguidas_tem_um_aviso():
    r = "T\n\n[FALTA equação, página 2]\n\n[FALTA equação, página 2, nº 2]"
    assert texto_falado(r, LAC) == "T\nExpressões matemáticas."

def test_legenda_substitui_o_aviso():
    r = "T\n\n[FALTA figura 5.23, página 100]\n\nFigura 5.23 – AP envia OK."
    assert texto_falado(r, LAC) == "T\nFigura 5.23 – AP envia OK."

def test_lacuna_trocada_por_texto_fica_resolvida(): ...
    # sem a linha [FALTA equação 8.4, página 206], a lacuna 8.4 fica resolvida e as outras não

def test_descricao_sobrevive_ao_roteiro_refeito(): ...
    # montar com antigas={rótulo: Lacuna(descricao="Dois blocos ligados.")}: o texto está no roteiro, sem [FALTA

def test_dois_capitulos_na_mesma_pagina(): ...
    # texto antes do segundo título só no primeiro roteiro; depois dele, só no segundo

def test_capitulo_so_com_figuras(): ...
    # texto_falado devolve título e "Imagem.", nunca vazio
```

- [x] **Step 2:** ver falhar, implementar, ver passar. Commit.

### Task 9: Voz

**Files:** Create `src/tomofalante/voz.py`; Test `tests/test_voz.py`

**Interfaces — Produces:**
- `Faixa(titulo: str, album: str, numero: int, total: int)`
- `gerar(texto: str, destino: Path, faixa: Faixa, voz: str, ritmo: float) -> float` (duração em segundos)
- `class FalhaNaVoz(Exception)`

- [x] **Step 1:** testes que falham. Os três primeiros usam programas falsos colocados no `PATH`; o último usa Piper e `ffmpeg` de verdade e é pulado sem eles.

```python
def test_falha_nao_deixa_arquivo(tmp_path, ffmpeg_que_falha):   # como disco cheio
    with pytest.raises(FalhaNaVoz): gerar("Oi.", tmp_path / "01.mp3", FAIXA, VOZ, 1.0)
    assert list(tmp_path.iterdir()) == []

def test_interromper_encerra_os_processos(tmp_path, piper_lento): ...
    # SIGINT durante a geração: nenhum filho vivo e pasta vazia

def test_piper_falha_com_ffmpeg_ok(tmp_path, piper_que_falha): ...
    # FalhaNaVoz, sem MP3

def test_mp3_de_verdade(tmp_path):
    d = gerar("Este é um teste.", tmp_path / "01.mp3", Faixa("Capítulo 1", "Livro", 1, 3), VOZ, 1.0)
    i = ffprobe(tmp_path / "01.mp3")
    assert 0.5 < d < 10 and i["channels"] == 1 and i["bit_rate"] == 64000
    assert (i["title"], i["album"], i["track"]) == ("Capítulo 1", "Livro", "1/3")
```

- [x] **Step 2:** ver falhar.
- [x] **Step 3:** implementar: `piper-tts -m <voz> --output-raw --sentence-silence 0.3 --length-scale <ritmo>` ligado direto ao `ffmpeg` (`s16le`, mono, taxa lida do `.onnx.json`, `libmp3lame`, 64k). Gravar em `<nome>.parcial` e renomear no fim. O texto entra por arquivo temporário, para não travar em capítulo longo.
- [x] **Step 4:** testes passam. Commit.

### Task 10: O comando completo

**Files:** Create `src/tomofalante/livro.py`; Modify `src/tomofalante/cli.py`; Test `tests/test_livro.py`, `tests/test_cli.py`

**Interfaces — Consumes:** todas as anteriores. **Produces:**
- `Opcoes(saida: Path, voz: str, ritmo: float, so_roteiro: bool, sim: bool)`
- `Resumo(feitos: list[str], falhas: dict[str, str], segundos: float, lacunas: Counter, ilegiveis: list[int], pasta: Path)`
- `processar(pdf: Path, opcoes: Opcoes, tela: Tela) -> Resumo`
- `Tela` (Protocol): `capitulos(lista, arquivo) -> list[Capitulo] | None`, `confirmar(pergunta: str) -> bool`, `andamento(etapa: str, feito: int, total: int) -> None`
- `nome_de_arquivo(texto: str) -> str`
- `class LivroDiferente(Exception)`: a pasta já pertence a outro PDF

Opções: `--voz`, `--ritmo`, `--saida`, `--so-roteiro` (para antes do áudio), `--sim` (aceita a lista sem perguntar), `--dependencias`. A Tarefa 11 acrescenta `--descrever`. Saída: 0 tudo certo, 1 algum capítulo falhou, 2 recusado ou cancelado, 130 interrompido.

Regras:
- `roteiro/.estado.json` guarda a impressão digital do PDF e, por capítulo, a do roteiro gerado e a marca do áudio (texto falado + voz + ritmo). É gravado após cada capítulo, com nome provisório e renomeado. O cache do OCR fica em `roteiro/.ocr/`.
- Roteiro existente não é reescrito, a menos que a lista de capítulos mude. Se ele foi editado, pergunta antes.
- MP3 que saiu da lista só é apagado se estiver no estado, ou seja, se foi a ferramenta que criou.
- A playlist traz nomes relativos, só dos capítulos prontos e na ordem.
- Um capítulo por vez, pois o Piper já usa perto de 4 núcleos. O processo roda com `os.nice(10)`.
- O idioma é avaliado no livro inteiro, depois do OCR.
- Sem terminal interativo e sem `--sim`, sair com 2 e explicar.

- [x] **Step 1:** testes que falham, com `voz.gerar` trocado por um falso que conta chamadas.

```python
def test_livro_completo(tmp_path, gerar_falso):
    r = rodar(LIVRO_2_CAPITULOS, tmp_path)
    assert nomes(r.pasta) == ["01 - Capítulo 1.mp3", "02 - Capítulo 2.mp3", "livro.m3u8", "roteiro"]
    assert (r.pasta / "livro.m3u8").read_text().splitlines()[-1] == "02 - Capítulo 2.mp3"

def test_rodar_de_novo_nao_refaz(tmp_path, gerar_falso):
    rodar(LIVRO_2_CAPITULOS, tmp_path); rodar(LIVRO_2_CAPITULOS, tmp_path)
    assert gerar_falso.chamadas == 2

def test_editar_um_roteiro_refaz_so_ele(tmp_path, gerar_falso): ...
    # terceira chamada é só do capítulo editado, e a edição continua no arquivo

def test_falha_em_um_nao_para_os_outros(tmp_path, gerar_falso): ...
    # falhas == {"Capítulo 1": "..."}; o 2 existe; rodar de novo gera só o 1

def test_outro_pdf_com_o_mesmo_nome_para(tmp_path): ...
    # levanta LivroDiferente e não altera nenhum arquivo

@pytest.mark.parametrize("titulo,nome", [("TCP/IP: o básico", "TCP-IP - o básico"), ("..", "sem título")])
def test_nome_de_arquivo(titulo, nome): assert nome_de_arquivo(titulo) == nome

def test_nome_longo_cabe_no_disco(): assert len(nome_de_arquivo("ç" * 400).encode()) <= 200

def test_mudar_a_lista_pergunta_antes_de_trocar_roteiro_editado(tmp_path): ...
    # confirmar() devolve False: roteiro editado intacto
```

No `test_cli.py`: códigos de saída para PDF com senha (2), escaneamento ruim (2, com a lista de páginas), texto em inglês com resposta "não" (2), Tesseract ausente num livro escaneado (2, com o comando de instalação), capítulo com falha (1) e entrada sem terminal (2). A tela mostra a lista como no documento, e `e` abre `$EDITOR` ou, sem ele, `nano`; lista inválida mostra a linha errada e volta à pergunta.

- [x] **Step 2:** ver falhar, implementar, ver passar: `uv run pytest`.
- [x] **Step 3:** rodar de verdade um PDF pequeno criado pela fábrica e tocar a pasta no `mpv`: avançar troca de capítulo. Commit.

### Task 11: Descrever à mão

**Files:** Create `src/tomofalante/descrever.py`; Modify `src/tomofalante/cli.py`; Test `tests/test_descrever.py`

**Interfaces — Consumes:** `Documento.imagem` com `recorte`, `Lacuna`, estado do livro e `processar`. **Produces:**

```python
class Acao(Enum): DESCREVER; PULAR; DISPENSAR; SAIR
@dataclass(frozen=True)
class Resposta: acao: Acao; texto: str = ""
@dataclass(frozen=True)
class Pedido: lacuna: Lacuna; imagem: bytes; capitulo: str; antes: str; legenda: str | None; posicao: int; total: int
class Descritor(Protocol):            # na etapa 2, Gemini e OpenRouter
    origem: str                       # "pessoa" ou "ia"
    def descrever(self, pedido: Pedido) -> Resposta: ...

def percorrer(pasta: Path, doc: Documento, descritor: Descritor) -> set[int]   # capítulos alterados
```

Regras:
- A fila são as lacunas não resolvidas e não dispensadas dos capítulos incluídos, na ordem do livro.
- A cada resposta, gravar `lacunas.json` e o roteiro, com nome provisório e renomeado. Só a linha daquela lacuna muda.
- Quebras de linha da descrição viram espaço. Descrição que começa com `[FALTA` é recusada e perguntada de novo.
- Recorte com folga de 6 pontos em volta, sem passar da página.
- Imagem com `kitten icat` quando `TERM` for `xterm-kitty`; senão, `xdg-open` num arquivo temporário.
- `--descrever` antes de existir roteiro cria os roteiros primeiro. Sem lacunas abertas, avisa e sai com 0.

- [x] **Step 1:** testes que falham, com um descritor falso que devolve respostas prontas.

```python
def test_descricao_entra_no_roteiro_e_na_lacuna(livro_com_3_lacunas):
    assert percorrer(pasta, doc, Falso(D("Dois blocos ligados."), S)) == {1}
    assert "[FALTA figura 1.1, página 1]" not in roteiro(1) and "Dois blocos ligados." in roteiro(1)
    assert (lac("figura 1.1, página 1").origem, lac("figura 1.1, página 1").resolvida) == ("pessoa", True)

def test_sair_e_voltar_continua_da_proxima(livro_com_3_lacunas):
    percorrer(pasta, doc, Falso(D("Primeira."), S))
    segundo = Falso(S); percorrer(pasta, doc, segundo)
    assert segundo.pedidos[0].lacuna.rotulo == "figura 1.2, página 2"

def test_pular_volta_e_dispensar_nao(livro_com_3_lacunas):
    percorrer(pasta, doc, Falso(PULAR, DISPENSAR, PULAR))
    segundo = Falso(PULAR, PULAR); percorrer(pasta, doc, segundo)
    assert [p.lacuna.rotulo for p in segundo.pedidos] == ["figura 1.1, página 1", "equação 2.1, página 3"]

def test_ia_nao_troca_texto_de_pessoa(livro_com_3_lacunas): ...
    # descrita por pessoa: um descritor com origem "ia" não recebe essa lacuna

def test_so_o_capitulo_alterado_ganha_audio_novo(livro_com_3_lacunas, gerar_falso): ...
    # depois de descrever no capítulo 1, processar gera 1 áudio
```

- [x] **Step 2:** ver falhar, implementar, ver passar.
- [x] **Step 3:** de verdade, no terminal: descrever uma figura e uma equação de um livro, sair com `q`, voltar e refazer o áudio do capítulo. Conferir se os recortes mostram a figura inteira. Commit.

### Task 12: Conferência com os quatro livros

**Files:** Create `docs/conferencia-etapa1.md`; Modify `README.md` e o documento, se algo medido mudar

- [x] **Step 1:** gerar só os roteiros dos quatro livros, um por vez: `uv run tomofalante --so-roteiro --sim <livro>`, com `--saida` numa pasta temporária.
- [x] **Step 2:** para cada livro, comparar três páginas (começo, meio e fim) com a imagem da página. Anotar texto perdido, lixo, ordem errada e lacuna errada. Corrigir o que for defeito, com um teste antes.
- [x] **Step 3:** gerar o áudio de um capítulo de cada livro e medir o tempo. O Euriandes ouve um trecho de cada.
- [x] **Step 4:** testar interrupção de verdade com Ctrl+C no meio de um capítulo e continuar.
- [x] **Step 5:** testar a recusa com 10 páginas do LPI Linux Pro borradas de propósito. Ajustar `CORTE` se páginas ilegíveis passarem ou páginas boas forem recusadas.
- [x] **Step 6:** medir todas as linhas da tabela "Métricas" do documento, inclusive um capítulo gerado sem rede (`unshare -rn`).
- [x] **Step 7:** registrar em `docs/conferencia-etapa1.md` cada métrica com meta e resultado, o que foi testado e os limites que ficaram, sem trechos dos livros. Commit.

### Task 13: Escolher e lembrar a pasta

Pedida pelo Euriandes depois da primeira entrega.

**Files:** Modify `src/tomofalante/livro.py`, `src/tomofalante/cli.py`, `README.md` e o documento; Test `tests/test_destino.py`

- [x] **Step 1:** testes que falham: trocar na tela, lembrar, cada livro na sua pasta, levar um livro pronto, mudar de disco, disco cheio, destino ocupado e lembrança estragada.
- [x] **Step 2:** implementar `[p]`, `Pasta.mover` e a lembrança em `~/.config/tomofalante/pastas.json`. Ver passar.
- [x] **Step 3:** de verdade, no terminal: trocar para outro disco e rodar de novo sem `--saida`.

## Precisa do Euriandes

- Na Tarefa 12: ouvir os trechos.
