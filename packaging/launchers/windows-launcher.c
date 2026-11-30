/* XSPtune.exe: the Windows launcher, the same as XSPtune.cmd with an icon and without a console window.
 *
 * If XSPtune is installed (uv put xsptune-gui.exe in %USERPROFILE%\.local\bin), it opens it. Otherwise it
 * runs XSPtune.cmd, which sits next to this file, in a visible console window: the .cmd explains what it
 * will install and waits for the user before doing anything. This program downloads and installs nothing
 * itself, and needs no administrator rights.
 *
 * Built by GitHub Actions with MinGW-w64:
 *   windres windows-launcher.rc -O coff -o launcher-res.o
 *   gcc -O2 -municode -mwindows -o XSPtune.exe windows-launcher.c launcher-res.o -lshlwapi -lshell32
 */
#include <windows.h>
#include <shellapi.h>
#include <shlwapi.h>

static int exists(const wchar_t *path) {
    DWORD a = GetFileAttributesW(path);
    return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY);
}

int WINAPI wWinMain(HINSTANCE inst, HINSTANCE prev, PWSTR args, int show) {
    wchar_t gui[MAX_PATH], dir[MAX_PATH], cmd[MAX_PATH], params[MAX_PATH + 16];
    (void)inst; (void)prev; (void)args; (void)show;

    DWORD n = ExpandEnvironmentStringsW(L"%USERPROFILE%\\.local\\bin\\xsptune-gui.exe", gui, MAX_PATH);
    if (n > 0 && n <= MAX_PATH && exists(gui)) {
        ShellExecuteW(NULL, L"open", gui, NULL, NULL, SW_SHOWNORMAL);
        return 0;
    }

    n = GetModuleFileNameW(NULL, dir, MAX_PATH);
    if (n == 0 || n >= MAX_PATH || !PathRemoveFileSpecW(dir) || !PathCombineW(cmd, dir, L"XSPtune.cmd")
            || !exists(cmd)) {
        MessageBoxW(NULL, L"XSPtune.cmd was not found next to XSPtune.exe. Extract the whole download "
                          L"(both files) to the same folder and try again.", L"XSPtune", MB_ICONERROR);
        return 1;
    }
    wsprintfW(params, L"/c \"\"%s\"\"", cmd);                 /* cmd /c ""C:\path\XSPtune.cmd"" */
    ShellExecuteW(NULL, L"open", L"cmd.exe", params, dir, SW_SHOWNORMAL);
    return 0;
}
