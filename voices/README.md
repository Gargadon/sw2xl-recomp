# Voces en japonés

Cambia las voces en inglés de Xtreme Legends por las japonesas de *Sengoku Musou 2 with Moushouden* (Xbox 360). Es un parche: aquí no hay ningún archivo de los juegos, y hace falta tu propia copia del japonés, en una carpeta o en un ISO.

## Instalar

Con el juego ya instalado, abre el launcher, pulsa **Instalar voces en japonés** y elige la copia japonesa. Solo la pide una vez. Para volver al inglés usa **Configuración > Voces del juego**. En una terminal de Linux:

```bash
./launcher.sh --japanese='/ruta/a/Sengoku Musou 2 with Moushouden (Japan)'
```

A mano:

```
python voices/build_voices.py --from "RUTA" --texts es
python voices/build_voices.py --from "RUTA" --texts original
```

| Textos | Carpeta para `--app.user_root` | Partidas |
| --- | --- | --- |
| Español (`--texts es`) | `userdata-es` | Las mismas que con voces en inglés (`--voices en` las devuelve) |
| Inglés (`--texts original`) | `userdata-ja` | Aparte; la primera vez se copian las de `userdata` |

`userdata`, el juego base y el juego japonés solo se leen. Lo que se usa del japonés, unos 4 GB, se copia a `voices-ja`; las carpetas de juego lo comparten sin ocupar más espacio si el disco lo permite.

## Qué cambia

- Las 7551 líneas de voz de *Samurai Warriors 2* que usa XL, las 2320 de XL y los sonidos de batalla (`LINK_SEBANK`).
- Las cinemáticas. Casi todas son las mismas con otro audio, y los subtítulos los pone el juego. Los créditos nombran al reparto japonés.
  - La 81 y la 86 son un poco más largas en el juego japonés. Los subtítulos de la 86 se retrasan para seguir a las voces; la parte añadida no tiene subtítulos.
  - La 83 es otra escena en el juego japonés. Se queda la de tu juego, con voces en inglés, para que coincida con sus subtítulos.
- `SW2XL_US.dll`: las rutas de esos archivos y la tabla que dice qué línea corresponde a cada frase.
- Las narraciones antes de las batallas. Algunas líneas japonesas duran más: la siguiente espera a que acabe la anterior. En nueve historias el guion inglés tiene una línea menos, y dos líneas japonesas suenan seguidas para no perder ninguna.

Los textos siguen siendo la traducción de la versión inglesa, así que a veces no dicen exactamente lo mismo que la voz japonesa. No se cambian las voces del juego base si se abre sin XL.
