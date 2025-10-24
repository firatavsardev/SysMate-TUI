#!/usr/bin/env python3
import curses
import datetime as _dt
import os
import platform
import shutil
import socket
import subprocess
import textwrap
import time
from typing import List, Optional

AUTO_REFRESH_INTERVAL_SEC: float = 2.0


def run_cmd(args: List[str], timeout: float = 8.0) -> str:
    """Run a system command safely and return combined stdout/stderr.

    - Uses shell=False (safer). If command is missing or times out, returns an
      error string prefixed with "[Hata]".
    """
    try:
        proc = subprocess.run(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
            text=True,
        )
        stdout = proc.stdout or ""
        stderr = proc.stderr or ""
        combined = stdout + ("\n" + stderr if stderr else "")
        if not combined.strip():
            combined = f"[Bilgi] Komut boş çıktı döndürdü: {' '.join(args)}"
        return combined
    except subprocess.TimeoutExpired:
        return f"[Hata] Timeout: {' '.join(args)} {timeout:.1f}s içinde tamamlanmadı"
    except FileNotFoundError:
        return f"[Hata] Komut bulunamadı: {' '.join(args)}"
    except Exception as exc:  # pragma: no cover - beklenmeyen durumlar
        return f"[Hata] Komut çalıştırılamadı: {' '.join(args)}\n{exc}"


def _psutil_available() -> bool:
    try:
        import psutil  # type: ignore  # noqa: F401

        return True
    except Exception:
        return False


def get_system_info() -> str:
    """Return basic system information."""
    uname = platform.uname()
    hostname = socket.gethostname()
    now = _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Uptime
    uptime_str = "Bilinmiyor"
    try:
        if _psutil_available():
            import psutil  # type: ignore

            boot_time = _dt.datetime.fromtimestamp(psutil.boot_time())
            delta = _dt.datetime.now() - boot_time
            uptime_str = str(delta).split(".")[0]
        else:
            # /proc/uptime fallback
            with open("/proc/uptime", "r", encoding="utf-8") as f:
                seconds = float(f.read().split()[0])
                uptime_str = str(_dt.timedelta(seconds=int(seconds)))
    except Exception:
        pass

    lines = [
        "Sistem Bilgisi",
        "==============",
        f"Tarih/Zaman : {now}",
        f"Hostname    : {hostname}",
        f"OS          : {uname.system} {uname.release} ({uname.version})",
        f"Mimari      : {uname.machine}",
        f"CPU         : {uname.processor or 'Bilinmiyor'}",
        f"Uptime      : {uptime_str}",
    ]
    return "\n".join(lines)


def get_disk_usage() -> str:
    """Return disk usage; prefer psutil, fallback to df -h."""
    try:
        if _psutil_available():
            import psutil  # type: ignore

            lines = ["Disk Kullanımı", "============="]
            seen = set()
            for part in psutil.disk_partitions(all=False):
                if not part.mountpoint or part.mountpoint in seen:
                    continue
                seen.add(part.mountpoint)
                try:
                    usage = psutil.disk_usage(part.mountpoint)
                    lines.append(
                        f"{part.device:20} {part.mountpoint:15} "
                        f"{usage.percent:3.0f}% {usage.used//(1024**3)}G/"
                        f"{usage.total//(1024**3)}G"
                    )
                except Exception:
                    continue
            if len(lines) > 2:
                return "\n".join(lines)
        # fallback
        return run_cmd(["df", "-h"])
    except Exception:
        return run_cmd(["df", "-h"])


def get_cpu_ram() -> str:
    """Return CPU and RAM info; psutil preferred without blocking."""
    if _psutil_available():
        try:
            import psutil  # type: ignore

            cpu_percent = psutil.cpu_percent(interval=0.0)  # non-blocking snapshot
            per_cpu = psutil.cpu_percent(interval=0.0, percpu=True)
            vm = psutil.virtual_memory()
            sm = psutil.swap_memory()
            lines = [
                "CPU / RAM",
                "=========",
                f"CPU Toplam  : {cpu_percent:.1f}%",
                f"CPU Çekirdek: {[f'{p:.0f}%' for p in per_cpu]}",
                f"RAM         : {vm.percent:.1f}% ({vm.used//(1024**3)}G/"
                f"{vm.total//(1024**3)}G)",
                f"Swap        : {sm.percent:.1f}% ({sm.used//(1024**3)}G/"
                f"{sm.total//(1024**3)}G)",
            ]
            return "\n".join(lines)
        except Exception:
            pass
    # fallback to top snapshot
    if shutil.which("top"):
        return run_cmd(["top", "-bn1"])
    return "[Bilgi] psutil/top bulunamadı. CPU/RAM bilgisi mevcut değil."


def get_network_info() -> str:
    """Return basic network info using ip/ifconfig."""
    if shutil.which("ip"):
        return run_cmd(["ip", "-br", "address"])
    if shutil.which("ifconfig"):
        return run_cmd(["ifconfig"])
    return "[Bilgi] Ağ komutları (ip/ifconfig) mevcut değil."


def get_services() -> str:
    """Return running services list using systemctl or service fallback."""
    if shutil.which("systemctl"):
        return run_cmd(["systemctl", "list-units", "--type=service", "--state=running"])
    if shutil.which("service"):
        return run_cmd(["service", "--status-all"])
    return "[Bilgi] Servis yönetim komutları (systemctl/service) mevcut değil."


def do_update_check() -> str:
    """Run apt update with best-effort non-interactive behavior.

    Tries `sudo -n apt update` first (no password prompt). If it fails, tries
    `apt update -s` (simulation) so that the user at least sees planned updates.
    """
    sudo_bin = shutil.which("sudo")
    apt_bin = shutil.which("apt")
    if not apt_bin:
        return "[Hata] apt bulunamadı."

    if sudo_bin:
        out = run_cmd([sudo_bin, "-n", apt_bin, "update"])
        if "password" not in out.lower() and "sudo:" not in out.lower():
            return out
        # fall through to simulation if password required
    return run_cmd([apt_bin, "update", "-s"])  # simulate


class TUILayout:
    def __init__(self, stdscr: "curses._CursesWindow") -> None:
        self.stdscr = stdscr
        try:
            curses.curs_set(0)
        except Exception:
            pass
        self.stdscr.nodelay(False)
        self.stdscr.timeout(200)  # 200ms loop tick for auto-refresh

        curses.start_color()
        try:
            curses.use_default_colors()
        except Exception:
            pass
        # Colors
        curses.init_pair(1, curses.COLOR_WHITE, -1)  # normal
        curses.init_pair(2, curses.COLOR_BLACK, curses.COLOR_CYAN)  # selection
        curses.init_pair(3, curses.COLOR_BLACK, curses.COLOR_WHITE)  # header
        curses.init_pair(4, curses.COLOR_BLACK, curses.COLOR_GREEN)  # status ok
        curses.init_pair(5, curses.COLOR_WHITE, curses.COLOR_BLUE)  # content header
        curses.init_pair(7, curses.COLOR_WHITE, curses.COLOR_RED)  # error status

        self.menu_items = [
            ("system", "Sistem Bilgisi", get_system_info),
            ("disk", "Disk Kullanımı", get_disk_usage),
            ("cpu", "CPU / RAM", get_cpu_ram),
            ("net", "Ağ Bilgisi", get_network_info),
            ("svc", "Servisler", get_services),
            ("apt", "Güncelleme (apt update)", do_update_check),
        ]
        self.menu_index = 0
        self.content_text: str = ""
        self.content_lines: List[str] = []
        self.content_scroll = 0
        self.auto_refresh = False
        self.last_refreshed: Optional[_dt.datetime] = None
        self.last_error: Optional[str] = None

        self.update_content()

    # -------- Providers / UI helpers --------
    def update_content(self) -> None:
        key, label, fn = self.menu_items[self.menu_index]
        text = fn()
        self.content_text = text
        self.content_lines = text.splitlines() or [""]
        self.content_scroll = 0
        self.last_refreshed = _dt.datetime.now()
        self.last_error = None if not text.startswith("[Hata]") else text

    def _draw_header(self, height: int, width: int) -> None:
        title = f" SysMate TUI v1.0 ({socket.gethostname()}) "
        self._hline(0, 0, width, color=3, title=title)
        help_line = "Kısayollar: ↑/↓, Enter, R=Yenile, T=Auto, G=apt, H=Yardım, Q=Çıkış, PgUp/PgDn=Kaydır"
        self._addnstr(1, 1, help_line, width - 2, curses.color_pair(1))

    def _draw_menu(self, height: int, width: int, menu_w: int) -> None:
        self._box(2, 0, height - 3, menu_w, title=" MENÜ ")
        visible_h = height - 5  # box minus header/footer lines
        start_y = 3
        for idx, (_, label, _) in enumerate(self.menu_items):
            if idx >= visible_h:
                break
            y = start_y + idx
            sel = idx == self.menu_index
            prefix = "▶ " if sel else "  "
            text = prefix + label
            color = curses.color_pair(2) if sel else curses.color_pair(1)
            self._addnstr(y, 1, text, menu_w - 2, color)

    def _draw_content(self, height: int, width: int, menu_w: int) -> None:
        x = menu_w + 1
        w = width - x
        self._box(2, x, height - 3, w, title=" ÇIKTI ")
        inner_h = height - 5
        if inner_h <= 0:
            return
        start_y = 3
        max_lines = inner_h
        top = max(0, min(self.content_scroll, max(0, len(self.content_lines) - max_lines)))
        for i in range(max_lines):
            ln_idx = top + i
            if ln_idx >= len(self.content_lines):
                break
            line = self.content_lines[ln_idx]
            self._addnstr(start_y + i, x + 1, line, w - 2, curses.color_pair(1))

    def _draw_status(self, height: int, width: int) -> None:
        status_text = self._status_text()
        color = curses.color_pair(7) if self.last_error else curses.color_pair(4)
        self._hline(height - 1, 0, width, color=color, title=f" {status_text} ")

    def _status_text(self) -> str:
        label = self.menu_items[self.menu_index][1]
        ts = self.last_refreshed.strftime("%H:%M:%S") if self.last_refreshed else "-"
        auto = "Açık" if self.auto_refresh else "Kapalı"
        return f"Seçim: {label} | Son: {ts} | Auto: {auto}"

    # -------- Drawing primitives --------
    def _hline(self, y: int, x: int, width: int, color: int, title: Optional[str] = None) -> None:
        try:
            self.stdscr.attron(curses.color_pair(color))
            self.stdscr.hline(y, x, ord(" "), width)
            if title:
                self._addnstr(y, x, title.ljust(width), width, curses.color_pair(color))
        finally:
            self.stdscr.attroff(curses.color_pair(color))

    def _box(self, y: int, x: int, h: int, w: int, title: Optional[str] = None) -> None:
        # Simple filled box with header strip
        try:
            self.stdscr.attron(curses.color_pair(5))
            self.stdscr.hline(y, x, ord(" "), w)
            if title:
                self._addnstr(y, x, title.ljust(w), w, curses.color_pair(5))
        finally:
            self.stdscr.attroff(curses.color_pair(5))
        for i in range(1, h):
            self._addnstr(y + i, x, " ", 1, curses.color_pair(1))
            self._addnstr(y + i, x + w - 1, " ", 1, curses.color_pair(1))

    def _addnstr(self, y: int, x: int, s: str, n: int, attr: int) -> None:
        # Ensure not to raise on overflow
        try:
            self.stdscr.addnstr(y, x, s, n, attr)
        except curses.error:
            pass

    # -------- Modal dialogs --------
    def _modal(self, title: str, message: str, confirm: bool = False) -> bool:
        height, width = self.stdscr.getmaxyx()
        lines = textwrap.wrap(message, width=60)
        box_w = min(64, max(len(title) + 4, max((len(l) for l in lines), default=0) + 4))
        box_h = len(lines) + 6
        top = max(0, (height - box_h) // 2)
        left = max(0, (width - box_w) // 2)

        # Draw window
        try:
            self.stdscr.attron(curses.color_pair(3))
            for i in range(box_h):
                self.stdscr.hline(top + i, left, ord(" "), box_w)
            self._addnstr(top, left, f" {title} ", box_w, curses.color_pair(3))
        finally:
            self.stdscr.attroff(curses.color_pair(3))

        for i, line in enumerate(lines):
            self._addnstr(top + 2 + i, left + 2, line, box_w - 4, curses.color_pair(1))

        hint = "[Y] Evet  [N] Hayır" if confirm else "[Enter] Kapat"
        self._addnstr(top + box_h - 2, left + 2, hint, box_w - 4, curses.color_pair(1))
        self.stdscr.refresh()

        while True:
            ch = self.stdscr.getch()
            if not confirm and ch in (curses.KEY_ENTER, 10, 13):
                return True
            if confirm:
                if ch in (ord("y"), ord("Y")):
                    return True
                if ch in (ord("n"), ord("N"), 27):
                    return False

    # -------- Main loop --------
    def loop(self) -> None:
        while True:
            height, width = self.stdscr.getmaxyx()
            menu_w = max(26, int(width * 0.28))

            # Resize handling
            if curses.is_term_resized(height, width):
                try:
                    curses.resizeterm(height, width)
                except Exception:
                    pass

            self.stdscr.erase()
            self._draw_header(height, width)
            self._draw_menu(height, width, menu_w)
            self._draw_content(height, width, menu_w)
            self._draw_status(height, width)
            self.stdscr.refresh()

            # Auto refresh tick
            if self.auto_refresh and self.menu_items[self.menu_index][0] in {"cpu", "system", "net"}:
                if not self.last_refreshed or (time.time() - self.last_refreshed.timestamp()) >= AUTO_REFRESH_INTERVAL_SEC:
                    self.update_content()

            ch = self.stdscr.getch()
            if ch == -1:
                continue
            if ch in (ord("q"), ord("Q")):
                break
            if ch in (curses.KEY_UP, ord("k")):
                self.menu_index = (self.menu_index - 1) % len(self.menu_items)
                self.update_content()
            elif ch in (curses.KEY_DOWN, ord("j")):
                self.menu_index = (self.menu_index + 1) % len(self.menu_items)
                self.update_content()
            elif ch in (curses.KEY_ENTER, 10, 13, ord(" ")):
                self.update_content()
            elif ch in (ord("r"), ord("R")):
                self.update_content()
            elif ch in (ord("t"), ord("T")):
                self.auto_refresh = not self.auto_refresh
            elif ch in (ord("g"), ord("G")):
                if self._modal("apt update", "Güncelleme kontrolü çalıştırılsın mı?", confirm=True):
                    self.menu_index = next(i for i, it in enumerate(self.menu_items) if it[0] == "apt")
                    self.update_content()
            elif ch in (ord("h"), ord("H")):
                self._modal(
                    "Yardım",
                    ("↑/↓, j/k: Menü\n"
                     "Enter/Space: Yenile\n"
                     "R: Yenile, T: Otomatik\n"
                     "G: apt update (onaylı)\n"
                     "PgUp/PgDn: Kaydır\n"
                     "Q: Çıkış"),
                    confirm=False,
                )
            elif ch == curses.KEY_PPAGE:  # PgUp
                self.content_scroll = max(0, self.content_scroll - 5)
            elif ch == curses.KEY_NPAGE:  # PgDn
                self.content_scroll = min(len(self.content_lines), self.content_scroll + 5)
            elif ch == curses.KEY_RESIZE:
                # force redraw next iteration
                pass


def _main(stdscr: "curses._CursesWindow") -> None:
    ui = TUILayout(stdscr)
    ui.loop()


def main() -> None:
    curses.wrapper(_main)


if __name__ == "__main__":
    main()
