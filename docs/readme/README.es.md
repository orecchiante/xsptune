# <img src="../../src/xsptune/gui/resources/xsptune.png" alt="" width="48" height="48" align="top"> XSPtune

[![Checks](https://github.com/orecchiante/xsptune/actions/workflows/checks.yml/badge.svg)](https://github.com/orecchiante/xsptune/actions/workflows/checks.yml)
[![Última versión](https://img.shields.io/github/v/release/orecchiante/xsptune)](https://github.com/orecchiante/xsptune/releases/latest)
[![Licencia: MIT](https://img.shields.io/badge/license-MIT-blue)](../../LICENSE)

Personaliza los avisos, el nombre Bluetooth y el ecualizador del parlante Xiaomi Sound Pocket.

[English](../../README.md) · [简体中文](README.zh.md) · [हिन्दी](README.hi.md) · **Español** · [العربية](README.ar.md) · [Français](README.fr.md) · [বাংলা](README.bn.md) · [Português](README.pt.md) · [Русский](README.ru.md) · [Bahasa Indonesia](README.id.md)

![Captura de la pantalla Avisos de XSPtune: un sonido y un nivel para todos los avisos, y la lista de cada aviso con su sonido, su nivel y un botón para escucharlo.](../images/xsptune-tones-es.png)

XSPtune es una aplicación de escritorio y una herramienta de línea de comandos para el Xiaomi Sound Pocket
(MDZ-37-DB). Cambia los avisos (los sonidos breves que el parlante reproduce al encenderse, conectarse o quedarse
con poca batería), el nombre Bluetooth y el ecualizador. Estos ajustes se guardan en la memoria flash del
parlante, así que antes del primer cambio XSPtune hace un respaldo completo, verifica cada escritura con él y
puede devolver todo a esos valores.

> [!WARNING]
> XSPtune escribe en la memoria flash del parlante. Verifica cada paso y no cambia nada más que los avisos,
> el nombre y el ecualizador, pero lo usas bajo tu responsabilidad. Lee primero
> [Seguridad y recuperación](../safety.md) (en inglés). XSPtune no tiene relación con Xiaomi ni con JieLi.

## Contenido

- [Funciones](#funciones)
- [Requisitos](#requisitos)
- [Instalación](#instalación)
- [Uso](#uso)
- [Conjuntos de sonidos](#conjuntos-de-sonidos)
- [Idiomas](#idiomas)
- [Tus datos](#tus-datos)
- [Otros parlantes](#otros-parlantes)
- [Cómo funciona](#cómo-funciona)
- [Soporte](#soporte)
- [Contribuir](#contribuir)
- [Créditos](#créditos)
- [Licencia](#licencia)

## Funciones

| Función | Estado en el parlante de referencia |
|---|---|
| Bajar los avisos, uno por uno o todos, en pasos de 1,5 dB | ✅ Verificado (−12 y −18 dB) |
| Reemplazar los avisos por un conjunto de sonidos: uno de los cuatro de XSPtune o uno propio | ✅ Verificado (conjunto Suave; los demás siguen los mismos pasos) |
| Cambiar el nombre Bluetooth | ✅ Verificado |
| Ajustar el ecualizador (nivel general y bandas) | ✅ Verificado |
| Volver cualquiera de los anteriores a los valores de tu primer respaldo | ✅ Verificado |
| Respaldo completo de la memoria flash de 1 MiB, hecho antes del primer cambio | ✅ Verificado |
| Volumen de los avisos, volumen inicial y tiempo de apagado automático | ❌ No disponible: el firmware del parlante los ignora |

[Formatos de archivo](../formats.md) (en inglés) explica cada elemento en detalle.

## Requisitos

| Sistema | Estado |
|---|---|
| macOS 12 o posterior (Apple Silicon o Intel) | Probado con el parlante en Apple Silicon |
| Linux | Solo pruebas automáticas |
| Windows 10 u 11 | Experimental; solo pruebas automáticas |

También necesitas un cable USB-C **de datos** (algunos cables solo cargan) y, para respaldar y escribir:

- **macOS:** [libusb](https://libusb.info) (con [Homebrew](https://brew.sh): `brew install libusb`) y las
  herramientas de línea de comandos de Apple (`xcode-select --install`).
- **Linux:** `libusb-1.0-0` y polkit (`pkexec`), o la [regla udev](../platforms.md) (en inglés).
- **Windows:** `libusb-1.0.dll` y el controlador WinUSB, instalado con [Zadig](https://zadig.akeo.ie).

Para crear tus propios conjuntos de sonidos también hacen falta `ffmpeg` y `lame`. En la aplicación,
**Ayuda → Requisitos…** revisa todo esto y abre el comando o la página oficial de instalación de lo que falte.

## Instalación

1. Descarga el archivo para tu sistema desde la [última versión](https://github.com/orecchiante/xsptune/releases/latest):
   - macOS: `XSPtune-X.Y.Z-macOS.zip`. Descomprímelo y mueve **XSPtune.app** a Aplicaciones.
   - Linux: `XSPtune-X.Y.Z-Linux.tar.gz`. Extráelo y ejecuta `xsptune/xsptune-launcher.sh`.
   - Windows: `XSPtune-X.Y.Z-Windows.zip`. Extráelo y abre `XSPtune.exe` (`XSPtune.cmd` hace lo mismo como
     un script simple que puedes leer).
2. Ábrelo. La primera vez, una ventana de terminal explica qué va a instalar y espera a que presiones Enter.
   Luego instala [uv](https://docs.astral.sh/uv/) (el instalador de Python de Astral, si falta) y XSPtune, que
   viene dentro de la descarga; uv descarga Python y Qt desde sus fuentes oficiales. Todo queda en tu carpeta de
   usuario, sin permisos de administrador. Esto descarga unos 200 MB, una sola vez. Las siguientes veces abre
   XSPtune directamente.

Los lanzadores llevan XSPtune (unos 0,6 MB) pero ningún programa de terceros, así que Python, Qt y libusb se
mantienen al día. No están firmados, por lo que el sistema avisa la primera vez:

- **macOS:** abre XSPtune.app una vez y luego elige Ajustes del Sistema → Privacidad y seguridad →
  **Abrir igualmente**.
- **Windows:** en el aviso de SmartScreen, elige **Más información** → **Ejecutar de todas formas**.

Para desinstalar, elige **Ayuda → Desinstalar XSPtune…** en la aplicación. XSPtune se cierra y una ventana de
terminal lo elimina junto con sus accesos directos (en macOS, XSPtune.app va a la Papelera) y luego pregunta si
borrar tus respaldos; por defecto se conservan en `~/.xsptune`. uv queda instalado porque otros programas pueden
usarlo; la [documentación de uv](https://docs.astral.sh/uv/getting-started/installation/#uninstallation) (en
inglés) explica cómo quitarlo.

<details>
<summary>Instalar desde el código fuente</summary>

Con Python 3.11 o posterior (probado con 3.11 y 3.15), desde una copia de este repositorio:

```sh
uv tool install '.[gui]'
```

También funcionan `pipx install '.[gui]'` y `pip install '.[gui]'`. `xsptune` es la herramienta de línea de
comandos y `xsptune-gui` la aplicación.

</details>

## Uso

### Aplicación

1. Conecta el parlante con un cable USB de datos y enciéndelo.
2. En **Inicio**, elige **Hacer el primer respaldo**. XSPtune lo guarda como tu referencia de fábrica.
3. Cambia los avisos en **Avisos**, el ecualizador en **Ecualizador** o el nombre Bluetooth en **Nombre**.
   Todavía nada llega al parlante; ▶ reproduce cada aviso tal como sonará.
4. Elige **Revisar y escribir…**, revisa la lista de cambios y escríbelos.
5. Desconecta el cable, espera unos 10 segundos y enciende el parlante con su botón.

Respaldar y escribir necesitan permisos de administrador solo para el pequeño ayudante USB de XSPtune. En macOS
una ventana de Terminal pide tu contraseña, así que XSPtune nunca la ve; en Linux la pide el sistema. La
aplicación, tus archivos y su registro quedan en tu cuenta de usuario.
[Permisos de administrador](../platforms.md#administrator-rights) (en inglés) explica los detalles.

![Captura de la pantalla Ecualizador de XSPtune: una curva de respuesta en frecuencia sobre un deslizador de nivel general y diez deslizadores de banda.](../images/xsptune-equalizer-es.png)

**Ayuda**, en la barra lateral, responde los problemas frecuentes.

### Línea de comandos

Ejecuta `xsptune` sin nada más para ver el estado del parlante y el paso siguiente.

```sh
xsptune backup                  # respaldo completo; el primero es tu referencia de fábrica
xsptune show                    # avisos, nombre Bluetooth y ecualizador actuales
xsptune tones -12               # todos los avisos 12 dB por debajo del original
xsptune name "Parlante cocina"  # nuevo nombre Bluetooth
xsptune apply                   # muestra los cambios, pide confirmación, escribe y verifica
```

`backup` y `apply` pasan el parlante a modo de mantenimiento (el modo que se usa para leer y escribir su
memoria) y piden tu contraseña para el ayudante USB. No ejecutes `xsptune` con `sudo`. Para deshacer todos los
cambios, ejecuta `xsptune reset all` y luego `xsptune apply`.

<details>
<summary>Todos los comandos</summary>

| Comando | Necesita | Descripción |
|---|---|---|
| *(sin comando)* | — | Muestra el estado del parlante, tus respaldos y el paso siguiente |
| `doctor` | — | Revisa Python, libusb, los permisos y la conexión, y explica cómo resolver problemas |
| `status` | Parlante conectado | Detecta el parlante y muestra información del firmware |
| `maintenance` | Modo normal | Pasa al cargador USB (`backup` y `apply` lo hacen solos) |
| `backup` | Parlante conectado, contraseña | Lee toda la memoria flash; el primer respaldo se guarda como `original.bin` |
| `show [tones\|config\|eq] [--json]` | — | Muestra los valores actuales, con los cambios pendientes |
| `tones DB [--only NOMBRE…]` | — | Fija un nivel respecto del nivel completo (≤ 0, múltiplo de 1,5) |
| `sounds SONIDO [--only NOMBRE…]` | — | Fija un sonido: `original` o un conjunto (`xsptune sets list`); mantiene los niveles |
| `sets list\|guide\|folder` | — | Lista los conjuntos, muestra la guía para crear uno, muestra la carpeta de conjuntos |
| `sets design RECETA` / `sets convert --name N AVISO=ARCHIVO…` | lame, ffmpeg | Crea un conjunto a partir de una receta o de archivos de audio |
| `sets import [RUTA]` / `sets remove CLAVE` | — | Importa un conjunto (sin ruta: los nuevos de la carpeta de conjuntos) o elimina uno |
| `name TEXTO` | — | Fija un nuevo nombre Bluetooth (1 a 31 bytes) |
| `eq {main,eq2,post} [--global DB] [--band N:DB]` | — | Fija valores del ecualizador |
| `reset {all,tones,name,eq}` | — | Vuelve los valores a la referencia de fábrica |
| `plan` | — | Lista los cambios pendientes, los sectores que se escribirán y el estado de las sumas de verificación |
| `apply [--yes]` | Parlante conectado, contraseña | Muestra el plan, pide confirmación, escribe y verifica (`--yes` omite la pregunta) |
| `discard` | — | Descarta los cambios pendientes |
| `gui` | Interfaz instalada | Abre la aplicación |
| `language [CÓDIGO\|auto]` | — | Muestra o cambia el idioma |
| `adopt-original ARCHIVO` | — | Usa un respaldo completo anterior como referencia de fábrica |

</details>

## Conjuntos de sonidos

Un conjunto de sonidos reemplaza los avisos del parlante. XSPtune incluye cuatro conjuntos originales (Suave,
Clásico, Cristal y Mínimo), sintetizados para este parlante y calibrados para que todos los avisos suenen igual
de fuerte en él. Elige uno en **Avisos** o con `xsptune sounds soft`.

También puedes crear tu propio conjunto a partir de una descripción o de tus propios archivos de audio, por tu
cuenta o con un agente de IA. **Avisos → Conjuntos → Crear con IA…** copia instrucciones listas para usar, y
`xsptune sets guide` muestra la guía completa ([Conjuntos propios](../custom-sets.md), en inglés). Los
conjuntos se crean en `~/Documents/XSPtune/Sets`, y XSPtune ofrece importar los nuevos que encuentra ahí. Antes
de que un conjunto se pueda usar, XSPtune comprueba que cada aviso tenga exactamente el tamaño y el formato del
archivo de fábrica que reemplaza.

Los avisos de llamada entrante y de números usan otro formato y todavía no se pueden reemplazar.

## Idiomas

XSPtune sigue el idioma del sistema y está disponible en English, 中文 (简体), हिन्दी, español, العربية,
français, বাংলা, português, русский y Bahasa Indonesia.

```sh
xsptune language es      # usar español de ahora en adelante
xsptune language auto    # volver a seguir el idioma del sistema
```

El inglés y el español los revisan los mantenedores. Las demás traducciones se redactaron con ayuda de IA; las
correcciones de hablantes nativos son bienvenidas (ver [Contribuir](../../CONTRIBUTING.md), en inglés).

## Tus datos

Los respaldos y ajustes se guardan en `~/.xsptune/` (se puede usar otra carpeta con `XSPTUNE_HOME`). Los
respaldos contienen el firmware del fabricante y datos personales, como las vinculaciones Bluetooth y la
dirección MAC. **No los compartas**, tampoco al informar un problema.

## Otros parlantes

El Sound Pocket usa el chip JieLi JL701N (BR28), y XSPtune trabaja con el chip, no con nada propio de Xiaomi.
Otros parlantes con el mismo chip y la misma estructura de SDK podrían funcionar, pero solo el Sound Pocket está
probado. XSPtune siempre hace primero un respaldo completo y se niega a escribir si no reconoce la estructura de
la memoria o el firmware. [Otros dispositivos](../platforms.md#other-devices) (en inglés) tiene los detalles.

## Cómo funciona

En modo normal, el parlante ofrece por USB serie el protocolo de configuración de JieLi; en modo de
mantenimiento, ofrece un cargador USB que está en su ROM. XSPtune lee y escribe la memoria flash a través del
cargador, así que cada escritura se verifica de inmediato. Los cambios se preparan sobre una copia descifrada de
la memoria, se recalculan las sumas de verificación y solo se escriben los sectores de 4 KiB que cambian.
[Protocolo](../protocol.md) y [Formatos de archivo](../formats.md) (en inglés) describen cada paso.

## Soporte

- Problemas frecuentes: **Ayuda**, en la barra lateral de la aplicación.
- Preguntas y errores: [issues de GitHub](https://github.com/orecchiante/xsptune/issues). Indica qué hiciste, tu
  sistema y la versión de XSPtune (aparece al pie de la barra lateral), pero nunca adjuntes tus respaldos.
- Problemas de seguridad: ver la [política de seguridad](../../SECURITY.md) (en inglés).

## Contribuir

Son bienvenidas las traducciones, las pruebas en Linux y Windows, y los informes de otros parlantes JL701N.
[Contribuir](../../CONTRIBUTING.md) (en inglés) explica cómo ejecutar las pruebas y qué no adjuntar nunca a un
informe; [AGENTS.md](../../AGENTS.md) describe el código y sus reglas de seguridad.

## Créditos

- [kagaimiq/jl-uboot-tool](https://github.com/kagaimiq/jl-uboot-tool) y
  [kagaimiq/jielie](https://kagaimiq.github.io/jielie/), por el protocolo del cargador y la documentación del
  chip.
- El SDK público del JL701N de JieLi, por los formatos de archivo.

Los conjuntos de sonidos de XSPtune se sintetizan desde cero con `tools/tone_sets.py`; no contienen muestras ni
audio de fábrica. Los avisos de fábrica del parlante nunca se incluyen. El cargador de JieLi se descarga de
jl-uboot-tool en un commit fijo y se comprueba con SHA-256; no se distribuye con XSPtune.

## Licencia

[MIT](../../LICENSE) © XSPtune contributors.
