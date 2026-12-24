// Every text of the window, in Spanish and English.
using System.Collections.Generic;

namespace Sw2Launcher
{
    public static class Texts
    {
        public static bool Spanish;

        public static string Get(string key, params object[] args)
        {
            string[] text;
            if (!All.TryGetValue(key, out text)) return key;
            return args.Length == 0 ? text[Spanish ? 0 : 1] : string.Format(text[Spanish ? 0 : 1], args);
        }

        static readonly Dictionary<string, string[]> All = new Dictionary<string, string[]>
        {
            { "language", new[] { "English", "Español" } },
            { "settings", new[] { "Configuración", "Settings" } },
            { "back", new[] { "Volver", "Back" } },
            { "heading.drop", new[] { "Arrastra aquí tus archivos", "Drop your files here" } },
            { "intro.drop", new[] { "Suéltalos en cualquier parte de la ventana, juntos o por separado. También puedes hacer clic en cada recuadro para buscarlos.",
                "Drop them anywhere in the window, together or one by one. You can also click a box to browse for its file." } },
            { "heading.ready", new[] { "Listo para la batalla", "Ready for battle" } },
            { "intro.ready", new[] { "El juego está instalado. Para añadir más DLC, suelta su carpeta aquí.",
                "The game is installed. To add more DLC, drop its folder here." } },
            { "iso.title", new[] { "ISO del juego", "Game ISO" } },
            { "iso.empty", new[] { "Samurai Warriors 2 (USA, Europe) de Xbox 360.", "Samurai Warriors 2 (USA, Europe) for Xbox 360." } },
            { "tu.title", new[] { "Parche", "Patch" } },
            { "tu.empty", new[] { "El archivo de Title Update #3, que empieza por TU_15KU1UL.", "The Title Update #3 file, which starts with TU_15KU1UL." } },
            { "dlc.title", new[] { "Carpeta de DLC", "DLC folder" } },
            { "dlc.empty", new[] { "La carpeta con los paquetes de Xtreme Legends.", "The folder with the Xtreme Legends packages." } },
            { "dlc.count", new[] { "{0}\n{1} paquetes, con Xtreme Legends", "{0}\n{1} packages, with Xtreme Legends" } },
            { "card.ready", new[] { "Ya está instalado.", "Already installed." } },
            { "filter.iso", new[] { "Imagen de disco (*.iso)|*.iso|Todos los archivos|*.*", "Disc image (*.iso)|*.iso|All files|*.*" } },
            { "filter.tu", new[] { "Title Update|TU_*|Todos los archivos|*.*", "Title Update|TU_*|All files|*.*" } },
            { "pick.dlc", new[] { "Elige la carpeta con los DLC de Xtreme Legends", "Choose the folder with the Xtreme Legends DLC" } },
            { "checking", new[] { "Comprobando los archivos...", "Checking the files..." } },
            { "install", new[] { "Instalar", "Install" } },
            { "install.dlc", new[] { "Instalar DLC", "Install DLC" } },
            { "resume", new[] { "Terminar instalación", "Finish install" } },
            { "play", new[] { "Jugar", "Play" } },
            { "cancel", new[] { "Cancelar", "Cancel" } },
            { "canceling", new[] { "Cancelando...", "Canceling..." } },
            { "rebuild", new[] { "Recompilar", "Rebuild" } },
            { "openlog", new[] { "Abrir registro", "Open log" } },
            { "status.missing", new[] { "{1} de 3 listos. Falta: {0}.", "{1} of 3 ready. Missing: {0}." } },
            { "status.install", new[] { "Todo listo para instalar. El juego se guardará en {0}", "Everything is set to install. The game will be saved in {0}" } },
            { "status.needtools", new[] { "Tus archivos están listos. Primero instala los programas que faltan.", "Your files are ready. Install the missing programs first." } },
            { "status.resume", new[] { "Los archivos ya están preparados. Solo falta compilar.", "The files are prepared. Only the build is left." } },
            { "status.dlc", new[] { "Se instalarán los DLC de la carpeta.", "The DLC in the folder will be installed." } },
            { "status.ready", new[] { "Partidas guardadas en {0}", "Saved games are in {0}" } },
            { "status.playing", new[] { "Abriendo el juego...", "Starting the game..." } },
            { "status.done", new[] { "Instalación terminada.", "Installation finished." } },
            { "status.canceled", new[] { "Cancelado. Lo ya hecho se aprovechará la próxima vez.", "Canceled. The finished part will be reused next time." } },
            { "need", new[] { "Para compilar el juego falta: {0}. Se instala todo con el instalador oficial de Visual Studio, que es gratuito y descarga varios GB.",
                "Building the game still needs: {0}. The official Visual Studio installer adds everything. It is free and downloads several GB." } },
            { "need.vs", new[] { "Visual Studio 2026 con C++, Clang y CMake", "Visual Studio 2026 with C++, Clang and CMake" } },
            { "get.tools", new[] { "Instalar lo que falta", "Install what is missing" } },
            { "status.tools", new[] { "Abriendo el instalador de Visual Studio. Lo necesario ya viene marcado: pulsa Instalar allí y vuelve cuando termine.",
                "Opening the Visual Studio installer. Everything needed is already selected: press Install there and come back when it finishes." } },
            { "err.signature", new[] { "El instalador de Visual Studio descargado no tiene la firma de Microsoft y se borró.", "The downloaded Visual Studio installer is not signed by Microsoft and was deleted." } },
            { "check", new[] { "Comprobar", "Check again" } },
            { "work", new[] { "Instalando", "Installing" } },
            { "step.Sdk", new[] { "Descargar ReXGlue y sus submódulos", "Download ReXGlue and its submodules" } },
            { "step.Game", new[] { "Extraer el juego del ISO", "Extract the game from the ISO" } },
            { "step.Prepare", new[] { "Preparar el parche, XL y el código", "Prepare the patch, XL and the code" } },
            { "step.Compile", new[] { "Compilar el juego", "Build the game" } },
            { "step.Dlc", new[] { "Instalar los DLC", "Install the DLC" } },
            { "close.title", new[] { "Instalación en curso", "Installation in progress" } },
            { "close.text", new[] { "¿Cancelar la instalación y cerrar? Lo ya hecho se aprovechará la próxima vez.",
                "Cancel the installation and close? The finished part will be reused next time." } },

            { "mode", new[] { "Modo de pantalla", "Display mode" } },
            { "mode.window", new[] { "Ventana", "Windowed" } },
            { "mode.borderless", new[] { "Pantalla completa sin bordes", "Borderless fullscreen" } },
            { "mode.exclusive", new[] { "Pantalla completa exclusiva", "Exclusive fullscreen" } },
            { "size", new[] { "Tamaño de la ventana", "Window size" } },
            { "monitor", new[] { "Monitor", "Monitor" } },
            { "monitor.item", new[] { "Pantalla {0}", "Display {0}" } },
            { "scale", new[] { "Resolución interna", "Internal resolution" } },
            { "aa", new[] { "Suavizado de bordes", "Antialiasing" } },
            { "aa.none", new[] { "Desactivado", "Off" } },
            { "aa.extreme", new[] { "FXAA máximo", "FXAA extreme" } },
            { "aniso", new[] { "Filtrado anisotrópico", "Anisotropic filtering" } },
            { "aniso.auto", new[] { "El del juego", "The game's choice" } },
            { "api", new[] { "Motor gráfico", "Graphics API" } },
            { "pad", new[] { "Mando", "Controller" } },
            { "pad.xinput", new[] { "Xbox (XInput)", "Xbox (XInput)" } },
            { "pad.sdl", new[] { "PlayStation y otros (SDL)", "PlayStation and others (SDL)" } },
            { "vsync", new[] { "Sincronización vertical", "Vertical sync" } },
            { "keyboard", new[] { "Teclado como mando", "Keyboard as a controller" } },
            { "mute", new[] { "Silenciar en segundo plano", "Mute in the background" } },
            { "reset", new[] { "Restablecer", "Reset" } },
            { "settings.note", new[] { "Se guardan solos y se aplican al pulsar Jugar. Subir la resolución interna mejora la imagen, pero exige mucho más a la gráfica. Sin sincronización vertical el juego puede ir más rápido de lo normal.",
                "Changes are saved at once and apply when you press Play. A higher internal resolution looks better but is much harder on the graphics card. Without vertical sync the game can run faster than normal." } },

            { "err.unknown", new[] { "No reconozco «{0}». Arrastra el ISO, el parche o la carpeta de DLC.", "\"{0}\" is not recognized. Drop the ISO, the patch or the DLC folder." } },
            { "err.missing", new[] { "No se encuentra {0}.", "{0} was not found." } },
            { "err.drive", new[] { "Arrastra una carpeta, no una unidad entera.", "Drop a folder, not a whole drive." } },
            { "err.dlcfile", new[] { "Eso es un solo DLC. Arrastra la carpeta que los contiene todos.", "That is a single DLC. Drop the folder that contains them all." } },
            { "err.noxl", new[] { "La carpeta tiene {0} DLC, pero falta el paquete principal de Xtreme Legends.", "The folder has {0} DLC, but the main Xtreme Legends package is missing." } },
            { "err.emptyfolder", new[] { "No hay archivos de Samurai Warriors 2 en «{0}».", "There are no Samurai Warriors 2 files in \"{0}\"." } },
            { "err.othergame", new[] { "«{0}» es de otro juego.", "\"{0}\" belongs to another game." } },
            { "err.otherupdate", new[] { "Ese parche no es Title Update #3 de la versión USA/Europe.", "That patch is not Title Update #3 of the USA/Europe version." } },
            { "err.otheriso", new[] { "Ese ISO no es de Samurai Warriors 2.", "That ISO is not Samurai Warriors 2." } },
            { "err.otherregion", new[] { "Ese ISO es de otra versión. Hace falta la de USA/Europe.", "That ISO is another version. The USA/Europe one is needed." } },
            { "err.badiso", new[] { "El ISO está incompleto o dañado.", "The ISO is incomplete or damaged." } },
            { "err.space", new[] { "No hay espacio en {0} Libera al menos {1} GB.", "Not enough space on {0} Free at least {1} GB." } },
            { "err.nogit", new[] { "No se encontró Git.", "Git was not found." } },
            { "err.sdkincomplete", new[] { "A ReXGlue le faltan archivos en {0}", "ReXGlue is missing files in {0}" } },
            { "err.command", new[] { "Falló {0} (código {1}). {2}", "{0} failed (code {1}). {2}" } },
            { "err.game", new[] { "El juego se cerró con un error. {0}", "The game closed with an error. {0}" } },
            { "err.root", new[] { "No se encontró el proyecto sw2xl-recomp. Abre launcher.cmd desde su carpeta.", "The sw2xl-recomp project was not found. Open launcher.cmd from its folder." } }
        };
    }
}
