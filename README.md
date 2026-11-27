# spider_widget

Widget animado de área de trabalho desenvolvido em Python com **PySide6** (`Qt`). O aplicativo exibe um personagem aranha em pixel art pendurado por uma teia em uma janela transparente, sem bordas e que permite a passagem de cliques para as janelas abaixo dela.

## Funcionalidades

- **Janela discreta de área de trabalho (`SpiderWidget`)**:
  - Sem moldura ou barra de título (`Qt.FramelessWindowHint`).
  - Posicionada abaixo das demais janelas (`Qt.WindowStaysOnBottomHint`).
  - Configurada como janela auxiliar que não recebe foco nem ativa ao abrir (`Qt.Tool`, `Qt.WindowDoesNotAcceptFocus`, `Qt.WA_ShowWithoutActivating`).
  - Fundo transparente para renderizar apenas os sprites PNG com canal alfa (`Qt.WA_TranslucentBackground`).
  - Eventos de mouse atravessam o widget (`Qt.WA_TransparentForMouseEvents`), evitando bloqueio de cliques na tela.
  - **Fixação na área de trabalho do Windows (`pin_to_desktop`)**: quando habilitada (`"pin_to_desktop": true` em `config.json`), anexa o widget à camada da área de trabalho do Windows (`WorkerW`, com fallback para `WorkerW` filho de `Progman` no Windows 11 ou o próprio `Progman`) via `ctypes`/`user32`, evitando que o widget desapareça ao pressionar `Win + D`. Em Linux/macOS ou com `pin_to_desktop: false`, o comportamento padrão da janela é mantido.
- **Animações por sprites PNG**:
  - `idle`: animação padrão em loop (`10` FPS, 1 frame).
  - `blink`: animação de piscada (`8` FPS, 4 frames) que retorna para `idle` ao finalizar.
  - `say_hi`: animação do personagem acenando com um balão `"Hi!"` (`8` FPS, 11 frames) que retorna para `idle` ao finalizar.
- **Seleção aleatória de animações**:
  - Enquanto está em `idle`, um contador avança a cada tick do `QTimer` (taxa definida por `animation.fps`, padrão `60`).
  - Após um intervalo aleatório entre `50` e `100` ticks, o widget sorteia a próxima animação usando pesos (`blink` com peso `60` e `say_hi` com peso `15`) e registra a troca no console.

## Estrutura do projeto

```text
spider_widget/
├── assets/
│   ├── blink/
│   │   ├── 01.png
│   │   ├── 02.png
│   │   ├── 03.png
│   │   └── 04.png
│   ├── idle/
│   │   └── 01.png
│   └── say_hi/
│       ├── 02_0001.png
│       ├── ...
│       └── 02_0011.png
├── config.json
├── main.py
├── README.md
└── .gitignore
```

- [`main.py`](main.py): ponto de entrada da aplicação e implementação da classe `SpiderWidget(QWidget)`.
- [`config.json`](config.json): parâmetros de janela, FPS do loop principal e dimensões de renderização do sprite.
- `assets/`: diretórios com os sprites `.png` (`128x128`, RGBA) carregados em ordem alfabética por pasta (`idle`, `blink` e `say_hi`).

## Pré-requisitos e dependências

- **Python 3** (utiliza os módulos da biblioteca padrão `ctypes`, `random`, `sys`, `json` e `pathlib`).
- **PySide6** (única dependência externa importada em [`main.py`](main.py)).
- Ambiente gráfico com suporte ao Qt/PySide6 para exibição da janela.

> **Nota:** O repositório não possui arquivo `pyproject.toml` ou `requirements.txt`; a instalação da dependência é feita diretamente via `pip`.

## Instalação

1. Acesse o diretório do projeto:

```bash
cd spider_widget
```

2. (Opcional, recomendado) Crie e ative um ambiente virtual Python (`.venv` já está listado no [`.gitignore`](.gitignore)):

```bash
python3 -m venv .venv
source .venv/bin/activate
```

3. Instale o `PySide6`:

```bash
pip install PySide6
```

## Uso

Execute [`main.py`](main.py) a partir da raiz do repositório (o script lê `config.json` e `assets/` usando caminhos relativos ao diretório atual):

```bash
python3 main.py
```

Durante a execução, o widget exibe mensagens simples no terminal ao sortear e trocar animações (por exemplo, `Escolheu: blink` e `Trocando para: blink`).

Para encerrar o programa, pressione `Ctrl+C` no terminal onde ele foi iniciado ou finalize o processo Python, já que o widget não possui barra de título e ignora cliques do mouse.

## Configuração (`config.json`)

Conteúdo padrão encontrado em [`config.json`](config.json):

```json
{
  "window": {
    "width": 320,
    "height": 480,
    "x": 850,
    "y": 0,
    "pin_to_desktop": true
  },

  "animation": {
    "fps": 60
  },

  "sprite": {
    "width": 448,
    "height": 448
  }
}
```

Como cada campo é utilizado atualmente em [`main.py`](main.py):

- `window.width`: usado no cálculo de alinhamento horizontal do sprite em `paintEvent` (`x = (WIDTH - SPRITE_W) // 2`).
- `window.height`: lido para a variável `HEIGHT`, embora atualmente não seja utilizado para redimensionar a janela.
- `window.x` e `window.y`: presentes no JSON, mas atualmente [`main.py`](main.py) posiciona o widget em `(0, 0)` por meio de `move(0, 0)`.
- `window.pin_to_desktop`: lido em `PIN_TO_DESKTOP` (padrão `False` caso a chave seja omitida). Quando `true` no Windows (`sys.platform == "win32"`), chama `pin_to_windows_desktop(widget)` após `widget.show()`, enviando `0x052C` para `Progman` e anexando a janela (`SetParent`) ao `WorkerW` correspondente (ou fallback para `WorkerW` filho de `Progman` / o próprio `Progman`) mantendo a posição `(0, 0)`, o que impede que o widget suma ao pressionar `Win + D`. Em Linux/macOS ou quando `false`, não aplica alterações Win32.
- `animation.fps`: controla a frequência do `QTimer` (`int(1000 / FPS)` ms) e o cálculo de `delta = 1 / FPS`.
- `sprite.width` e `sprite.height`: definem o tamanho de desenho (`QRect`) do sprite na tela via `QPainter.drawPixmap`.

## Personalização de sprites

Os frames de cada animação (`idle`, `blink` e `say_hi`) são carregados com `sorted(folder.glob("*.png"))` a partir de `assets/<nome_da_animacao>/`.

- Para substituir ou adicionar frames em uma das três animações existentes, coloque arquivos `.png` numerados na ordem desejada dentro da respectiva pasta em `assets/`.
- Cada pasta configurada precisa conter pelo menos um arquivo `.png`; caso contrário, `load_animation` lança `Exception("Nenhum sprite encontrado em assets/<nome>")`.

## Testes

Atualmente o repositório não possui suíte de testes automatizados nem diretório de exemplos adicionais; apenas o script principal [`main.py`](main.py) está presente.
