#pragma once

#include <cstdlib>
#include <string>
#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#else
#include <cerrno>
#include <spawn.h>
#include <sys/wait.h>
#include <unistd.h>
#ifdef __APPLE__
#include <crt_externs.h>
#else
extern char **environ;
#endif
#endif

namespace filmlab {
// Paths are supplied as a working directory or a positional argument, never
// interpolated into commands. Only the two fixed editor modes are accepted.
inline bool launchEditor(bool stock) {
#ifdef _WIN32
    const auto local = _wgetenv(L"LOCALAPPDATA");
    const auto custom = _wgetenv(L"FILMLAB_DATA_DIR");
    if (!local || !*local) return false;
    std::wstring dir = custom && *custom ? custom : std::wstring(local) + L"\\FilmLab";
    dir += L"\\Tools";
    if (GetFileAttributesW((dir + L"\\filmlab\\panel.py").c_str()) == INVALID_FILE_ATTRIBUTES)
        return false;
    wchar_t windows[MAX_PATH];
    const UINT size = GetWindowsDirectoryW(windows, MAX_PATH);
    if (!size || size >= MAX_PATH) return false;
    const std::wstring launchers[] = {
        std::wstring(local) + L"\\Programs\\Python\\Launcher\\py.exe",
        std::wstring(windows) + L"\\py.exe",
        std::wstring(local) + L"\\Microsoft\\WindowsApps\\py.exe"
    };
    for (const auto &path : launchers) {
        std::wstring cmd = L"py.exe -3 -E -m filmlab panel --editor ";
        cmd += stock ? L"stock" : L"textures";
        STARTUPINFOW startup{};
        startup.cb = sizeof(startup);
        PROCESS_INFORMATION child{};
        if (CreateProcessW(path.c_str(), cmd.data(), nullptr, nullptr, FALSE, CREATE_NO_WINDOW,
                           nullptr, dir.c_str(), &startup, &child)) {
            CloseHandle(child.hThread);
            CloseHandle(child.hProcess);
            return true;
        }
    }
    return false;
#else
    const auto home = std::getenv("HOME");
    const auto custom = std::getenv("FILMLAB_DATA_DIR");
    if (!home || !*home) return false;
#ifdef __APPLE__
    std::string dir = std::string(home) + "/Library/Application Support/FilmLab";
    auto env = *_NSGetEnviron();
#else
    const auto data = std::getenv("XDG_DATA_HOME");
    std::string dir = (data && *data ? data : std::string(home) + "/.local/share") + "/FilmLab";
    auto env = environ;
#endif
    if (custom && *custom) dir = custom;
    dir += "/Tools";
    if (dir.front() != '/' || access((dir + "/filmlab/panel.py").c_str(), R_OK)) return false;
    // A short-lived helper backgrounds Python, so Resolve never waits on the
    // editor's lifetime and no detached thread can outlive the OFX library.
    char shell[] = "/bin/sh", flag[] = "-c";
    char script[] = "cd \"$1\" || exit 1; "
                    "for py in /usr/local/bin/python3 /opt/homebrew/bin/python3 /usr/bin/python3; do "
                    "if [ -x \"$py\" ]; then \"$py\" -E -m filmlab panel --editor \"$2\" </dev/null & exit 0; fi; "
                    "done; exit 1";
    char film[] = "stock", texture[] = "textures";
    char *args[] = {shell, flag, script, shell, dir.data(), stock ? film : texture, nullptr};
    pid_t pid;
    if (posix_spawn(&pid, shell, nullptr, nullptr, args, env)) return false;
    int status = 0;
    while (waitpid(pid, &status, 0) < 0)
        if (errno != EINTR) return false;
    return WIFEXITED(status) && WEXITSTATUS(status) == 0;
#endif
}
} // namespace filmlab
