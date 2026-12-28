# bscrcpy — Cliente scrcpy em Blood

> **Status:** experimental / MVP
> **Linguagem:** Blood 0.0.25
> **Alvo:** Linux x86-64 (Arch / CachyOS)
> **Estratégia:** cliente nativo em Blood falando com o `scrcpy-server` **5.1** oficial via ADB.

O servidor (captura e codificação no Android) é o binário oficial. O projeto implementa o lado
Linux: orquestração do ADB, demuxer, decodificação via FFmpeg, janela SDL2, teclado, mouse e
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

`src/mirror.blood` é o loop: uma única thread alterna entre os sockets (`std.sys.Poll`, no máximo
4 ms de espera) e a janela.

| Caminho | Papel |
|---|---|
| `package.blood` | manifesto (Blood não usa `blood.toml`), símbolos e bibliotecas C |
| `src/main.blood` | CLI, mensagens de erro, montagem dos serviços |
| `src/mirror.blood` | loop de espelhamento e modo `--probe` |
| `src/adb/` | serviço `Adb`, escolha do dispositivo, ciclo de vida da sessão |
| `src/protocol/` | cabeçalhos, demuxer incremental, mensagens de controle |
| `src/ffi/` | FFmpeg e SDL2; único lugar que usa `std.Unsafe` |
| `src/decoder/` | escolha do decoder e junção do config packet |
| `src/ui/` | geometria, decodificação de `SDL_Event`, atalhos |
| `tests/*_tests.blood` | testes unitários e de propriedade |
| `tests/e2e/` | celular falso + runner de ponta a ponta |

## Protocolo (scrcpy 5.1)

O protocolo do scrcpy é interno e muda entre versões; o servidor recusa cliente de outra versão. Ao
atualizar `assets/scrcpy-server`, atualize `SERVER_VERSION` e reconfira `app/src/demuxer.c` e
`app/src/control_msg.c` da mesma tag.

1. O cliente abre o socket de vídeo; o servidor manda **1 byte** `0x00`. `adb forward` aceita a
   conexão mesmo sem ninguém ouvindo, então só esse byte prova que o servidor subiu.
2. O cliente abre o socket de **controle**. Só depois de todos os sockets o servidor continua.
3. Socket de vídeo: **nome** (64 bytes, preenchido com `\0`) e **codec id** (`u32` BE).
4. Cabeçalhos de 12 bytes, em loop:
   * **Sessão** (bit 63 = 1): largura e altura `u32` BE nos bytes 4 e 8. Chega no início e **a cada
     rotação**. Não tem payload.
   * **Mídia** (bit 63 = 0): bit 62 = config, bit 61 = keyframe, bits 0..60 = PTS em µs; depois
     `u32` BE com o tamanho e o payload.

Controle: `INJECT_KEYCODE` 0, `INJECT_TEXT` 1, `INJECT_TOUCH_EVENT` 2, `INJECT_SCROLL_EVENT` 3,
`BACK_OR_SCREEN_ON` 4, `SET_CLIPBOARD` 9, `SET_DISPLAY_POWER` 10. O dispositivo responde no mesmo
socket (clipboard, confirmação).

> A v2.x, descrita na primeira versão desta spec, usava bit 63 = config, bit 62 = keyframe e
> mandava a resolução uma única vez, junto do codec id. É incompatível com o servidor atual.

## Regras

1. `std.Unsafe` só é **usado** em `src/ffi/`. O `main` precisa citá-lo num `provide`, porque a
   linguagem não deixa outro lugar concedê-lo, mas não faz nada com ele.
2. `src/protocol/` e `src/ui/` são puros: nenhuma função com `needs`.
3. Sockets, processo `adb`, decoder e janela são `linear` e fechados com `defer`/`errdefer`.
4. O layout de `AVPacket`, `AVFrame` e `AVCodecContext` foi conferido com libavcodec **63** e
   libavutil **61**. `Codec.open` recusa outra versão maior; ao migrar, reconfira os `offsetof`.
5. Decodificação por GPU usa o decoder nativo + `hw_device_ctx`. Não use os `*_cuvid`: seguram
   frames e quebram quando a tela gira.

## Roadmap

- [x] **Fase 1:** projeto, ADB, handshake, demuxer, `--probe`, testes de fragmentação e corrupção
- [x] **Fase 2:** decodificação por CPU, NVDEC e VAAPI
- [x] **Fase 3:** janela SDL2, textura YUV/NV12, rotação
- [x] **Fase 4:** teclado, toque, scroll, clipboard nos dois sentidos
- [ ] **Validar com um aparelho físico** (até aqui, só com o celular falso de `tests/e2e/`)
- [ ] **Fase 5:** `--stay-awake` e `--turn-screen-off` prontos; faltam áudio e `PKGBUILD`

## Desenvolvimento

```bash
sudo pacman -S --needed clang lld ffmpeg sdl2-compat android-tools
export PATH="$HOME/.blood/bin:$PATH"      # fish: fish_add_path ~/.blood/bin

blood check && blood test && blood lint
mkdir -p build && blood build -o build/bscrcpy
tests/e2e/run.py software nvdec           # sem celular e sem abrir janela
```

`assets/scrcpy-server` é o `scrcpy-server-v5.1` oficial (Apache-2.0), SHA-256
`7adb82c9634e015df3b34d7eef44a2a0fde4cd2a5d302a886e438e47f15c1739`.
