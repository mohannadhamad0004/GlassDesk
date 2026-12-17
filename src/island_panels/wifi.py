"""The quick controls panel for choosing a Wi-Fi network."""

from functools import partial

from island_host import Panel
from v08_dock import content_ink, token_color
from v08_shell import Worker
import wifi_networks


WIDTH, PAGE, ROW = 448, 5, 40


def create(host):
    return WifiPanel(host)


class WifiPanel(Panel):
    id = "wifi"
    priority = 11
    quick_link = "Wi-Fi networks"

    def __init__(self, host):
        self.host = host
        self.worker = None
        self.networks = []
        self.page = 0
        self.busy = False
        self.message = ""

    def on_show(self, host):
        if self.worker is None:
            self.worker = Worker(host.root)
        self.refresh()

    def close(self):
        if self.worker is not None:
            self.worker.close()
            self.worker = None

    def refresh(self, message=""):
        if self.busy or self.host.current() != self.id:
            return
        self.busy = True
        self.message = message or "Scanning for Wi-Fi networks…"
        self.worker.submit(wifi_networks.scan, partial(self._received, message))
        self.host.request_redraw()

    def _received(self, message, result):
        self.busy = False
        if isinstance(result, Exception):
            self.networks = []
            self.message = "Wi-Fi scan unavailable. Open Wi-Fi in Windows."
        else:
            self.networks = result
            self.message = message or ("" if result else "No nearby Wi-Fi networks found.")
        self.page = min(self.page, max(0, (len(self.networks) - 1) // PAGE))
        if self.host.current() == self.id:
            self.host.request_redraw()

    def open_windows(self):
        if self.host.current() != self.id:
            return
        try:
            wifi_networks.open_windows_networks()
        except OSError:
            self.message = "Could not open Wi-Fi in Windows."
            self.host.request_redraw()
        else:
            self.host.hide(self.id)

    def select(self, network):
        if (self.host.current() != self.id or self.busy or network.connected
                or network not in self.networks):
            return
        if not network.profile:
            self.open_windows()
            return
        self.busy = True
        self.message = f"Connecting to {network.ssid}…"
        self.host.request_redraw()
        self.worker.submit(partial(wifi_networks.connect, network), self._connected)

    def _connected(self, result):
        self.busy = False
        self.refresh("" if result is True else "Connection unconfirmed. Open Wi-Fi in Windows.")

    def next_page(self):
        self.page = (self.page + 1) % max(1, (len(self.networks) + PAGE - 1) // PAGE)
        self.host.request_redraw()

    def size(self, scale):
        return WIDTH, 120 + ROW * min(PAGE, len(self.networks))

    def paint(self, host, canvas):
        ink = token_color(content_ink(host.desktop, "text_primary"))[0]
        button = partial(host.desktop.button, canvas)
        canvas.text(16, 12, 230, 28, self.quick_link, 15, ink, 600)
        if not self.busy:
            button(WIDTH - 162, 12, 76, 28, "Refresh", self.refresh, host.surface)
        button(WIDTH - 82, 12, 66, 28, "Back", partial(host.hide, self.id), host.surface)
        rows = self.networks[self.page * PAGE:(self.page + 1) * PAGE]
        for index, network in enumerate(rows):
            y = 46 + ROW * index
            canvas.text(16, y, 224, ROW, network.ssid, 13, ink, 600)
            signal = "—" if network.strength is None else f"{network.strength}%"
            canvas.text(244, y, 50, ROW, signal, 13, ink, 400, True)
            label = "Connect" if network.profile else "Open in Windows"
            if network.connected or self.busy:
                canvas.text(300, y, 132, ROW, "Connected" if network.connected else label,
                            13, ink, 400, True)
            else:
                button(300, y + 2, 132, ROW - 4, label, partial(self.select, network),
                       host.surface, key=(self.id, network.ssid))
        y = 46 + ROW * min(PAGE, len(self.networks))
        canvas.text(16, y, WIDTH - 32, 22, self.message, 12, ink)
        button(16, y + 26, 160, 32, "Wi-Fi in Windows", self.open_windows, host.surface)
        if len(self.networks) > PAGE:
            button(WIDTH - 126, y + 26, 110, 32, "Next page", self.next_page, host.surface)
