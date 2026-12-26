# Traducción al español

Estado: traducidos todos los textos que se encontraron en el juego. Probada solo en parte en pantalla.

## Cómo funciona

Es un parche: aquí no hay ningún archivo del juego. `build_translation.py` lee tu propia copia, ya instalada en `userdata`, y crea `userdata-es` con los textos, los rótulos, la fuente y el módulo `SW2XL_US.dll` modificados. Los archivos de `es/` solo tienen la traducción y una huella de cada texto original, que sirve para encontrarlo en tu copia.

## Jugar en español

Con el juego ya instalado, abre el launcher (`launcher.cmd` en Windows, `./launcher.sh` en Linux) y pulsa **Instalar parche a Español**. Desde entonces **Jugar** abre el juego en español y actualiza el parche si cambia la traducción. Para volver al inglés, usa **Configuración > Textos del juego**. En una terminal de Linux: `./launcher.sh --spanish`.

A mano, crea primero `userdata-es` (unos segundos, 3,8 GB):

```
python translation/build_translation.py
```

Necesita Python 3 y el código fuente de ReXGlue SDK que ya usa la compilación. Con el paquete `cryptography` o el programa `openssl` termina antes. No hace falta recompilar el juego. Después, en Windows:

```powershell
.\run.ps1 "--app.user_root=$PWD\userdata-es"
```

En Linux:

```bash
./run.sh --app.user_root="$PWD/userdata-es"
```

Si el juego estaba abierto, ciérralo y vuelve a abrirlo.

## Qué está traducido

| Archivo de `es/` | Contenido | Textos |
|---|---|---|
| `batallas.tsv` | diálogos, avisos y objetivos de todas las batallas | 13.724 |
| `interfaz.tsv` | menús, tienda, habilidades, armas, ayuda, sugoroku, guardado | 2.453 |
| `tablas.tsv` | otras tablas de frases | 1.500 |
| `subtitulos.tsv` | subtítulos de los vídeos | 987 |
| `frases.tsv` | frases genéricas que comparten todas las batallas | 628 |
| `escenas.tsv` | líneas de las escenas y de los duelos | 466 |
| `rotulos.tsv` | nombres de lugares que aparecen en las escenas | 41 |

`images.bin` tiene además lo que el juego muestra como dibujo: menús, títulos de batalla, las 182 narraciones que presentan cada batalla y las tarjetas de victoria y derrota.

Las páginas de información usan la traducción oficial al español, que ya venía en los datos del juego.

`userdata` no se modifica. La versión en español está en `userdata-es` (unos 3,8 GB), con una copia de las partidas. Lo que se avance ahí no pasa a la original.

## Qué sigue en inglés

- Las voces.
- Los logotipos, los textos dentro de los vídeos y algunos signos muy cortos (`KO`, `EXP`, `Lv UP`, `ON`/`OFF`, `F` de piso).
- Los nombres propios de personas, provincias y algunas armas.
- Los mensajes de la consola que muestra ReXGlue, no el juego.

## En qué fijarse al jugar

1. Que el juego arranque y los menús salgan en español: es lo único que toca el módulo `SW2XL_US.dll`.
2. Textos que se salgan de su recuadro, sobre todo en menús, ayuda de botones y nombres de habilidades. No se pudo medir el ancho de cada recuadro.
3. Que los globos partan bien las líneas.
4. Las unidades genéricas salen sin artículo («¡Campesino está en apuros!»). El juego lo añade por código («A Peasant») y en español no hay uno que sirva en todas las frases, así que se quitó.
5. Nombres como «Capitán de defensa»: en inglés el orden es el contrario y se invirtió en los datos.
6. Un nombre de jugador con `_`, `$`, `^`, `=`, `<`, `>`, `}` o `` ` `` mostrará una letra española en su lugar (ver Fuente).

## Corregir una frase

1. Edita el archivo de `translation/es/` (huella, tabulador, español; `=` si el texto no cambia). Conserva las marcas de color `[01...]`, los `%s` y `%d` en su orden, los `\n` y los botones (`ð` y una letra). Los nombres genéricos de personajes («Jefe maleante», «Capitán») no pueden pasar de 16 letras.
2. Ejecuta desde la raíz del proyecto:

   ```
   python translation/build_translation.py
   ```

Conserva las partidas de `userdata-es`. Se detiene con un aviso si falta una frase, sobra una, no cabe o no coinciden las marcas.

Para ver el inglés junto al español, genera las tablas completas en `translation/originals`:

```
python translation/build_translation.py --originals
```

Esa carpeta contiene los textos del juego: git la ignora y no debe publicarse.

Para ver la fuente sin generar los datos (necesita además Pillow):

```
python translation/build_translation.py --preview fuente.png
```

## Comprobado

- Cambian 544 de los 3.353 bloques de `LINKDATA_BNS`, todos con texto (más la fuente y los registros de oficiales). Los demás son idénticos.
- Reconstruir los bloques sin traducir devuelve los datos originales.
- Se conservan prefijos, identificadores de voz, marcas de color y tiempos de los subtítulos.
- En `SW2XL_US.dll` el código es idéntico: solo cambian textos y las direcciones que apuntan a ellos.

## Datos técnicos

- **Contenedor:** `LINKDATA_BNS.IDX` tiene una cabecera de 16 bytes y entradas de 16 (sector, número de sectores, tamaño, indicador), en big-endian y con sectores de 2048 bytes.
- **Guion de batalla:** la cabecera indica dónde empiezan los avisos y los diálogos. Cada sección contiene el número de cadenas, sus posiciones y las cadenas.
- **Cadenas:** empiezan con un prefijo de dos cifras. Los diálogos terminan en `@` y el identificador de voz. La herramienta conserva ambos.
- **Frases genéricas:** bloque 65, cinco secciones; la tercera y la cuarta tienen una tabla por personaje.
- **Escenas:** bloques 2633 a 2676 y 2740 a 2844. El texto va dentro de registros de tamaño fijo, así que la traducción no puede pasar de ese tamaño.
- **Información:** bloques 92 a 96, uno por idioma. El 92 (inglés) recibe los datos del 96 (español).
- **Oficiales:** bloque 66, registros de 44 bytes que empiezan con los números de apellido y nombre.
- **Interfaz:** está en `SW2XL_US.dll`, que el juego carga desde los datos de usuario. La herramienta lo descifra, escribe cada texto en su sitio si cabe y, si no, en el espacio libre entre secciones, corrigiendo las direcciones. La copia de la carpeta del juego, que usa la compilación, no se toca.
- **Fuente:** bloque 19, textura DXT5 de 512x256 con celdas de 20x24. Los bytes 0xB1 a 0xCE dibujan las letras acentuadas. El juego no mide esos bytes al partir líneas (cuentan como ancho cero), y por eso los globos saltaban tarde. `á é í ó ú ñ ¿ ¡` ocupan ahora los signos ``^ _ ` } = $ > <``, que sí se miden y que los textos del juego no usan. Solo las mayúsculas acentuadas y `ü` siguen sin medirse.
- **Imágenes:** los menús, títulos, narraciones, tarjetas, marcadores y botones son texturas DXT5 (`G1TG`) dentro de 461 bloques, algunos comprimidos con LZP2. `images.bin` contiene esos rótulos dibujados de nuevo en español con tipografías libres (Paprika, Zen Maru Gothic, Merienda, Caveat Brush, Kaushan Script y Salsa, con licencia OFL) y las posiciones donde van; el resto de cada bloque se copia de tu juego. Si la huella de un bloque no coincide, la herramienta se detiene.
- **Tamaño de las imágenes:** `SW2XL_US.dll` tiene tablas con el ancho y el alto que se muestran de cada imagen; lo que sobra se corta. `widths.tsv` contiene los valores ampliados (posición, original, nuevo).
- **Imágenes del juego base:** XL lee 207 de esos bloques (casi todas las narraciones y tarjetas) de `LINKDATA_BNS_NA` del juego base, según una tabla de `SW2XL_US.dll` en `0x9790`. Las copias en español van en el archivo de XL y su número en la tabla pasa a `-1`, que hace que se lean de ahí. El juego elige las voces según de dónde viene el bloque, así que los números de las frases se cambian por los que usa XL (488 menos en las narraciones, 307 menos cuando el personaje dice el nombre del capítulo, 58 más en las tarjetas de victoria). El juego base no se modifica. Si no está en `../Samurai Warriors 2 (USA, Europe)`, la herramienta avisa y esos bloques siguen en inglés.
- **Vocales largas:** el juego escribe `ō`, `ū` y `Ō` como `|`, `~` y `{`. En los TSV se usan las letras normales.
