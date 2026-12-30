![Samurai Warriors 2: Xtreme Legends Recompiled Logo](sw2xl-recomp-logo.png)

# sw2xl-recomp

[Español](#español) | [English](#english)

## Español

Recompilación para PC de **Samurai Warriors 2: Xtreme Legends** (USA/Europe) con ReXGlue SDK 0.16.1. El proyecto arranca el juego base con **Title Update #3** y carga `SW2XL_US.dll` como módulo XL. El objetivo es jugar XL en PC; el juego base y la actualización son requisitos técnicos de esa ejecución.

Los identificadores generados `samurai_warriors_2` y `samurai_warriors_2_SW2XL_US` se conservan porque forman parte de la ABI y del código generado de ReXGlue. El nombre público del repositorio, el bundle y la documentación es `sw2xl-recomp`.

### Launcher (Windows)

La forma más sencilla de instalar y jugar:

1. Haz doble clic en `launcher.cmd`.
2. Si faltan Visual Studio 2026, Git o Python 3, pulsa **Instalar lo que falta**. Se abre el instalador oficial de Visual Studio con lo necesario ya marcado; pulsa **Instalar** allí y espera a que termine.
3. Arrastra a la ventana el ISO del juego, el archivo de Title Update #3 y la carpeta de DLC, juntos o por separado. El launcher reconoce cada uno y rechaza los de otros juegos o versiones.
4. Pulsa **Instalar** y, cuando termine, **Jugar**.

El launcher descarga ReXGlue SDK con sus submódulos en `rexglue-sdk`, extrae el ISO en `Samurai Warriors 2 (USA, Europe)`, junto a la carpeta del proyecto, y ejecuta `build.ps1`. Si el proyecto ya está dentro del SDK, usa ese. Los archivos originales no se modifican. Si cancelas o algo falla, la siguiente instalación aprovecha lo que ya estaba hecho; el registro queda en `out/launcher/logs`.

En **Configuración** se eligen el modo de pantalla (ventana, pantalla completa sin bordes o exclusiva), el tamaño de la ventana, el monitor, la resolución interna, el suavizado, el filtrado anisotrópico, Direct3D 12 o Vulkan, el mando, la sincronización vertical y el sonido en segundo plano. Se guarda en `launcher.ini` y solo se aplica al jugar desde el launcher.

### Launcher (Linux)

Ejecuta `./launcher.sh` y sigue los mismos pasos: suelta el ISO, el Title Update #3 y la carpeta de DLC en la ventana, pulsa **Instalar** y después **Jugar**. Si falta algún programa para compilar, el launcher muestra la orden que lo instala en Arch, Debian/Ubuntu o Fedora. Los ajustes son los mismos, salvo que en Linux siempre se usa Vulkan y SDL.

La ventana necesita Python 3, GTK 4 y PyGObject: `gtk4 python-gobject` (Arch), `gir1.2-gtk-4.0 python3-gi` (Debian y Ubuntu) o `gtk4 python3-gobject` (Fedora). Sin ellos funciona desde la terminal:

```bash
./launcher.sh --install juego.iso TU_15KU1UL_000000C000000.00000000000O3 '/ruta/a/Samurai Warriors 2 XL'
./launcher.sh --play
```

Las secciones siguientes explican el mismo proceso a mano.

### Actualizar

En **Configuración** del launcher:

- **Actualizar launcher** trae la última versión del proyecto, que incluye el launcher, y lo vuelve a abrir. Necesita que hayas descargado el proyecto con `git clone`, y nunca sobrescribe tus cambios. Si hay mejoras para el juego, avisa de que pulses **Recompilar**.
- **Actualizar ReXGlue** vuelve a compilar el juego con la versión de ReXGlue indicada en `samurai_warriors_2_manifest.toml`, que es la probada con el juego. La descarga en `rexglue-sdk`, dentro del proyecto, y no toca el SDK que ya tuvieras. Si cancelas o algo falla, el juego queda como estaba. Las partidas no cambian.

En Linux también sirven `./launcher.sh --update-launcher` y `./launcher.sh --update-rexglue`.

### Traducción al español

Con el juego instalado, pulsa **Instalar parche a Español** en el launcher. Parchea tu propia copia, en una carpeta aparte y con partidas aparte. Consulta [translation/README.md](translation/README.md).

### Voces en japonés

Pulsa **Instalar voces en japonés** en el launcher y elige la carpeta o el ISO de *Sengoku Musou 2 with Moushouden* (Japón, Xbox 360). Cambia las voces, los sonidos de batalla y las cinemáticas, con los textos en inglés o en español. Consulta [voices/README.md](voices/README.md).

### Requisitos

- Código fuente de ReXGlue SDK 0.16.1 para Windows AMD64 o Linux AMD64.
- Visual Studio 2026 Community con C++ (Windows), LLVM/Clang, CMake 3.25+ y Ninja.
- Git y Python 3. ReXGlue usa Python para compilar glslang.

  Para instalarlo todo a mano en Windows, descarga [vs_community.exe](https://aka.ms/vs/stable/vs_community.exe) y ejecuta en su carpeta:

  ```powershell
  .\vs_community.exe --add Microsoft.VisualStudio.Workload.NativeDesktop --add Microsoft.VisualStudio.Component.VC.Tools.x86.x64 --add Microsoft.VisualStudio.Component.VC.Llvm.Clang --add Microsoft.VisualStudio.Component.VC.CMake.Project --add Microsoft.VisualStudio.Component.Windows11SDK.26100 --add Microsoft.VisualStudio.Component.Git --add Component.CPython39.x64
  ```

- Una extracción legal de **Samurai Warriors 2 (USA, Europe)**.
- El contenedor original de **Title Update #3** correspondiente a esa versión: `TU_15KU1UL_000000C000000.00000000000O3`.
- Una carpeta con los paquetes STFS (`LIVE`, `PIRS` o `CON`) de una copia legal de **Samurai Warriors 2: Xtreme Legends**, incluido el paquete que contiene `SW2XL_US.dll`.

### Estructura requerida

Renombra el directorio de este repositorio a `sw2xl-recomp` y déjalo junto al SDK y los archivos extraídos:

```text
rexglue-sdk/                                # código fuente del SDK; no lo edites a mano
├── cmake/
├── include/
├── src/
├── Samurai Warriors 2 (USA, Europe)/
│   ├── default.xex                         # juego base original
│   └── data/                               # datos extraídos del juego
└── sw2xl-recomp/
```

No reemplaces el `default.xex` de la raíz: el manifiesto conserva el juego base como raíz de datos y selecciona el `default.xex` junto a `default.xexp` para generar y cargar Title Update #3.

### Compilar (Windows)

1. Extrae el juego base en `Samurai Warriors 2 (USA, Europe)`.
2. Conserva el contenedor original de Title Update #3 y la carpeta de paquetes XL en cualquier ubicación local.
3. Desde el directorio `sw2xl-recomp`, ejecuta el build indicando **ambas rutas**:

```powershell
.\build.ps1 -TitleUpdatePackage 'D:\Samurai Warriors 2 Title Update #3\TU_15KU1UL_000000C000000.00000000000O3' -DlcRoot 'D:\Samurai Warriors 2 XL'
```

`-TitleUpdatePackage` apunta al **archivo** del contenedor TU #3; `-DlcRoot`, a la **carpeta** de paquetes XL. Ambos parámetros son obligatorios. Si falta el archivo del Title Update o la carpeta del DLC, el script se detiene antes de configurar o compilar, incluso si quedan archivos preparados de un build anterior.

El script prepara primero Title Update #3: extrae `default.xexp` y copia el ejecutable base a `Samurai Warriors 2 Title Update #3` dentro del directorio del juego. Después extrae `SW2XL_US.dll` a la raíz del juego e importa todos los paquetes XL a `userdata` con un instalador de consola que no ejecuta el juego. Finalmente ejecuta codegen, reconfigura CMake para incorporar los destinos generados y compila. Los archivos preparados que ya existen se conservan; los paquetes de origen no se modifican. Si la extracción o importación falla, no se continúa con codegen ni con la compilación del juego.

ReXGlue busca el archivo hermano `default.xexp` y aplica el parche en memoria al cargar `default.xex`. Conserva esa copia del ejecutable sin modificar: no apliques el parche previamente con otra herramienta. Mantén también el ejecutable original en la raíz del juego.

El ejecutable resultante sigue llamándose `samurai_warriors_2.exe` por compatibilidad con el código generado y queda en `sw2xl-recomp/out/build/win-amd64-release/`.

`build-env.ps1` localiza Visual Studio 2026 y el SDK para todos los scripts de compilación.

### Recompilar después de una mejora

Después de ejecutar `build` al menos una vez y preparar TU #3 y XL, usa:

```powershell
.\rebuild.ps1
```

En Linux: `bash ./rebuild.sh`. No necesitas volver a indicar las rutas de los paquetes originales. `rebuild` comprueba que existan la configuración, las listas de código generado y los archivos preparados del juego. Reutiliza las opciones del SDK y PGO guardadas, omite la preparación del TU y XL y recompila únicamente lo que Ninja detecte como modificado, junto con sus dependencias. Codegen solo se repite si cambian sus entradas. No importa contenido a `userdata` ni limpia el build.

### Ejecutar (Windows)

Después de compilar, ejecuta desde el directorio `sw2xl-recomp`:

```powershell
.\run.ps1
```

El launcher usa ventana, XInput, emulación teclado/ratón, RTV/DSV y rutas locales de datos por defecto. Puedes sobrescribir opciones:

```powershell
.\run.ps1 --ui.fullscreen
.\run.ps1 --hid.drivers=sdl3 --no-hid.mnk_mode
.\run.ps1 --log.level=info
```

ReXGlue 0.15 agrupa las opciones por ámbito (`ui.`, `hid.`, `gpu.`, `log.`, `app.`, `title.`). `--input_backend` y `--gpu_plugin` ya no existen; usa `--hid.drivers` y `--gpu.driver`.

### Instalar contenido Xtreme Legends

`build` ya importa los contenedores STFS de XL a los datos locales. Para añadir o volver a importar paquetes después, sin iniciar el juego:

```powershell
.\install-dlc.ps1 --dlc-root 'D:\Samurai Warriors 2 XL'
```

También se acepta la sintaxis nativa de PowerShell:

```powershell
.\install-dlc.ps1 -DlcRoot 'D:\Samurai Warriors 2 XL'
```

El importador busca contenedores `LIVE`, `PIRS` y `CON`, los instala mediante el gestor de contenido de ReXGlue en `sw2xl-recomp/userdata`, y nunca altera los paquetes de origen. Ejecuta `run.ps1` normalmente después de la importación.

### Datos locales y bundle

| Datos | Ubicación predeterminada |
| --- | --- |
| Partidas, perfiles y contenido XL instalado | `sw2xl-recomp/userdata` |
| Caché de shaders | `sw2xl-recomp/cache` |

Para un bundle de pruebas autocontenido:

```powershell
.\package.ps1
.\package.ps1 -Zip
```

El resultado predeterminado es `sw2xl-recomp/dist/sw2xl-test-bundle`.

### Linux

Desde el directorio `sw2xl-recomp`, ejecuta el script con las rutas de ambos paquetes:

```bash
./build.sh \
    '-DSW2_TU_PACKAGE=/path/to/TU_15KU1UL_000000C000000.00000000000O3' \
    '-DSW2_DLC_ROOT=/path/to/Samurai Warriors 2 XL'
./run.sh
```

El binario Linux es `out/build/linux-amd64-release/samurai_warriors_2`. Hay scripts adicionales para PGO, bundle y comparación de rutas Vulkan: `build-pgo-*.sh`, `run-pgo-training.sh`, `package.sh`, `run-fbo.sh` y `run-fsi.sh`.

### Notas técnicas

- El primer paso hacia el port nativo es una alternativa C++ para la conversión
  de entrada, activable con `SW2_NATIVE_INPUT=1`; `SW2_NATIVE_INPUT=verify` compara
  automáticamente contra la rutina original usando la misma muestra del mando.
  Véase [native-port.md](native-port.md)
  para el alcance, pruebas y comparación con la rutina original.

- `patch-sdk.cmake` corrige en el SDK la ruta donde se monta el contenido descargable; sin ese cambio el juego descarta el DLC XL. CMake lo ejecuta al configurar con `REXSDK_DIR`, y repetirlo no cambia nada. Un SDK ya instalado (`find_package`) debe compilarse con ese parche.
- La corrección de despacho XL se aplica tras codegen con `patch-xl-codegen.ps1`/`.sh`.
- La sincronización de eventos del juego base y XL está en `src/event_fix.cpp`.
- `samurai_warriors_2_manifest.toml` describe el juego base, la actualización y el módulo XL. No renombres sus destinos generados manualmente.
- `crash-investigation.md` conserva el análisis técnico del arreglo de eventos.

### Archivos principales

| Archivo | Propósito |
| --- | --- |
| `launcher.cmd`, `launcher/` | Instalador gráfico, configuración y botón de jugar |
| `build.ps1` / `build.sh` | Compilación Release de sw2xl-recomp |
| `rebuild.ps1` / `rebuild.sh` | Recompilación incremental sin preparar TU ni XL |
| `run.ps1` / `run.sh` | Lanzador con rutas de datos locales |
| `install-dlc.ps1` / `install-dlc.sh` | Importación de contenido XL STFS |
| `package.ps1` / `package.sh` | Bundle portátil de pruebas XL |
| `patch-sdk.cmake` | Corrección necesaria del SDK, aplicada por CMake |
| `samurai_warriors_2_manifest.toml` | Entrypoint actualizado y módulo XL |
| `sw2xl_us_config.toml` | Configuración de funciones del módulo XL |
| `src/dlc_installer.cpp` | Instalador de contenido en tiempo de ejecución |

Para el flujo habitual basta con `build` la primera vez, `rebuild` para las mejoras posteriores y `run` para jugar. `install-dlc` permite importar paquetes adicionales sin iniciar el juego. Los scripts `build-pgo-*` y `run-pgo-training` son opcionales para entrenar PGO; `package` y `run-bundle.sh` sirven para distribuir un bundle. `patch-xl-codegen` se ejecuta desde CMake y sigue siendo necesario. Los lanzadores `run-rtv`, `run-rov`, `run-fbo` y `run-fsi` son atajos opcionales: las mismas opciones se pueden pasar a `run`.

---

## English

PC recompilation of **Samurai Warriors 2: Xtreme Legends** (USA/Europe) using ReXGlue SDK 0.16.1. The project boots the base game with **Title Update #3** and loads `SW2XL_US.dll` as the XL module. The goal is to play XL on PC; the base game and the update are technical requirements for that.

The generated identifiers `samurai_warriors_2` and `samurai_warriors_2_SW2XL_US` are kept because they are part of ReXGlue's ABI and generated code. The public name of the repository, bundle and documentation is `sw2xl-recomp`.

### Launcher (Windows)

The easiest way to install and play:

1. Double-click `launcher.cmd`.
2. If Visual Studio 2026, Git or Python 3 is missing, press **Install what is missing**. The official Visual Studio installer opens with everything needed already selected; press **Install** there and wait until it finishes.
3. Drop the game ISO, the Title Update #3 file and the DLC folder on the window, together or one by one. The launcher recognizes each one and rejects those of other games or versions.
4. Press **Install** and, when it finishes, **Play**.

The launcher downloads the ReXGlue SDK with its submodules to `rexglue-sdk`, extracts the ISO to `Samurai Warriors 2 (USA, Europe)`, next to the project folder, and runs `build.ps1`. If the project is already inside the SDK, it uses that one. The original files are not modified. If you cancel or something fails, the next installation reuses what was already done; the log is in `out/launcher/logs`.

**Settings** has the display mode (windowed, borderless or exclusive fullscreen), window size, monitor, internal resolution, antialiasing, anisotropic filtering, Direct3D 12 or Vulkan, controller, vertical sync and background sound. It is saved in `launcher.ini` and only applies when you play from the launcher.

### Launcher (Linux)

Run `./launcher.sh` and follow the same steps: drop the ISO, Title Update #3 and the DLC folder on the window, press **Install** and then **Play**. If a program needed for the build is missing, the launcher shows the command that installs it on Arch, Debian/Ubuntu or Fedora. The settings are the same, except that Linux always uses Vulkan and SDL.

The window needs Python 3, GTK 4 and PyGObject: `gtk4 python-gobject` (Arch), `gir1.2-gtk-4.0 python3-gi` (Debian and Ubuntu) or `gtk4 python3-gobject` (Fedora). Without them it works from the terminal:

```bash
./launcher.sh --install game.iso TU_15KU1UL_000000C000000.00000000000O3 '/path/to/Samurai Warriors 2 XL'
./launcher.sh --play
```

The following sections explain the same process by hand.

### Update

In the launcher **Settings**:

- **Update launcher** brings the latest version of the project, launcher included, and opens it again. The project must have been downloaded with `git clone`, and your changes are never overwritten. If there are improvements for the game, it tells you to press **Rebuild**.
- **Update ReXGlue** builds the game again with the ReXGlue version set in `samurai_warriors_2_manifest.toml`, the one tested with the game. It is downloaded to `rexglue-sdk`, inside the project, and an SDK you already had is not touched. If you cancel or something fails, the game stays as it was. Saved games do not change.

On Linux `./launcher.sh --update-launcher` and `./launcher.sh --update-rexglue` do the same.

### Spanish translation

With the game installed, press **Install Spanish patch** in the launcher. It patches your own copy, in a separate folder with separate saved games. See [translation/README.md](translation/README.md) (in Spanish).

### Japanese voices

Press **Install Japanese voices** in the launcher and choose the folder or ISO of *Sengoku Musou 2 with Moushouden* (Japan, Xbox 360). It changes the voices, battle sounds and movies, with English or Spanish texts. See [voices/README.md](voices/README.md) (in Spanish).

### Requirements

- ReXGlue SDK 0.16.1 source code for Windows AMD64 or Linux AMD64.
- Visual Studio 2026 Community with C++ (Windows), LLVM/Clang, CMake 3.25+ and Ninja.
- Git and Python 3. ReXGlue uses Python to build glslang.

  To install everything by hand on Windows, download [vs_community.exe](https://aka.ms/vs/stable/vs_community.exe) and run this in its folder:

  ```powershell
  .\vs_community.exe --add Microsoft.VisualStudio.Workload.NativeDesktop --add Microsoft.VisualStudio.Component.VC.Tools.x86.x64 --add Microsoft.VisualStudio.Component.VC.Llvm.Clang --add Microsoft.VisualStudio.Component.VC.CMake.Project --add Microsoft.VisualStudio.Component.Windows11SDK.26100 --add Microsoft.VisualStudio.Component.Git --add Component.CPython39.x64
  ```

- A legal extraction of **Samurai Warriors 2 (USA, Europe)**.
- The original **Title Update #3** container for that version: `TU_15KU1UL_000000C000000.00000000000O3`.
- A folder with the STFS packages (`LIVE`, `PIRS` or `CON`) from a legal copy of **Samurai Warriors 2: Xtreme Legends**, including the package that contains `SW2XL_US.dll`.

### Required layout

Rename this repository's directory to `sw2xl-recomp` and place it next to the SDK and the extracted files:

```text
rexglue-sdk/                                # SDK source code; do not edit it by hand
├── cmake/
├── include/
├── src/
├── Samurai Warriors 2 (USA, Europe)/
│   ├── default.xex                         # original base game
│   └── data/                               # extracted game data
└── sw2xl-recomp/
```

Do not replace the `default.xex` in the game root: the manifest keeps the base game as the data root and selects the `default.xex` next to `default.xexp` to generate and load Title Update #3.

### Build (Windows)

1. Extract the base game to `Samurai Warriors 2 (USA, Europe)`.
2. Keep the original Title Update #3 container and the XL package folder anywhere on your machine.
3. From the `sw2xl-recomp` directory, run the build with **both paths**:

```powershell
.\build.ps1 -TitleUpdatePackage 'D:\Samurai Warriors 2 Title Update #3\TU_15KU1UL_000000C000000.00000000000O3' -DlcRoot 'D:\Samurai Warriors 2 XL'
```

`-TitleUpdatePackage` points to the TU #3 container **file**; `-DlcRoot` points to the XL package **folder**. Both parameters are required. If the Title Update file or the DLC folder is missing, the script stops before configuring or compiling, even if prepared files from an earlier build remain.

The script prepares Title Update #3 first: it extracts `default.xexp` and copies the base executable to `Samurai Warriors 2 Title Update #3` inside the game directory. It then extracts `SW2XL_US.dll` to the game root and imports all XL packages into `userdata` with a console installer that does not run the game. Finally, it runs codegen, reconfigures CMake to add the generated targets, and compiles. Prepared files that already exist are kept; the source packages are not modified. If extraction or import fails, neither codegen nor the game build continues.

ReXGlue looks for the sibling file `default.xexp` and applies the patch in memory when it loads `default.xex`. Keep that copy of the executable unmodified: do not apply the patch beforehand with another tool. Keep the original executable in the game root as well.

The resulting executable is still called `samurai_warriors_2.exe` for compatibility with the generated code, and is placed in `sw2xl-recomp/out/build/win-amd64-release/`.

`build-env.ps1` finds Visual Studio 2026 and the SDK for every build script.

### Rebuild after a change

Once you have run `build` at least once and prepared TU #3 and XL, use:

```powershell
.\rebuild.ps1
```

On Linux: `bash ./rebuild.sh`. You do not need to give the original package paths again. `rebuild` checks that the configuration, the generated source lists and the prepared game files exist. It reuses the saved SDK and PGO options, skips TU and XL preparation, and recompiles only what Ninja detects as changed, along with its dependents. Codegen runs again only if its inputs change. It does not import content into `userdata` or clean the build.

### Run (Windows)

After building, run this from the `sw2xl-recomp` directory:

```powershell
.\run.ps1
```

By default the launcher uses a window, XInput, keyboard/mouse emulation, RTV/DSV and local data paths. You can override options:

```powershell
.\run.ps1 --ui.fullscreen
.\run.ps1 --hid.drivers=sdl3 --no-hid.mnk_mode
.\run.ps1 --log.level=info
```

ReXGlue 0.15 groups options by scope (`ui.`, `hid.`, `gpu.`, `log.`, `app.`, `title.`). `--input_backend` and `--gpu_plugin` no longer exist; use `--hid.drivers` and `--gpu.driver`.

### Install Xtreme Legends content

`build` already imports the XL STFS containers into the local data. To add or re-import packages later without starting the game:

```powershell
.\install-dlc.ps1 --dlc-root 'D:\Samurai Warriors 2 XL'
```

Native PowerShell syntax also works:

```powershell
.\install-dlc.ps1 -DlcRoot 'D:\Samurai Warriors 2 XL'
```

The importer looks for `LIVE`, `PIRS` and `CON` containers, installs them into `sw2xl-recomp/userdata` through ReXGlue's content manager, and never changes the source packages. Run `run.ps1` as usual after importing.

### Local data and bundle

| Data | Default location |
| --- | --- |
| Saves, profiles and installed XL content | `sw2xl-recomp/userdata` |
| Shader cache | `sw2xl-recomp/cache` |

For a self-contained test bundle:

```powershell
.\package.ps1
.\package.ps1 -Zip
```

The default output is `sw2xl-recomp/dist/sw2xl-test-bundle`.

### Linux

From the `sw2xl-recomp` directory, run the script with both package paths:

```bash
./build.sh \
    '-DSW2_TU_PACKAGE=/path/to/TU_15KU1UL_000000C000000.00000000000O3' \
    '-DSW2_DLC_ROOT=/path/to/Samurai Warriors 2 XL'
./run.sh
```

The Linux binary is `out/build/linux-amd64-release/samurai_warriors_2`. There are additional scripts for PGO, bundling and comparing Vulkan paths: `build-pgo-*.sh`, `run-pgo-training.sh`, `package.sh`, `run-fbo.sh` and `run-fsi.sh`.

### Technical notes

- The first step toward a native port is a C++ alternative for input conversion, enabled with `SW2_NATIVE_INPUT=1`; `SW2_NATIVE_INPUT=verify` automatically compares it with the original routine using the same controller sample. See [native-port.md](native-port.md) for the scope, tests and comparison with the original routine.
- `patch-sdk.cmake` fixes the path where the SDK mounts downloadable content; without it the game discards the XL DLC. CMake runs it when configuring with `REXSDK_DIR`, and running it again changes nothing. An already installed SDK (`find_package`) must be built with that patch.
- The XL dispatch fix is applied after codegen by `patch-xl-codegen.ps1`/`.sh`.
- Event synchronization for the base game and XL is in `src/event_fix.cpp`.
- `samurai_warriors_2_manifest.toml` describes the base game, the update and the XL module. Do not rename its generated targets by hand.
- `crash-investigation.md` keeps the technical analysis of the event fix.

### Main files

| File | Purpose |
| --- | --- |
| `launcher.cmd`, `launcher/` | Graphical installer, settings and play button |
| `build.ps1` / `build.sh` | Release build of sw2xl-recomp |
| `rebuild.ps1` / `rebuild.sh` | Incremental rebuild without preparing TU or XL |
| `run.ps1` / `run.sh` | Launcher with local data paths |
| `install-dlc.ps1` / `install-dlc.sh` | XL STFS content import |
| `package.ps1` / `package.sh` | Portable XL test bundle |
| `patch-sdk.cmake` | Required SDK fix, applied by CMake |
| `samurai_warriors_2_manifest.toml` | Updated entry point and XL module |
| `sw2xl_us_config.toml` | XL module function configuration |
| `src/dlc_installer.cpp` | Runtime content installer |

For everyday use, run `build` the first time, `rebuild` after later changes, and `run` to play. `install-dlc` imports additional packages without starting the game. The `build-pgo-*` and `run-pgo-training` scripts are optional, for PGO training; `package` and `run-bundle.sh` are for distributing a bundle. `patch-xl-codegen` is run by CMake and is still required. The `run-rtv`, `run-rov`, `run-fbo` and `run-fsi` launchers are optional shortcuts: the same options can be passed to `run`.
