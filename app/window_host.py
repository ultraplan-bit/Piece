"""
独立窗口进程入口

单独跑一个进程用 WebView2 显示管理界面：无浏览器扩展、无账号同步、无浏览器右键菜单。
与 NiceGUI 的 native 模式的区别在于——服务进程只负责把它拉起来，不监视它的存活，
窗口关掉只是这个进程退出，服务和两个 MCP 端口照常。

启动方式（由 app/window.py 拉起，不用手动运行）:
- 开发环境: python -m app.window_host <url>
- 打包环境: Piece.exe --window <url>
"""

import ctypes
import logging
import os
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

logger = logging.getLogger(__name__)

_WM_NCCALCSIZE = 0x0083
_WM_NCDESTROY = 0x0082
_WM_SETICON = 0x0080
_WM_NCLBUTTONDOWN = 0x00A1
_HTCAPTION = 2
_HTTOP = 12
_ICON_SMALL = 0
_ICON_BIG = 1
_IMAGE_ICON = 1
_LR_LOADFROMFILE = 0x0010
_SM_CXSIZEFRAME = 32
_SM_CYSIZEFRAME = 33
_SM_CXPADDEDBORDER = 92
_SWP_FRAMECHANGED = 0x0020
_SWP_NOMOVE = 0x0002
_SWP_NOSIZE = 0x0001
_SWP_NOZORDER = 0x0004
_DWMWA_USE_IMMERSIVE_DARK_MODE = 20
_DWMWA_USE_IMMERSIVE_DARK_MODE_OLD = 19
_SUBCLASS_ID = 0x50494543  # "PIEC"


def _set_dwm_dark_mode(hwnd: int, dark: bool) -> None:
    if sys.platform != "win32" or not hwnd:
        return
    try:
        dwmapi = ctypes.windll.dwmapi
        value = ctypes.c_int(1 if dark else 0)
        for attr in (_DWMWA_USE_IMMERSIVE_DARK_MODE, _DWMWA_USE_IMMERSIVE_DARK_MODE_OLD):
            dwmapi.DwmSetWindowAttribute(
                ctypes.c_void_p(hwnd),
                ctypes.c_uint(attr),
                ctypes.byref(value),
                ctypes.sizeof(value),
            )
    except Exception:
        logger.debug("设置窗口暗色属性失败", exc_info=True)


class _DirectoryApi:
    """仅由本地工作台显式点击触发的目录与桌面窗口控制；不接受命令或文件打开。"""

    def __init__(self, url):
        self._origin = self._url_origin(url)
        self._window: Any = None

    @staticmethod
    def _url_origin(url):
        parsed = urlsplit(url or "")
        return parsed.scheme, parsed.hostname, parsed.port

    def _check_origin(self):
        if self._window is None or self._url_origin(self._window.get_current_url()) != self._origin:
            raise PermissionError("Directory actions are only available in the local workspace")
        if self._origin[1] not in {"localhost", "127.0.0.1", "::1"}:
            raise PermissionError("Directory actions require a local workspace")

    def _hwnd(self) -> int:
        native = getattr(self._window, "native", None)
        if native is None:
            return 0
        return int(native.Handle.ToInt64())

    def _invoke_ui(self, callback, *, wait: bool = False) -> None:
        native = getattr(self._window, "native", None)
        if native is None or getattr(native, "IsDisposed", False):
            return
        from System import Action  # type: ignore[import-not-found]

        action = Action(callback)
        if wait:
            native.Invoke(action)
        else:
            native.BeginInvoke(action)

    def choose_directory(self, initial=""):
        import webview
        self._check_origin()
        path = Path(str(initial)).expanduser() if initial else None
        result = self._window.create_file_dialog(
            webview.FileDialog.FOLDER, directory=str(path) if path and path.is_dir() else "")
        return str(Path(result[0]).resolve()) if result else None

    def open_directory(self, directory, exported):
        self._check_origin()
        path = Path(str(directory)).expanduser().resolve(strict=True)
        if not path.is_dir() or not isinstance(exported, list) or not exported:
            raise ValueError("No exported directory is available")
        # 打开位置只接受本次结果里的 Skill 目录，并验证实际存在的产物。
        for name in exported:
            if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", name):
                raise ValueError("Invalid exported skill")
            artifact = (path / name / "SKILL.md").resolve(strict=True)
            if path not in artifact.parents or not artifact.is_file():
                raise ValueError("Exported skill is no longer available")
        os.startfile(str(path))
        return True

    def start_drag(self) -> bool:
        """触发原生 Windows 标题栏拖拽（支持 Aero Snap 贴边分屏）。"""
        self._check_origin()
        if sys.platform != "win32":
            return False

        def _drag():
            hwnd = self._hwnd()
            if hwnd:
                ctypes.windll.user32.ReleaseCapture()
                ctypes.windll.user32.SendMessageW(hwnd, _WM_NCLBUTTONDOWN, _HTCAPTION, 0)

        self._invoke_ui(_drag, wait=False)
        return True

    def start_resize_top(self) -> bool:
        """触发窗口顶部边缘上下缩放（未最大化时有效）。"""
        self._check_origin()
        if sys.platform != "win32" or self.is_maximized():
            return False

        def _resize():
            hwnd = self._hwnd()
            if hwnd and not ctypes.windll.user32.IsZoomed(hwnd):
                ctypes.windll.user32.ReleaseCapture()
                ctypes.windll.user32.SendMessageW(hwnd, _WM_NCLBUTTONDOWN, _HTTOP, 0)

        self._invoke_ui(_resize, wait=False)
        return True

    def minimize_window(self) -> bool:
        self._check_origin()
        self._window.minimize()
        return True

    def is_maximized(self) -> bool:
        self._check_origin()
        if sys.platform != "win32":
            return False
        hwnd = self._hwnd()
        return bool(hwnd and ctypes.windll.user32.IsZoomed(hwnd))

    def toggle_maximize(self) -> bool:
        self._check_origin()
        if self.is_maximized():
            self._window.restore()
            return False
        self._window.maximize()
        return True

    def close_window(self) -> bool:
        self._check_origin()
        self._window.destroy()
        return True

    def set_theme_mode(self, dark: bool) -> bool:
        self._check_origin()
        if sys.platform != "win32":
            return False

        def _apply():
            _set_dwm_dark_mode(self._hwnd(), bool(dark))

        self._invoke_ui(_apply, wait=False)
        return True


def _install_win32_chrome(window, icon_path: str | None) -> None:
    """在 Windows 下隐藏原生标题栏并保留缩放/贴边分屏与自定义图标。"""
    if sys.platform != "win32":
        return
    import ctypes.wintypes as wt
    from System import Action  # type: ignore[import-not-found]

    user32 = ctypes.windll.user32
    comctl32 = ctypes.windll.comctl32
    dwmapi = ctypes.windll.dwmapi

    subclass_proc_type = ctypes.WINFUNCTYPE(
        ctypes.c_ssize_t, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM, ctypes.c_size_t, ctypes.c_size_t
    )

    class _NCCALCSIZE_PARAMS(ctypes.Structure):
        _fields_ = [("rgrc", wt.RECT * 3), ("lppos", ctypes.c_void_p)]

    class _MARGINS(ctypes.Structure):
        _fields_ = [
            ("cxLeftWidth", ctypes.c_int),
            ("cxRightWidth", ctypes.c_int),
            ("cyTopHeight", ctypes.c_int),
            ("cyBottomHeight", ctypes.c_int),
        ]

    comctl32.SetWindowSubclass.argtypes = [wt.HWND, subclass_proc_type, ctypes.c_size_t, ctypes.c_size_t]
    comctl32.SetWindowSubclass.restype = wt.BOOL
    comctl32.RemoveWindowSubclass.argtypes = [wt.HWND, subclass_proc_type, ctypes.c_size_t]
    comctl32.RemoveWindowSubclass.restype = wt.BOOL
    comctl32.DefSubclassProc.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    comctl32.DefSubclassProc.restype = ctypes.c_ssize_t

    state = {"proc": None, "icons": []}

    def _apply_on_ui_thread():
        native = getattr(window, "native", None)
        if native is None or getattr(native, "IsDisposed", False):
            return
        hwnd = int(native.Handle.ToInt64())
        if not hwnd:
            return

        def _wnd_proc(h, msg, wp, lp, uid, data):
            if msg == _WM_NCCALCSIZE and wp:
                params = ctypes.cast(lp, ctypes.POINTER(_NCCALCSIZE_PARAMS)).contents
                pad = user32.GetSystemMetrics(_SM_CXPADDEDBORDER)
                fx = user32.GetSystemMetrics(_SM_CXSIZEFRAME) + pad
                fy = user32.GetSystemMetrics(_SM_CYSIZEFRAME) + pad
                rect = params.rgrc[0]
                if user32.IsZoomed(h):
                    rect.left += fx
                    rect.top += fy
                    rect.right -= fx
                    rect.bottom -= fy
                else:
                    # 顶部不留原生标题栏高度，左右下保留系统隐形缩放边框
                    rect.left += fx
                    rect.right -= fx
                    rect.bottom -= fy
                return 0
            if msg == _WM_NCDESTROY:
                if state["proc"] is not None:
                    comctl32.RemoveWindowSubclass(h, state["proc"], _SUBCLASS_ID)
                for hicon in state["icons"]:
                    user32.DestroyIcon(hicon)
                state["icons"].clear()
            return comctl32.DefSubclassProc(h, msg, wp, lp)

        proc = subclass_proc_type(_wnd_proc)
        if comctl32.SetWindowSubclass(hwnd, proc, _SUBCLASS_ID, 0):
            # 持有回调引用，防止 GC 回收触发崩溃
            state["proc"] = proc
            window._piece_subclass_state = state
            margins = _MARGINS(0, 0, 1, 0)
            dwmapi.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(margins))
            user32.SetWindowPos(
                hwnd, 0, 0, 0, 0, 0,
                _SWP_FRAMECHANGED | _SWP_NOMOVE | _SWP_NOSIZE | _SWP_NOZORDER,
            )

        # 修复开发态任务栏 / Alt+Tab 图标（pywebview WinForms 默认从 python.exe 提取图标）
        resolved_icon = Path(icon_path) if icon_path else None
        if resolved_icon is None or not resolved_icon.is_file():
            try:
                from app.platform import get_icon_path
                candidate = get_icon_path()
                if candidate.is_file():
                    resolved_icon = candidate
            except Exception:
                resolved_icon = None
        if resolved_icon is not None and resolved_icon.is_file():
            for size, slot in ((32, _ICON_BIG), (16, _ICON_SMALL)):
                hicon = user32.LoadImageW(0, str(resolved_icon), _IMAGE_ICON, size, size, _LR_LOADFROMFILE)
                if hicon:
                    user32.SendMessageW(hwnd, _WM_SETICON, slot, hicon)
                    state["icons"].append(hicon)

    native = getattr(window, "native", None)
    if native is not None:
        native.Invoke(Action(_apply_on_ui_thread))


def _sync_maximized_state(window) -> None:
    if sys.platform != "win32":
        return
    try:
        native = getattr(window, "native", None)
        if native is None or getattr(native, "IsDisposed", False):
            return
        hwnd = int(native.Handle.ToInt64())
        maximized = bool(hwnd and ctypes.windll.user32.IsZoomed(hwnd))
        window.evaluate_js(
            f"document.documentElement.dataset.windowMaximized = {'true' if maximized else 'false'};"
        )
    except Exception:
        pass


def run(url: str, icon: str | None = None) -> None:
    """打开窗口并阻塞到窗口关闭"""
    import webview

    # 默认禁止下载，导出原件/解析产物要靠它
    webview.settings["ALLOW_DOWNLOADS"] = True

    directory_api = _DirectoryApi(url)
    window = webview.create_window(
        "Piece",
        url,
        width=1200,
        height=760,
        min_size=(840, 560),
        js_api=directory_api,
    )
    directory_api._window = window

    if window is not None:
        window.events.shown += lambda: _install_win32_chrome(window, icon)
        window.events.resized += lambda *_: _sync_maximized_state(window)
        window.events.loaded += lambda: _sync_maximized_state(window)

    # private_mode 默认开启：不落 cookie、不存登录态，界面本身也不用浏览器存储
    webview.start(icon=icon)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--window"]
    if not args:
        sys.exit("usage: python -m app.window_host <url> [icon]")
    run(args[0], args[1] if len(args) > 1 else None)
