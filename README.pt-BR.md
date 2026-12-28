<div align="center">

<img src="packaging/samtux.svg" width="112" alt="">

# samtux

**Seu celular Android numa janela do Linux, por cabo ou Wi-Fi.**

[Instalar](#instalar) · [Usar](#usar) · [Contribuir](CONTRIBUTING.md) · [English](README.md)

<img src="docs/window.png" width="300" alt="A janela do samtux: a calculadora do celular, com a barra de botões à direita">

</div>

O samtux espelha e controla um celular Android. Ligue a depuração por Wi-Fi no celular e a janela abre
sozinha no PC; desligue e ela fecha.

É um cliente do [scrcpy](https://github.com/Genymobile/scrcpy) escrito do zero em
[Blood](https://github.com/anomalyco/blood). O celular roda o `scrcpy-server` 5.1 oficial, e nenhum
app é instalado nele.

- **Vídeo:** H.264, H.265 ou AV1, decodificado por NVDEC, VAAPI ou CPU
- **Som:** Opus, AAC, FLAC ou PCM
- **Controle:** mouse, teclado e área de transferência nos dois sentidos
- **Sem cabo:** pareia por QR code, abre sozinho e reconecta quando o Wi-Fi cai
- **Barra de botões:** voltar, início, apps recentes, volume e tela do celular
- **Claude, se você quiser:** deixe o [Claude Code](https://claude.com/claude-code) usar o celular
  enquanto um botão está aceso

> [!NOTE]
> O samtux é experimental. Até agora foi testado num só computador (CachyOS, x86-64) e num só celular
> (Galaxy S25, Android 17). [Contar como ele roda no seu](https://github.com/SamHavocH/samtux/issues/new/choose)
> já é uma contribuição de verdade.

## Instalar

Você precisa de Linux em x86-64 e de um celular com depuração USB ou por Wi-Fi. Som e pareamento sem
cabo pedem Android 11 ou mais novo.

### Arch e derivados

```bash
git clone https://github.com/SamHavocH/samtux.git
cd samtux/packaging/arch
makepkg -sic
```

A compilação baixa o compilador do Blood (140 MB) e o deixa na pasta de compilação.

### Outras distribuições

Ainda não há pacote, mas dá para [compilar do código](CONTRIBUTING.md#set-up). O samtux precisa das
bibliotecas do FFmpeg exatamente nestas versões maiores: libavcodec 63, libavutil 61 e libswresample 7.
Com qualquer outra ele se recusa a rodar. Pacotes para outras distribuições são bem-vindos.

## Usar

### Com cabo

Ative a depuração USB nas opções do desenvolvedor, conecte o cabo e aceite o aviso.

```bash
samtux                      # vídeo, som e controle
samtux --turn-screen-off    # com a tela do celular apagada
samtux --help               # todas as opções e atalhos
```

### Sem cabo

Com o celular e o PC na mesma rede:

1. Rode `samtux pair`. No celular, vá em Opções do desenvolvedor > Depuração por Wi-Fi > Parear o
   dispositivo com um código QR e leia o código. Só é preciso uma vez.
2. Deixe o PC atento: `systemctl --user enable --now samtux-watch`, ou `samtux watch` num terminal.
3. Para ter um botão no painel do celular, vá em Opções do desenvolvedor > Blocos do desenvolvedor para
   configurações rápidas e ative "Depuração por Wi-Fi".

Se a conexão cair, a imagem escurece e a janela espera o celular por até 1 minuto. `--no-reconnect`
desliga isso. Para reabrir uma janela que você fechou, desligue e ligue o botão do celular, ou rode
`samtux`.

### Atalhos

Segure Alt esquerdo ou Super esquerdo:

| Tecla | Ação | Tecla | Ação |
|---|---|---|---|
| `H` | Início | `V` | Colar |
| `B` | Voltar | `↑` `↓` | Volume |
| `S` | Apps recentes | `C` | Deixar o Claude entrar, ou parar |
| `P` | Botão de ligar | `Q` | Sair |
| `O` | Acender ou apagar a tela do celular | | |

O botão direito do mouse volta, e o do meio vai para o início.

### Deixar o Claude usar o celular

É opcional e fica desligado até você ligar. Registre o servidor no Claude Code uma vez:

```bash
claude mcp add --scope user celular -- samtux mcp
```

Depois, abra a janela e clique no botão do Claude, no alto da barra, ou use Alt+C. Numa sessão nova do
Claude Code, peça o que quiser.

- **O botão é a trava.** O Claude só lê a tela, toca, digita e abre apps enquanto ele está aceso.
  Apagar o botão ou fechar a janela corta o acesso na hora.
- **O que o Claude lê sai do seu computador.** O conteúdo da tela é enviado ao Claude, então apague o
  botão antes de abrir algo particular.
- **Acompanhe.** O Claude é instruído a confirmar antes de enviar mensagens e a deixar senhas e
  pagamentos com você, mas isso é orientação, não barreira. Um texto na tela também pode tentar
  enganá-lo.

Ler a tela, tocar e digitar texto simples já foram testados num celular de verdade. Arrastar e colar
texto com acento ou emoji, por enquanto, só no celular simulado.

## Se algo der errado

| Problema | Tente |
|---|---|
| Nenhum celular encontrado | Reconecte o cabo, ou rode `adb kill-server` |
| Celular não autorizado | Desbloqueie o celular e aceite o aviso de depuração |
| Vários celulares conectados | Escolha um de `adb devices` com `samtux --serial SERIAL` |
| Erro no decodificador | `samtux --decoder software` |
| Som falhando | `samtux --audio-buffer 120` |
| A janela não abre sozinha | `journalctl --user -u samtux-watch -n 30` |

Não resolveu? [Abra uma issue](https://github.com/SamHavocH/samtux/issues/new/choose), em português ou
inglês.

## Contribuir

Não é preciso saber Blood para ajudar: relatos de outros celulares, pacotes e documentação também
contam. O [CONTRIBUTING.md](CONTRIBUTING.md) (em inglês) traz a preparação, os testes, que rodam sem
celular, e ideias para começar. O [PROJECT.md](PROJECT.md) explica como o programa funciona por dentro.

## Licença

[MIT](LICENSE), exceto `assets/scrcpy-server`, que é da Genymobile e de Romain Vimont, sob
[Apache-2.0](assets/LICENSE.scrcpy-server). O samtux não tem vínculo com eles, nem com a Samsung ou a
Anthropic.
