/* Saalburg: Aufklapp-Menüs von PlanetCNC (JUCE) unter winewayland an das Hauptfenster hängen.
 *
 * JUCE legt Menüs als eigene Fenster an (mit oder ohne Besitzer), mit WS_POPUP|WS_SYSMENU (je nach
 * JUCE-Version auch WS_CAPTION). winewayland macht solche Fenster zu eigenen Wayland-Fenstern
 * (xdg_toplevel); deren Lage kann ein Wayland-Programm nicht bestimmen, also stehen die Menüs
 * irgendwo. Ohne diese Stilbits behandelt Wine sie als „nicht verwaltet“ und hängt sie als
 * Unterfläche an das Fenster darunter – dann stehen sie genau dort, wo PlanetCNC sie haben will.
 *
 * Dieser Rückruf läuft (WINEVENT_INCONTEXT) im Prozess von PlanetCNC bei jeder Titeländerung
 * eines Fensters. Er nimmt nur Fenstern der Klasse JUCE_* mit WS_POPUP, ohne WS_EX_APPWINDOW
 * und ohne WS_CHILD die Bits WS_SYSMENU/WS_CAPTION, solange ihr Titel leer oder „menu“ ist;
 * bekommt ein solches Fenster später einen anderen Titel (z. B. „Settings“), kommen die Bits
 * zurück. Sonst ändert er nichts, schickt nichts an die Steuerung und liest keine Inhalte. */
#include <windows.h>
#include <string.h>

#define MERKER L"SaalburgStilWeg"
#define BITS (WS_SYSMENU | WS_CAPTION)

static int juce_fenster(HWND h)
{
    wchar_t klasse[16];
    LONG stil = GetWindowLongW(h, GWL_STYLE), ex = GetWindowLongW(h, GWL_EXSTYLE);
    if ((stil & WS_CHILD) || !(stil & WS_POPUP) || (ex & WS_EX_APPWINDOW)) return 0;
    if (!GetClassNameW(h, klasse, 16) || wcsncmp(klasse, L"JUCE_", 5) != 0) return 0;
    return 1;
}

__declspec(dllexport) void CALLBACK saalburg_ereignis(HWINEVENTHOOK haken, DWORD ereignis, HWND h,
                                                       LONG objekt, LONG kind, DWORD faden, DWORD zeit)
{
    (void)haken; (void)ereignis; (void)faden; (void)zeit;
    if (!h || objekt != OBJID_WINDOW || kind != CHILDID_SELF || !juce_fenster(h)) return;
    wchar_t titel[8] = {0};
    int n = GetWindowTextW(h, titel, 8);
    LONG stil = GetWindowLongW(h, GWL_STYLE);
    LONG weg = (LONG)(LONG_PTR)GetPropW(h, MERKER);
    char text[160];
    if (n == 0 || wcscmp(titel, L"menu") == 0) {
        if (stil & BITS) {
            SetPropW(h, MERKER, (HANDLE)(LONG_PTR)(weg | (stil & BITS)));
            SetWindowLongW(h, GWL_STYLE, stil & ~BITS);
            wsprintfA(text, "saalburg_menue: %p Titel '%ls' Stil %08lx -> %08lx\n", (void *)h, titel,
                      (unsigned long)stil, (unsigned long)(stil & ~BITS));
            OutputDebugStringA(text);
        }
    } else if (weg) {
        RemovePropW(h, MERKER);
        SetWindowLongW(h, GWL_STYLE, stil | weg);
        wsprintfA(text, "saalburg_menue: %p Titel '%ls' Stil zurueck %08lx\n", (void *)h, titel,
                  (unsigned long)(stil | weg));
        OutputDebugStringA(text);
    }
}
