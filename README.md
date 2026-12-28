# bscrcpy

Espelha e controla um celular Android no Linux, por cabo USB ou Wi-Fi. É um cliente do
[scrcpy](https://github.com/Genymobile/scrcpy) escrito em [Blood](https://blood-lang.org), que usa o
`scrcpy-server` 5.1 oficial no aparelho.

- Vídeo H.264, H.265 ou AV1, decodificado por NVDEC, VAAPI ou CPU
- Som em Opus, AAC, FLAC ou PCM (Android 11 ou mais novo)
- Mouse, teclado e clipboard nos dois sentidos

Experimental: testado em Arch/CachyOS x86-64 com um Galaxy S25 (Android 17).

## Instalar (Arch)

```bash
git clone https://github.com/SamHavocH/bscrcpy.git
cd bscrcpy/packaging/arch && makepkg -si
```

## Usar

Ative a depuração USB no celular, conecte o cabo e aceite o aviso de autorização.

```bash
bscrcpy                      # vídeo, som e controle
bscrcpy --turn-screen-off    # com a tela do celular apagada
bscrcpy --help               # todas as opções e atalhos
```

### Sem cabo, por um botão do celular

Com o celular e o PC na mesma rede:

1. Rode `bscrcpy pair` e leia o QR code em Opções do desenvolvedor > Depuração por Wi-Fi > Parear o
   dispositivo com um código QR. Só é preciso uma vez.
2. Deixe o PC atento: `systemctl --user enable --now bscrcpy-watch` (ou `bscrcpy watch`).
3. Em Opções do desenvolvedor > Blocos do desenvolvedor para configurações rápidas, ative "Depuração
   por Wi-Fi" para o botão aparecer no painel.

Ligar o botão abre a janela; desligar fecha. Se a conexão cair, a janela escurece e espera o celular
voltar por até 1 minuto (`--no-reconnect` desliga isso). Para reabrir uma janela que você fechou, desligue e ligue
o botão, ou rode `bscrcpy`. As opções valem também aqui: `bscrcpy watch --turn-screen-off`.

O pacote também instala o bscrcpy no menu de aplicativos. Com `--notify`, usado pelo menu e pelo
`watch`, os avisos aparecem como notificações.

### Deixar o Claude usar o celular

A barra ao lado da imagem tem, de cima para baixo: Claude, voltar, início, apps recentes, volume e tela
do celular (`--no-toolbar` esconde). Para o Claude Code usar o celular, registre o servidor uma vez:

    claude mcp add --scope user celular -- bscrcpy mcp

Depois, abra a janela e ligue o botão do Claude (ou Alt+C). Só enquanto ele está aceso o Claude pode
ler a tela, tocar, digitar e abrir apps; apagar o botão ou fechar a janela corta tudo na hora. O que
aparece na tela é enviado ao Claude.

Atalhos com Alt esquerdo ou Super: `H` home, `B` voltar, `S` recentes, `O` tela do celular, `V` colar,
`↑`/`↓` volume, `Q` sair.

Arquitetura, protocolo e desenvolvimento: [PROJECT.md](PROJECT.md).

## Licença

[MIT](LICENSE), exceto `assets/scrcpy-server`, que é da Genymobile e de Romain Vimont, sob
[Apache-2.0](assets/LICENSE.scrcpy-server).
