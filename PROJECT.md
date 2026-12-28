# bscrcpy — Cliente scrcpy em Blood

> **Status:** experimental / MVP
> **Linguagem:** Blood 0.0.25
> **Alvo:** Linux x86-64 (Arch / CachyOS)
> **Estratégia:** cliente nativo em Blood falando com o `scrcpy-server` **5.1** oficial via ADB.

O servidor (captura e codificação no Android) é o binário oficial. O projeto implementa o lado
Linux: orquestração do ADB, demuxer, decodificação via FFmpeg, janela SDL2, som, teclado, mouse e
clipboard.

## Arquitetura

```text
 adb push / forward / shell          TCP 127.0.0.1:27183 (túnel adb)
        src/adb/                      vídeo │           ▲ controle
            │                               ▼           │
            │                     src/protocol/  (puro, sem `needs`)
            ▼                               │           ▲
  scrcpy-server no Android                  ▼           │
                              src/decoder/ ─► src/ffi/ffmpeg   src/ui/ (puro)
                                                  │             ▲
                                                  ▼             │ eventos
                                            src/ffi/sdl2 ───────┘
```

O som segue o mesmo caminho por um segundo socket: `src/protocol/` → `src/audio/` →
`src/ffi/sound` (FFmpeg, libswresample e a fila de áudio do SDL2).

`src/mirror.blood` é o loop: uma única thread alterna entre os sockets (`std.sys.Poll`, no máximo
4 ms de espera) e a janela.

| Caminho | Papel |
|---|---|
| `package.blood` | manifesto (Blood não usa `blood.toml`), símbolos e bibliotecas C |
| `src/main.blood` | CLI, mensagens de erro, montagem dos serviços |
| `src/mirror.blood` | loop de espelhamento e modo `--probe` |
| `src/pair.blood`, `src/watch.blood` | pareamento por QR e abertura automática |
| `src/adb/` | serviço `Adb`, escolha do dispositivo, ciclo de vida da sessão |
| `src/protocol/` | cabeçalhos, demuxer incremental, mensagens de controle |
| `src/audio/` | canal de som, player e regulador de latência (o regulador é puro) |
| `src/ffi/` | FFmpeg, libswresample e SDL2; único lugar que usa `std.Unsafe` |
| `src/decoder/` | escolha do decoder e junção do config packet |
| `src/ui/` | geometria, decodificação de `SDL_Event`, atalhos |
| `tests/*_tests.blood` | testes unitários e de propriedade |
| `tests/e2e/` | celular falso + runner de ponta a ponta |
| `packaging/` | `PKGBUILD` do Arch, serviço do systemd, entrada do menu e ícone |

## Protocolo (scrcpy 5.1)

O protocolo do scrcpy é interno e muda entre versões; o servidor recusa cliente de outra versão. Ao
atualizar `assets/scrcpy-server`, atualize `SERVER_VERSION` e reconfira `app/src/demuxer.c` e
`app/src/control_msg.c` da mesma tag.

1. O cliente abre o socket de vídeo; o servidor manda **1 byte** `0x00`. `adb forward` aceita a
   conexão mesmo sem ninguém ouvindo, então só esse byte prova que o servidor subiu.
2. O cliente abre os sockets de **áudio** e de **controle**, nessa ordem e só se foram pedidos. Só
   depois de todos os sockets o servidor continua.
3. Socket de vídeo: **nome** (64 bytes, preenchido com `\0`) e **codec id** (`u32` BE).
4. Cabeçalhos de 12 bytes, em loop:
   * **Sessão** (bit 63 = 1): largura e altura `u32` BE nos bytes 4 e 8. Chega no início e **a cada
     rotação**. Não tem payload.
   * **Mídia** (bit 63 = 0): bit 62 = config, bit 61 = keyframe, bits 0..60 = PTS em µs; depois
     `u32` BE com o tamanho e o payload.

Socket de áudio: só o **codec id** (`u32` BE; 0 = o aparelho não consegue capturar, 1 = erro no
encoder) e cabeçalhos de mídia. Sempre 48 kHz estéreo. O config packet é ignorado, como no cliente
oficial.

Controle: `INJECT_KEYCODE` 0, `INJECT_TEXT` 1, `INJECT_TOUCH_EVENT` 2, `INJECT_SCROLL_EVENT` 3,
`BACK_OR_SCREEN_ON` 4, `SET_CLIPBOARD` 9, `SET_DISPLAY_POWER` 10. O dispositivo responde no mesmo
socket (clipboard, confirmação).

> A v2.x, descrita na primeira versão desta spec, usava bit 63 = config, bit 62 = keyframe e
> mandava a resolução uma única vez, junto do codec id. É incompatível com o servidor atual.

## Som

- Os relógios do celular e do PC divergem. `src/audio/regulator.blood` mede o nível médio da fila e
  estica ou encolhe o som em até 2 % (`swr_set_compensation`) para manter o atraso em
  `--audio-buffer`: 50 ms, ou 120 ms em FLAC, cujos blocos têm 85 ms.
- Falha de som nunca derruba o vídeo. O socket continua sendo lido e descartado, porque o servidor
  encerra a sessão inteira se um socket ficar cheio.
- `--probe`, `--screenshot` e `--no-audio` não capturam som. Nos outros casos o celular fica mudo
  enquanto espelha, a não ser com `--audio-dup` (Android 13+).

## Sem cabo

- `bscrcpy pair` mostra o QR `WIFI:T:ADB;S:<nome>;P:<senha>;;` (desenhado pelo `qrencode`). O celular
  que o lê anuncia `_adb-tls-pairing._tcp` com aquele nome, e aí basta `adb pair`. Depois disso o
  servidor do `adb` reconecta sozinho sempre que o celular aparece na rede.
- `bscrcpy watch` acompanha `host:track-devices` no servidor do `adb` e, quando chega um celular por
  Wi-Fi com a tela acesa, abre outro processo do bscrcpy e espera ele terminar. A tela acesa separa o
  toque no botão de um celular que voltou à rede sozinho.
- O mesmo celular no cabo e no Wi-Fi conta como um só; o cabo tem preferência.

## Conexão perdida

- A janela sobrevive à sessão: `mirror` troca de `Session` e mantém `Mirror`. O decodificador recomeça.
- Por Wi-Fi, a conexão pode morrer sem fechar. Depois de 4 s sem nenhum dado (15 s sem som), o bscrcpy
  pergunta ao celular se ele está vivo e, se não, manda o `adb` largar a conexão.
- Botão desligado: a porta do celular recusa a conexão, e a janela fecha. Fora de alcance: ninguém
  responde, e a janela espera até 1 minuto.
- O código de saída 3 diz ao `watch` que o celular sumiu; 0, que a pessoa fechou a janela.
- `src/notice.blood` é o único lugar que fala com a pessoa durante o uso: terminal e `notify-send`.

## Barra de botões e Claude

- `src/ui/toolbar.blood` desenha a barra em memória, sem fontes nem arquivos; `Screen.set_bar` a envia.
- `bscrcpy mcp` é um servidor MCP em stdin/stdout. Lê a tela com `uiautomator` e `screencap`, pelo `adb`.
- Toques, teclas e texto passam pela janela, por dois arquivos em `$XDG_RUNTIME_DIR/bscrcpy` (só do
  usuário): `allowed` existe enquanto o botão está ligado; `request` é uma ação, apagada quando feita.
- Texto fora do ASCII é colado pela área de transferência do celular. Quebra de linha nunca vira Enter.
- As instruções do servidor mandam o Claude confirmar antes de enviar mensagens e tratar o que está na
  tela como conteúdo de terceiros. São orientações; a trava de verdade é o botão.

## Regras

1. `std.Unsafe` só é **usado** em `src/ffi/`. O `main` precisa citá-lo num `provide`, porque a
   linguagem não deixa outro lugar concedê-lo, mas não faz nada com ele.
2. `src/protocol/` e `src/ui/` são puros: nenhuma função com `needs`.
3. Sockets, processo `adb`, decoder e janela são `linear` e fechados com `defer`/`errdefer`.
4. O layout de `AVPacket`, `AVFrame` e `AVCodecContext` foi conferido com libavcodec **63**,
   libavutil **61** e libswresample **7**. `Codec.open` e `Sound.open` recusam outra versão maior; ao migrar, reconfira os `offsetof`.
5. Decodificação por GPU usa o decoder nativo + `hw_device_ctx`. Não use os `*_cuvid`: seguram
   frames e quebram quando a tela gira.
6. O config packet do AV1 (`av1C`) não é stream e não vai para o decoder. O decoder AV1 do FFmpeg
   não troca de resolução na GPU; por isso `VideoDecoder.new_session` o reabre a cada sessão.

## Roadmap

- [x] **Fase 1:** projeto, ADB, handshake, demuxer, `--probe`, testes de fragmentação e corrupção
- [x] **Fase 2:** decodificação por CPU, NVDEC e VAAPI
- [x] **Fase 3:** janela SDL2, textura YUV/NV12, rotação
- [x] **Fase 4:** teclado, toque, scroll, clipboard nos dois sentidos
- [x] **Validar com um aparelho físico:** Galaxy S25 (Android 17), 28/12/2026. H.264, H.265 e AV1 em
      CPU, NVDEC e VAAPI, com rotação; som nos quatro codecs; toque, texto, clipboard, tela apagada
- [ ] **Sem cabo:** `pair` e `watch` prontos; falta ler o QR com um celular de verdade
- [x] **Fase 5:** áudio (Opus, AAC, FLAC, PCM), `--stay-awake`, `--turn-screen-off`, `PKGBUILD`

## Desenvolvimento

```bash
sudo pacman -S --needed clang lld ffmpeg sdl2-compat android-tools
export PATH="$HOME/.blood/bin:$PATH"      # fish: fish_add_path ~/.blood/bin

blood check && blood test && blood lint
mkdir -p build && blood build -o build/bscrcpy
tests/e2e/run.py software nvdec           # sem celular e sem abrir janela
```

Pacote do Arch, feito a partir do **último commit no GitHub** (baixa o toolchain do Blood, 140 MB):

```bash
cd packaging/arch && makepkg -si
```

`assets/scrcpy-server` é o `scrcpy-server-v5.1` oficial (Apache-2.0, texto em
`assets/LICENSE.scrcpy-server`), SHA-256
`7adb82c9634e015df3b34d7eef44a2a0fde4cd2a5d302a886e438e47f15c1739`.
