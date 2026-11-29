# XSPtune

**Respalda, inspecciona y ajusta el parlante Bluetooth Xiaomi Sound Pocket (MDZ-37-DB).** Baja el
volumen de los avisos o dales un sonido nuevo, cambia el nombre del parlante, ajusta la ecualización y
devuelve avisos, nombre y ecualización a los valores de tu primer respaldo cuando quieras. El comando es `xsptune`.

> [!NOTE]
> **Otros parlantes.** El Sound Pocket usa el chip JieLi JL701N (BR28), y XSPtune se comunica con
> el chip, no con nada propio de Xiaomi. Otros equipos JL701N/BR28 con la misma estructura de SDK
> podrían funcionar, pero solo el Sound Pocket está probado. XSPtune siempre hace primero un
> respaldo completo y se niega a escribir si no reconoce la estructura de la flash o el firmware.
> Detalles en [docs/platforms.md](docs/platforms.md#other-devices) (en inglés).

> [!WARNING]
> La herramienta reescribe partes de la memoria flash del parlante. Verifica cada paso y se niega
> a tocar algo distinto de avisos, configuración y ecualización, pero la usas bajo tu responsabilidad.
> Lee primero [docs/safety.md](docs/safety.md). Sin relación con Xiaomi ni JieLi.

## Qué hace

| Función | Estado en la unidad de referencia |
|---|---|
| Respaldo crudo completo (1 MiB) | ✅ verificado |
| Bajar los avisos (por aviso, en pasos de 1,5 dB) | ✅ verificado (−12 y −18 dB) |
| Cambiar el sonido de los avisos por un set: los de XSPtune (Suave, Clásico, Cristal, Mínimo) o uno propio | ✅ verificado (Suave); los sets propios usan la misma escritura |
| Cambiar el nombre Bluetooth | ✅ verificado |
| Ajustar la ecualización | ✅ verificado |
| Volver al original | ✅ verificado |
| Volumen de avisos, volumen inicial, apagado automático | ❌ este firmware los ignora |

## Instalación

Descarga el lanzador para tu sistema desde la [última versión](../../releases/latest):

| Sistema | Archivo | Estado |
|---|---|---|
| macOS (Apple Silicon o Intel) | `XSPtune-X.Y.Z-macOS.zip` → arrastra `XSPtune.app` a Aplicaciones | Probado (Apple Silicon) |
| Linux | `XSPtune-X.Y.Z-Linux.tar.gz` → ejecuta `xsptune/xsptune-launcher.sh` | Sin probar |
| Windows 10/11 | `XSPtune-X.Y.Z-Windows.zip` → ejecuta `XSPtune\XSPtune.cmd` | Experimental |

El lanzador pesa unos pocos KB: **XSPtune no incluye Python, Qt ni libusb.** La primera vez que lo abres,
una ventana de terminal explica qué va a hacer y, cuando presionas Enter, instala desde fuentes oficiales:
[uv](https://docs.astral.sh/uv/) (el instalador de Python de Astral, solo si falta) y luego Python 3.15, Qt y
XSPtune con `uv tool install` (unos 200 MB, una sola vez, en tu carpeta de usuario; sin contraseña de
administrador). Las siguientes veces abre XSPtune directo. En Linux queda en el menú de aplicaciones y en
Windows en el menú Inicio.

Los lanzadores no están firmados (eso requiere una cuenta pagada de Apple o Microsoft), así que el sistema
avisa la primera vez:
* macOS: abre `XSPtune.app` y luego Ajustes del Sistema → Privacidad y seguridad → **Abrir igualmente**.
* Windows: SmartScreen → **Más información** → **Ejecutar de todas formas**.

Para desinstalar: `uv tool uninstall xsptune` y borra el lanzador. Tus respaldos en `~/.xsptune` se
mantienen; borra también esa carpeta si ya no los necesitas (guarda tus vinculaciones Bluetooth).

**Lo que XSPtune necesita del sistema** también se instala aparte, para que se mantenga al día. **Ayuda →
Requisitos…** lo revisa, abre una terminal con el comando oficial de instalación o enlaza a la página
oficial; además se abre sola al iniciar si falta algo obligatorio:

* Un cable USB-C de datos.
* Para respaldar y escribir: **libusb** y permisos de administrador para el pequeño ayudante USB de XSPtune
  ([docs/platforms.md](docs/platforms.md#administrator-rights), en inglés). XSPtune nunca se ejecuta como root.
  * macOS: `brew install libusb` ([Homebrew](https://brew.sh)) y las herramientas de línea de comandos de
    Apple (`xcode-select --install`), cuyo Python ejecuta el ayudante.
  * Linux: `libusb-1.0-0` y polkit (`pkexec`), o la regla udev (sin contraseña).
  * Windows: `libusb-1.0.dll` y el controlador WinUSB para `4c4a:3442` (Zadig).
* Solo para crear tus propios sets de sonidos: `ffmpeg` y `lame`.

Desde el código fuente (Python 3.11 o posterior): `uv tool install '.[gui]'`, `pipx install '.[gui]'` o
`pip install '.[gui]'`; `xsptune` es la línea de comandos y `xsptune-gui` la app.

## Interfaz gráfica

El lanzador abre la app (desde el código fuente: `xsptune gui` o `xsptune-gui`). Tiene las mismas funciones y algunos extras: un ecualizador con la curva de respuesta en vivo, un botón
▶ para escuchar cada aviso con el sonido y el nivel elegidos antes de escribirlo, una lista de cambios
preparados que puedes descartar uno por uno y una pantalla de revisión que lista exactamente qué se va a
escribir. En Avisos → Sets ▾ → **Create with AI…** la app escribe instrucciones para que un agente de IA
te haga un set de sonidos (ver más abajo). Para el respaldo y la escritura necesita permisos de administrador: en macOS se abre una ventana de
Terminal donde escribes tu contraseña, así que XSPtune nunca la ve. Al aceptarla, XSPtune vuelve al
frente y la ventana de Terminal se cierra sola unos segundos después de terminar.

## Sets de sonidos

Los avisos del parlante se pueden reemplazar por un **set de sonidos**. XSPtune trae cuatro sets
originales (Suave, Clásico, Cristal y Mínimo), sintetizados para este parlante y calibrados para que todos
los avisos suenen igual de fuerte en él. Elige uno en Avisos (o `xsptune sounds soft`), escúchalo con ▶,
revisa y escribe.

También puedes crear tu propio set, a partir de una descripción o de tus propios audios, solo o con un
agente de IA (Codex, Claude Code…): `xsptune sets guide` muestra la guía y, en la app, Avisos → Sets ▾ →
**Create with AI…** copia instrucciones listas para usar. Los sets se crean en `~/Documents/XSPtune/Sets`
y XSPtune ofrece importar los nuevos que aparecen ahí. Cada set importado se valida byte por byte antes de
poder usarse: cada aviso debe tener el tamaño y el formato exactos del archivo de fábrica que reemplaza.
Crear un set requiere `lame` y `ffmpeg`; importarlo y usarlo, no. Los créditos del material de terceros
de un set (por ejemplo, muestras CC BY) se guardan con él y se muestran en la app.

Los avisos de llamada entrante y de números usan otro formato y todavía no se pueden reemplazar.

## Uso rápido

Conecta el parlante con un cable USB de datos y enciéndelo. Ejecuta `xsptune` cuando quieras para ver
en qué paso estás y qué sigue.

```sh
xsptune backup                 # la primera vez: respaldo completo, guardado como referencia de fábrica
xsptune show                   # avisos, nombre Bluetooth y ecualización
xsptune tones -12              # todos los avisos 12 dB más bajos que el original
xsptune apply                  # muestra el plan, pide confirmación, escribe y verifica
```

`backup` y `apply` pasan el parlante a modo de mantenimiento por su cuenta y piden tu contraseña (solo para el
ayudante USB; no ejecutes `xsptune` con `sudo`).
Al terminar, desconecta el cable, espera unos 10 segundos y enciende el parlante con su botón.

Para cambiar el sonido de los avisos: `xsptune sounds soft` (o `xsptune sets list` para ver los sets).
Para volver atrás: `xsptune reset all`, luego `plan` y `apply`.

¿Modificaste el parlante antes de usar xsptune? Tras el primer `backup`, usa `xsptune adopt-original RESPALDO_DE_FABRICA.bin`
para que la referencia de fábrica sea la correcta.

Si algo falla, `xsptune doctor` revisa los requisitos y dice cómo resolverlos. La herramienta usa el idioma del sistema y viene en los diez idiomas más hablados. Para cambiarlo:
`xsptune language` muestra el actual y los disponibles, `xsptune language es` lo fija, `xsptune language auto`
vuelve al del sistema y `xsptune --lang fr <comando>` lo cambia solo para ese comando.

Requisitos: Python 3.11+ (probado con 3.11 y 3.15), un cable USB-C de datos y, para respaldar y escribir,
libusb (`brew install libusb` en macOS) y permisos de administrador para el pequeño ayudante USB de XSPtune;
la app, tus archivos y el registro siguen con tu usuario. En macOS también hacen falta las Command Line Tools
de Apple (`xcode-select --install`), cuyo Python ejecuta el ayudante; el primer respaldo lo instala en
`/Library/Application Support/XSPtune/usb-helper` y pide tu contraseña con `sudo` en Terminal. Puedes cancelar
hasta que se acepte la contraseña; una vez abierto el parlante, el respaldo o la escritura llegan hasta el final.
Probado en macOS con Apple Silicon; Linux y Windows sin probar.

Tus datos quedan en `~/.xsptune/`: contienen firmware del fabricante y datos personales (emparejamientos,
MAC). **No los compartas.** Documentación técnica en inglés: [docs/](docs/) y [AGENTS.md](AGENTS.md).
