# bscrcpy

Espelha e controla um celular Android no Linux, por cabo USB. É um cliente do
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

Atalhos com Alt esquerdo ou Super: `H` home, `B` voltar, `S` recentes, `O` tela do celular, `V` colar,
`↑`/`↓` volume, `Q` sair.

Arquitetura, protocolo e desenvolvimento: [PROJECT.md](PROJECT.md).

## Licença

`assets/scrcpy-server` é da Genymobile e de Romain Vimont, sob
[Apache-2.0](assets/LICENSE.scrcpy-server). O código do bscrcpy ainda não tem licença definida.
