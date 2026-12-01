/* Saalburg: Aufklapp-Menüs von PlanetCNC (JUCE) unter winewayland an das Hauptfenster hängen.
 *
 * JUCE legt Menüs als eigene Fenster an (mit oder ohne Besitzer), mit WS_POPUP|WS_SYSMENU (je nach
 * JUCE-Version auch WS_CAPTION). winewayland macht solche Fenster zu eigenen Wayland-Fenstern
 * (xdg_toplevel); deren Lage kann ein Wayland-Programm nicht bestimmen, also stehen die Menüs
 * irgendwo. Ohne diese Stilbits behandelt Wine sie als „nicht verwaltet“ und hängt sie als
 * Unterfläche an ihren Besitzer bzw. das Fenster darunter – dann stehen sie dort, wo PlanetCNC sie
 * haben will. Als Besitzer setzt der Rückruf das Hauptfenster, und aktivieren lassen sich diese
 * Fenster nicht (beides machte ein Menü sonst wieder zu einem eigenen Fenster, es sprang).
 *
 * Dieser Rückruf läuft (WINEVENT_INCONTEXT) im Prozess von PlanetCNC bei jeder Titeländerung
 * eines Fensters. Er nimmt nur Fenstern der Klasse JUCE_* mit WS_POPUP, ohne WS_EX_APPWINDOW
 * und ohne WS_CHILD die Bits WS_SYSMENU/WS_CAPTION, solange ihr Titel leer oder „menu“ ist;
 * bekommt ein solches Fenster später einen anderen Titel (z. B. „Settings“), kommen die Bits
 * zurück. Sonst ändert er nichts, schickt nichts an die Steuerung und liest keine Inhalte. */
#include <windows.h>
#include <string.h>

#define MERKER L"SaalburgStilWeg"
#define MERKER_BESITZER L"SaalburgBesitzer"
#define BITS (WS_SYSMENU | WS_CAPTION)

static int juce_fenster(HWND h)
{
    wchar_t klasse[16];
    LONG stil = GetWindowLongW(h, GWL_STYLE), ex = GetWindowLongW(h, GWL_EXSTYLE);
    if ((stil & WS_CHILD) || !(stil & WS_POPUP) || (ex & WS_EX_APPWINDOW)) return 0;
    if (!GetClassNameW(h, klasse, 16) || wcsncmp(klasse, L"JUCE_", 5) != 0) return 0;
    return 1;
}

/* Hauptfenster von PlanetCNC (JUCE, WS_EX_APPWINDOW) im selben Faden */
static HWND haupt;

static BOOL CALLBACK hauptSuchen(HWND h, LPARAM l)
{
    wchar_t klasse[16];
    if ((GetWindowLongW(h, GWL_EXSTYLE) & WS_EX_APPWINDOW) && GetClassNameW(h, klasse, 16) &&
        wcsncmp(klasse, L"JUCE_", 5) == 0) {
        *(HWND *)l = h;
        return FALSE;
    }
    return TRUE;
}

static HWND hauptfenster(void)
{
    if (haupt && IsWindow(haupt)) return haupt;
    haupt = NULL;
    EnumThreadWindows(GetCurrentThreadId(), hauptSuchen, (LPARAM)&haupt);
    return haupt;
}

/* Menüs nicht aktivieren lassen: Ein aktives Fenster behandelt Wine als verwaltet und macht es
 * wieder zu einem eigenen Wayland-Fenster (das Menü springt). Gilt nur für Fenster, denen dieser
 * Rückruf die Stilbits genommen hat. */
static HHOOK cbt_haken;

static LRESULT CALLBACK cbt(int code, WPARAM w, LPARAM l)
{
    if (code == HCBT_ACTIVATE && GetPropW((HWND)w, MERKER)) return 1;
    return CallNextHookEx(cbt_haken, code, w, l);
}

__declspec(dllexport) void CALLBACK saalburg_ereignis(HWINEVENTHOOK haken, DWORD ereignis, HWND h,
                                                       LONG objekt, LONG kind, DWORD faden, DWORD zeit)
{
    (void)haken; (void)ereignis; (void)faden; (void)zeit;
    if (!h || objekt != OBJID_WINDOW || kind != CHILDID_SELF || !juce_fenster(h)) return;
    if (!cbt_haken) cbt_haken = SetWindowsHookExW(WH_CBT, cbt, NULL, GetCurrentThreadId());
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
        /* Besitzer = Hauptfenster: Wine hängt das Fenster dann direkt an das Hauptfenster
         * (sonst ein Untermenü an das Menü darunter – verschachtelte Unterflächen) */
        HWND hf = hauptfenster(), alt = GetWindow(h, GW_OWNER);
        if (hf && hf != h && alt != hf) {
            /* gemerkt wird der alte Besitzer + 1 (0 = keiner) */
            if (!GetPropW(h, MERKER_BESITZER)) SetPropW(h, MERKER_BESITZER, (HANDLE)((ULONG_PTR)alt + 1));
            SetWindowLongPtrW(h, GWLP_HWNDPARENT, (LONG_PTR)hf);
            wsprintfA(text, "saalburg_menue: %p Besitzer %p -> %p\n", (void *)h, (void *)alt, (void *)hf);
            OutputDebugStringA(text);
        }
    } else if (weg) {
        RemovePropW(h, MERKER);
        SetWindowLongW(h, GWL_STYLE, stil | weg);
        ULONG_PTR besitzer = (ULONG_PTR)RemovePropW(h, MERKER_BESITZER);
        if (besitzer) SetWindowLongPtrW(h, GWLP_HWNDPARENT, (LONG_PTR)(besitzer - 1));
        wsprintfA(text, "saalburg_menue: %p Titel '%ls' Stil zurueck %08lx\n", (void *)h, titel,
                  (unsigned long)(stil | weg));
        OutputDebugStringA(text);
    }
}
