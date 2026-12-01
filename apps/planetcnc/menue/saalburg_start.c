/* Saalburg: startet ein Windows-Programm (PlanetCNC) mit dem Menü-Rückruf aus
 * saalburg_menue.dll (siehe dort) und wartet auf sein Ende; Rückgabewert = der des Programms.
 * Aufruf: wine saalburg_start.exe C:\PlanetCNC\PlanetCNC64.exe [Argumente …]
 * Fehlt die DLL oder klappt der Haken nicht, startet es das Programm trotzdem. */
#include <windows.h>
#include <stdio.h>

static wchar_t *rest_der_zeile(void)
{
    wchar_t *z = GetCommandLineW();
    if (*z == L'"') { z++; while (*z && *z != L'"') z++; if (*z) z++; }
    else while (*z && *z != L' ' && *z != L'\t') z++;
    while (*z == L' ' || *z == L'\t') z++;
    return z;
}

int main(void)
{
    wchar_t pfad[MAX_PATH];
    DWORD n = GetModuleFileNameW(NULL, pfad, MAX_PATH);
    while (n > 0 && pfad[n - 1] != L'\\' && pfad[n - 1] != L'/') n--;
    pfad[n] = 0;
    lstrcatW(pfad, L"saalburg_menue.dll");

    HWINEVENTHOOK haken = NULL;
    HMODULE dll = LoadLibraryW(pfad);
    FARPROC rueckruf = dll ? GetProcAddress(dll, "saalburg_ereignis") : NULL;
    if (rueckruf)
        haken = SetWinEventHook(EVENT_OBJECT_NAMECHANGE, EVENT_OBJECT_NAMECHANGE, dll,
                                (WINEVENTPROC)rueckruf, 0, 0, WINEVENT_INCONTEXT);
    fprintf(stderr, "saalburg_start: Menü-Rückruf %s\n", haken ? "an" : "fehlt");

    wchar_t *zeile = rest_der_zeile();
    if (!*zeile) { fprintf(stderr, "saalburg_start: kein Programm angegeben\n"); return 2; }
    STARTUPINFOW si = { sizeof si };
    PROCESS_INFORMATION pi;
    if (!CreateProcessW(NULL, zeile, NULL, NULL, FALSE, 0, NULL, NULL, &si, &pi)) {
        fprintf(stderr, "saalburg_start: Start fehlgeschlagen (%lu)\n", GetLastError());
        return 3;
    }
    CloseHandle(pi.hThread);
    for (;;) {
        DWORD r = MsgWaitForMultipleObjects(1, &pi.hProcess, FALSE, INFINITE, QS_ALLINPUT);
        if (r == WAIT_OBJECT_0) break;
        MSG m;
        while (PeekMessageW(&m, NULL, 0, 0, PM_REMOVE)) { TranslateMessage(&m); DispatchMessageW(&m); }
    }
    DWORD rc = 0;
    GetExitCodeProcess(pi.hProcess, &rc);
    if (haken) UnhookWinEvent(haken);
    return (int)rc;
}
