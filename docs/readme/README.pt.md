# <img src="../../src/xsptune/gui/resources/xsptune.png" alt="" width="48" height="48" align="top"> XSPtune

[![Verificações](https://github.com/orecchiante/xsptune/actions/workflows/checks.yml/badge.svg)](https://github.com/orecchiante/xsptune/actions/workflows/checks.yml)
[![Versão mais recente](https://img.shields.io/github/v/release/orecchiante/xsptune)](https://github.com/orecchiante/xsptune/releases/latest)
[![Licença: MIT](https://img.shields.io/badge/license-MIT-blue)](../../LICENSE)

Personalize os avisos, o nome Bluetooth e o equalizador da caixa de som Xiaomi Sound Pocket.

[English](../../README.md) · [简体中文](README.zh.md) · [हिन्दी](README.hi.md) · [Español](README.es.md) · [العربية](README.ar.md) · [Français](README.fr.md) · [বাংলা](README.bn.md) · **Português** · [Русский](README.ru.md) · [Bahasa Indonesia](README.id.md)

![Captura de tela da tela Avisos do XSPtune: um som e um nível para todos os avisos e uma lista de cada aviso com seu som, nível e botão de reprodução.](../images/xsptune-tones-pt.png)

O XSPtune é um aplicativo para computador e uma ferramenta de linha de comando para a caixa de som Xiaomi Sound
Pocket (MDZ-37-DB). Ele altera os avisos (os sons curtos que a caixa toca ao ligar, se conectar ou ficar com
pouca bateria), o nome Bluetooth e o equalizador. Essas configurações são armazenadas na memória flash da
caixa. Por isso, antes da primeira alteração, o XSPtune faz um backup completo, verifica cada gravação em
relação a esse backup e pode restaurar tudo para esses valores.

> [!WARNING]
> O XSPtune grava na memória flash da caixa. Ele verifica cada etapa e altera apenas os avisos,
> o nome e o equalizador, mas você o usa por sua conta e risco. Leia primeiro
> [Segurança e recuperação](../safety.md) (em inglês). O XSPtune não é afiliado à Xiaomi nem à JieLi.

## Conteúdo

- [Recursos](#recursos)
- [Requisitos](#requisitos)
- [Instalação](#instalação)
- [Uso](#uso)
- [Conjuntos de sons](#conjuntos-de-sons)
- [Idiomas](#idiomas)
- [Seus dados](#seus-dados)
- [Outras caixas de som](#outras-caixas-de-som)
- [Como funciona](#como-funciona)
- [Suporte](#suporte)
- [Contribuição](#contribuição)
- [Créditos](#créditos)
- [Licença](#licença)

## Recursos

| Recurso | Estado na caixa de som de referência |
|---|---|
| Reduzir os avisos, um por vez ou todos, em passos de 1,5 dB | ✅ Verificado (−12 e −18 dB) |
| Substituir os avisos por um conjunto de sons: um dos quatro do XSPtune ou um próprio | ✅ Verificado (conjunto Soft; os outros seguem as mesmas etapas) |
| Alterar o nome Bluetooth | ✅ Verificado |
| Ajustar o equalizador (nível geral e bandas) | ✅ Verificado |
| Restaurar qualquer um dos itens acima aos valores do primeiro backup | ✅ Verificado |
| Backup completo da memória flash de 1 MiB, feito antes da primeira alteração | ✅ Verificado |
| Volume dos avisos, volume padrão e tempo para desligamento automático | ❌ Indisponível: o firmware da caixa ignora esses ajustes |

[Formatos de arquivo](../formats.md) (em inglês) explica cada item em detalhes.

## Requisitos

| Sistema | Estado |
|---|---|
| macOS 12 ou posterior (Apple Silicon ou Intel) | Testado com a caixa de som em Apple Silicon |
| Linux | Apenas testes automatizados |
| Windows 10 ou 11 | Experimental; apenas testes automatizados |

Você também precisa de um cabo USB-C **de dados** (alguns cabos só carregam) e, para fazer backup e gravar:

- **macOS:** [libusb](https://libusb.info) (pelo [Homebrew](https://brew.sh): `brew install libusb`) e as
  ferramentas de linha de comando da Apple (`xcode-select --install`).
- **Linux:** `libusb-1.0-0` e polkit (`pkexec`), ou a [regra udev](../platforms.md) (em inglês).
- **Windows:** `libusb-1.0.dll` e o driver WinUSB, instalado com o [Zadig](https://zadig.akeo.ie).

Para criar seus próprios conjuntos de sons, também são necessários `ffmpeg` e `lame`. No aplicativo,
**Ajuda → Requisitos…** verifica esses itens e abre o comando ou a página oficial de instalação do que estiver
faltando.

## Instalação

1. Baixe o arquivo para seu sistema na [versão mais recente](https://github.com/orecchiante/xsptune/releases/latest):
   - macOS: `XSPtune-X.Y.Z-macOS.zip`. Descompacte e mova **XSPtune.app** para Aplicativos.
   - Linux: `XSPtune-X.Y.Z-Linux.tar.gz`. Extraia e execute `xsptune/xsptune-launcher.sh`.
   - Windows: `XSPtune-X.Y.Z-Windows.zip`. Extraia o arquivo e abra `XSPtune.exe` (`XSPtune.cmd` faz a mesma
     coisa como um script simples que você pode ler).
2. Abra-o. Na primeira vez, uma janela de terminal explica o que será instalado e espera você pressionar
   Enter. Em seguida, instala [uv](https://docs.astral.sh/uv/) (o instalador de Python da Astral, se
   estiver faltando) e o XSPtune, que já vem no arquivo baixado; o uv baixa Python e Qt de suas fontes
   oficiais. Tudo fica na sua pasta de usuário, sem direitos de administrador. O download inicial é de
   cerca de 200 MB, uma única vez. Nas próximas inicializações, o XSPtune abre diretamente.

Os inicializadores incluem o XSPtune (cerca de 0,6 MB), mas não incluem software de terceiros; assim,
Python, Qt e libusb permanecem atualizados. Eles não são assinados, por isso o sistema mostra um aviso na
primeira vez:

- **macOS:** abra XSPtune.app uma vez e depois escolha Ajustes do Sistema → Privacidade e Segurança →
  **Abrir Mesmo Assim**.
- **Windows:** na mensagem do SmartScreen, escolha **Mais informações** → **Executar mesmo assim**.

Para desinstalar, escolha **Ajuda → Desinstalar XSPtune…** no aplicativo. O XSPtune fecha e uma janela de
terminal remove o aplicativo e seus atalhos (no macOS, o XSPtune.app vai para o Lixo). Depois, ela pergunta se
você quer apagar seus backups. Por padrão, eles são mantidos em `~/.xsptune`. O uv permanece instalado porque
outros programas podem usá-lo. A [documentação do uv](https://docs.astral.sh/uv/getting-started/installation/#uninstallation)
(em inglês) explica como removê-lo.

<details>
<summary>Instalar a partir do código-fonte</summary>

Com Python 3.11 ou posterior (testado com 3.11 e 3.15), a partir de um clone deste repositório:

```sh
uv tool install '.[gui]'
```

`pipx install '.[gui]'` e `pip install '.[gui]'` também funcionam. `xsptune` é a ferramenta de linha de
comando e `xsptune-gui` é o aplicativo.

</details>

## Uso

### Aplicativo

1. Conecte a caixa de som com um cabo USB de dados e ligue-a.
2. Em **Início**, escolha **Fazer o primeiro backup**. O XSPtune o mantém como referência de fábrica.
3. Altere os avisos em **Avisos**, o equalizador em **Equalizador** ou o nome Bluetooth em **Nome**.
   Nada é enviado à caixa ainda; ▶ reproduz cada aviso como ele soará.
4. Escolha **Revisar e gravar…**, confira a lista de alterações e grave-as.
5. Desconecte o cabo, espere cerca de 10 segundos e ligue a caixa pelo botão de energia.

Fazer backup e gravar exige direitos de administrador apenas para o pequeno auxiliar USB do XSPtune. No macOS,
uma janela do Terminal pede sua senha, então o XSPtune nunca a vê; no Linux, o sistema pede. O aplicativo, seus
arquivos e o registro ficam na sua conta de usuário. [Direitos de administrador](../platforms.md#administrator-rights)
(em inglês) explica os detalhes.

![Captura de tela da tela Equalizador do XSPtune: uma curva de resposta de frequência acima de um controle deslizante de nível geral e dez controles de banda.](../images/xsptune-equalizer-pt.png)

**Ajuda**, na barra lateral, responde às dúvidas comuns.

### Linha de comando

Execute `xsptune` sem argumentos para ver o estado da caixa e a próxima etapa.

```sh
xsptune backup                  # backup completo; o primeiro é sua referência de fábrica
xsptune show                    # avisos, nome Bluetooth e equalizador atuais
xsptune tones -12               # todos os avisos 12 dB abaixo do original
xsptune name "Caixa de som da cozinha"  # novo nome Bluetooth
xsptune apply                   # mostra as alterações, pede confirmação, grava e verifica
```

`backup` e `apply` mudam a caixa para o modo de manutenção (usado para ler e gravar a memória) e pedem
sua senha para o auxiliar USB. Não execute o próprio `xsptune` com `sudo`. Para desfazer todas as alterações,
execute `xsptune reset all` e depois `xsptune apply`.

<details>
<summary>Todos os comandos</summary>

| Comando | Requisitos | Descrição |
|---|---|---|
| *(nenhum comando)* | — | Mostra o estado da caixa, seus backups e a próxima etapa |
| `doctor` | — | Verifica Python, libusb, permissões e conexão, e explica como resolver problemas |
| `status` | Caixa de som conectada | Detecta a caixa e mostra informações do firmware |
| `maintenance` | Modo normal | Muda para o carregador USB (`backup` e `apply` fazem isso automaticamente) |
| `backup` | Caixa conectada, senha | Lê toda a memória flash; o primeiro backup é salvo como `original.bin` |
| `show [tones\|config\|eq] [--json]` | — | Mostra os valores atuais, incluindo alterações pendentes |
| `tones DB [--only NAME…]` | — | Define um nível em relação ao nível total (≤ 0, múltiplo de 1,5) |
| `sounds SOUND [--only NAME…]` | — | Define um som: `original` ou um conjunto (`xsptune sets list`); mantém os níveis |
| `sets list\|guide\|folder` | — | Lista os conjuntos, mostra o guia para criar um e a pasta de conjuntos |
| `sets design RECIPE` / `sets convert --name N TONE=FILE…` | lame, ffmpeg | Cria um conjunto a partir de uma receita ou de arquivos de áudio |
| `sets import [PATH]` / `sets remove KEY` | — | Importa um conjunto (sem caminho: os novos na pasta de conjuntos) ou remove um |
| `name TEXT` | — | Define um novo nome Bluetooth (1 a 31 bytes) |
| `eq {main,eq2,post} [--global DB] [--band N:DB]` | — | Define os valores do equalizador |
| `reset {all,tones,name,eq}` | — | Restaura os valores da referência de fábrica |
| `plan` | — | Lista as alterações pendentes, os setores a gravar e o estado do checksum |
| `apply [--yes]` | Caixa conectada, senha | Mostra o plano, pede confirmação, grava e verifica (`--yes` ignora a pergunta) |
| `discard` | — | Descarta alterações pendentes |
| `gui` | Interface instalada | Abre o aplicativo |
| `language [CODE\|auto]` | — | Mostra ou define o idioma |
| `adopt-original FILE` | — | Usa um backup completo anterior como referência de fábrica |

</details>

## Conjuntos de sons

Um conjunto de sons substitui os avisos da caixa. O XSPtune inclui quatro conjuntos originais (Soft, Classic,
Crystal e Minimal), sintetizados para esta caixa e calibrados para que todos os avisos tenham o mesmo volume na caixa.
Escolha um em **Avisos** ou com `xsptune sounds soft`.

Você também pode criar seu próprio conjunto a partir de uma descrição ou de seus arquivos de áudio, por conta
própria ou com um agente de IA. **Avisos → Conjuntos → Criar com IA…** copia instruções prontas, e
`xsptune sets guide` mostra o guia completo ([Conjuntos de sons personalizados](../custom-sets.md), em inglês).
Os conjuntos são criados em `~/Documents/XSPtune/Sets`, e o XSPtune oferece importar os novos que encontrar
nessa pasta. Antes de usar um conjunto, o XSPtune verifica se cada aviso tem exatamente o tamanho e o formato do
arquivo de fábrica que substitui.

Os avisos de chamada recebida e de números usam outro formato e ainda não podem ser substituídos.

## Idiomas

O XSPtune segue o idioma do sistema e está disponível em English, 中文 (简体), हिन्दी, Español, العربية,
Français, বাংলা, Português, Русский e Bahasa Indonesia.

```sh
xsptune language fr      # usar francês a partir de agora
xsptune language auto    # voltar a seguir o idioma do sistema
```

As versões em inglês e espanhol são revisadas pelos responsáveis pelo projeto. As outras traduções foram
elaboradas com a ajuda de IA; correções de falantes nativos são bem-vindas (veja [Contribuição](../../CONTRIBUTING.md),
em inglês).

## Seus dados

Backups e configurações são armazenados em `~/.xsptune/` (é possível escolher outra pasta com `XSPTUNE_HOME`).
Os backups contêm o firmware do fabricante e dados pessoais, como pareamentos Bluetooth e o endereço MAC.
**Não os compartilhe**, inclusive ao relatar um problema.

## Outras caixas de som

O Sound Pocket usa o chip JieLi JL701N (BR28), e o XSPtune funciona com o chip, não com algo específico da
Xiaomi. Outras caixas com o mesmo chip e a mesma estrutura de SDK podem funcionar, mas apenas o Sound Pocket foi
testado. O XSPtune sempre faz um backup completo primeiro e se recusa a gravar quando não reconhece
o layout da memória ou o firmware. [Outros dispositivos](../platforms.md#other-devices) (em inglês) traz mais
detalhes.

## Como funciona

No modo normal, a caixa expõe o protocolo de configuração da JieLi pela porta serial USB; no modo de
manutenção, expõe um carregador USB em sua ROM. O XSPtune lê e grava a memória flash pelo carregador, então cada
gravação é verificada imediatamente. As alterações são preparadas em uma cópia descriptografada da memória,
os checksums são recalculados e somente os setores de 4 KiB diferentes são gravados. [Protocolo](../protocol.md)
e [Formatos de arquivo](../formats.md) (em inglês) descrevem cada etapa.

## Suporte

- Problemas comuns: **Ajuda** na barra lateral do aplicativo.
- Dúvidas e relatos de bugs: [issues do GitHub](https://github.com/orecchiante/xsptune/issues). Inclua o que você
  fez, seu sistema e a versão do XSPtune (mostrada no rodapé da barra lateral), mas nunca seus backups.
- Problemas de segurança: consulte a [política de segurança](../../SECURITY.md) (em inglês).

## Contribuição

São bem-vindas traduções, testes no Linux e no Windows e relatos sobre outras caixas JL701N.
[Contribuição](../../CONTRIBUTING.md) (em inglês) explica como executar os testes e o que nunca anexar a um
relato; [AGENTS.md](../../AGENTS.md) (em inglês) descreve o código e suas regras de segurança.

## Créditos

- [kagaimiq/jl-uboot-tool](https://github.com/kagaimiq/jl-uboot-tool) e
  [kagaimiq/jielie](https://kagaimiq.github.io/jielie/), pelo protocolo do carregador e a documentação do chip.
- O SDK público JL701N da JieLi, pelos formatos de arquivo.

Os conjuntos de sons do XSPtune são sintetizados do zero por `tools/tone_sets.py`; não contêm amostras nem áudio
de fábrica. Os avisos de fábrica da caixa nunca são incluídos. O carregador da JieLi é baixado de
jl-uboot-tool em um commit fixo e verificado por SHA-256; ele não é distribuído com o XSPtune.

## Licença

[MIT](../../LICENSE) © XSPtune contributors.
