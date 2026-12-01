/* Saalburg: legt einen Text (eine Webadresse aus PlanetCNC) in die Windows-Zwischenablage.
 * Wine reicht sie an die Wayland-Zwischenablage weiter, solange ein Wine-Fenster den Fokus hat;
 * dann lässt sie sich im Browser mit Strg+V einfügen. Aufruf (aus link.sh):
 *   wine saalburg_ablage.exe "https://…"
 * Rückgabe 0 = gelegt, sonst Fehler. Liest nichts, schickt nichts weg. */
#include <windows.h>
#include <shellapi.h>
#include <string.h>

int main(void)
{
    int n = 0;
    wchar_t **argv = CommandLineToArgvW(GetCommandLineW(), &n);
    if (!argv || n < 2 || !argv[1][0]) return 2;
    size_t laenge = (wcslen(argv[1]) + 1) * sizeof(wchar_t);
    if (laenge > 4096) return 2;
    HGLOBAL mem = GlobalAlloc(GMEM_MOVEABLE, laenge);
    if (!mem) return 3;
    memcpy(GlobalLock(mem), argv[1], laenge);
    GlobalUnlock(mem);
    for (int versuch = 0; versuch < 20; versuch++) {
        if (OpenClipboard(NULL)) {
            EmptyClipboard();
            HANDLE ok = SetClipboardData(CF_UNICODETEXT, mem);
            CloseClipboard();
            if (ok) return 0;
            break;
        }
        Sleep(50);
    }
    GlobalFree(mem);
    return 4;
}
