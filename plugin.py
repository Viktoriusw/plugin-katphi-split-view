#!/usr/bin/env python3
"""
Split View Plugin - Fixed side panel with custom web page
Allows users to keep a webpage visible while browsing in other tabs
"""

try:
    from split_view_i18n import tr
except ImportError:  # carpeta del plugin aún fuera de sys.path
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
    from split_view_i18n import tr
from plugins.plugin_base import PluginBase, PluginMetadata
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                               QPushButton, QLineEdit, QSplitter, QFrame,
                               QMessageBox, QGroupBox, QMenu)
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtCore import Qt, QUrl, QSettings, Signal, QPoint


class _SplitWebView(QWebEngineView):
    """QWebEngineView que abre target="_blank" / window.open en pestañas del navegador.

    Sin createWindow() QtWebEngine descarta esas navegaciones (OAuth, enlaces externos).
    """

    def __init__(self, browser_instance, parent=None):
        super().__init__(parent)
        self._browser = browser_instance

    def createWindow(self, window_type):
        tab_manager = getattr(self._browser, "tab_manager", None)
        if tab_manager is None or not hasattr(tab_manager, "add_new_tab"):
            # Sin gestor de pestañas: cargar el destino en la propia vista
            return self
        background = window_type == QWebEnginePage.WebWindowType.WebBrowserBackgroundTab
        try:
            return tab_manager.add_new_tab("about:blank", focus=not background, load=False)
        except TypeError:
            # Versiones del navegador sin los parámetros focus/load
            return self


class SplitViewWidget(QWidget):
    """Enhanced widget for split view - includes independent navigation"""

    close_requested = Signal()       # Signal to request closing the split view
    open_in_new_tab = Signal(str)    # URL to open in main browser tab

    def __init__(self, browser_instance, parent=None):
        super().__init__(parent)
        self.browser = browser_instance
        self.is_focused = False
        self._hovered_link_url = ""  # tracks last hovered link for context menu

        # Load saved URL
        self.settings = QSettings("Tellectus", "SplitViewPlugin")
        self.saved_url = self.settings.value("last_url", "https://duckduckgo.com")

        self.init_ui()

        # La URL guardada se carga al mostrar la vista (restore_page), no al
        # arrancar: oculta no debe hacer peticiones ni ejecutar la página
        self._suspended = True

        # Install event filter to detect focus
        self.web_view.installEventFilter(self)
    def init_ui(self):
        """Initialize UI with toolbar and web view"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # --- Toolbar ---
        toolbar = QFrame()
        toolbar.setObjectName("splitViewToolbar")
        toolbar.setFixedHeight(44)  # Force compact height

        # Use theme-neutral colors or inherit from global theme if possible
        # For now, hardcoding a clean look that works in both modes (standard Qt styling)
        toolbar.setStyleSheet("""
            QFrame#splitViewToolbar {
                background-color: #f0f0f0; 
                border-bottom: 1px solid #d0d0d0;
            }
        """) 
        # Attempt to use ThemeEngine if available (best effort)
        try:
            from ui.core.theme_engine import get_color
            bg = get_color("toolbar_background")
            border = get_color("border")
            toolbar.setStyleSheet(f"""
                QFrame#splitViewToolbar {{
                    background-color: {bg}; 
                    border-bottom: 1px solid {border};
                }}
            """)
        except ImportError:
            pass
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(4, 4, 4, 4)
        toolbar_layout.setSpacing(4)

        # Navigation Buttons
        self.btn_back = QPushButton(QIcon("icons/back.svg"), "")
        self.btn_back.setFixedSize(24, 24)
        self.btn_back.setToolTip(tr("Back"))
        self.btn_back.clicked.connect(lambda: self.web_view.back())

        self.btn_forward = QPushButton(QIcon("icons/forward.svg"), "")
        self.btn_forward.setFixedSize(24, 24)
        self.btn_forward.setToolTip(tr("Forward"))
        self.btn_forward.clicked.connect(lambda: self.web_view.forward())

        self.btn_reload = QPushButton(QIcon("icons/refresh.svg"), "")
        self.btn_reload.setFixedSize(24, 24)
        self.btn_reload.setToolTip(tr("Reload"))
        self.btn_reload.clicked.connect(lambda: self.web_view.reload())

        toolbar_layout.addWidget(self.btn_back)
        toolbar_layout.addWidget(self.btn_forward)
        toolbar_layout.addWidget(self.btn_reload)

        # Address Bar
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText(tr("Enter URL..."))
        self.url_input.returnPressed.connect(self._on_url_input_return)
        # Style it like a pill
        self.url_input.setStyleSheet("""
            QLineEdit {
                border: 1px solid #ccc;
                border-radius: 12px;
                padding: 2px 8px;
                background: white;
            }
        """)
        try:
            from ui.core.theme_engine import get_color
            bg_input = get_color("input_background")
            text_input = get_color("text_primary")
            border_input = get_color("input_border")
            self.url_input.setStyleSheet(f"""
                QLineEdit {{
                    border: 1px solid {border_input};
                    border-radius: 12px;
                    padding: 4px 10px;
                    background: {bg_input};
                    color: {text_input};
                }}
            """)
        except:
            pass
        toolbar_layout.addWidget(self.url_input)

        # Close Button
        self.btn_close = QPushButton(QIcon("icons/ide_close.svg"), "")
        self.btn_close.setFixedSize(24, 24)
        self.btn_close.setToolTip(tr("Close Split View"))
        self.btn_close.clicked.connect(self.close_requested.emit)
        # Make it red on hover
        self.btn_close.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background: #ffcccc;
                color: #d00000;
            }
        """)

        toolbar_layout.addWidget(self.btn_close)

        layout.addWidget(toolbar)

        # --- Web View ---
        self.web_view = _SplitWebView(self.browser)
        layout.addWidget(self.web_view)

        # Connect signals
        self.web_view.urlChanged.connect(self.on_url_changed)
        self.web_view.loadStarted.connect(self.on_load_started)
        self.web_view.loadFinished.connect(self.on_load_finished)
        self.web_view.titleChanged.connect(self.on_title_changed)

        # Rastrear el último link bajo el cursor para el menú contextual
        self.web_view.page().linkHovered.connect(self._on_link_hovered)

        # Menú contextual personalizado
        self.web_view.setContextMenuPolicy(Qt.CustomContextMenu)
        self.web_view.customContextMenuRequested.connect(self._show_context_menu)
    def suspend_page(self):
        """Al ocultar: recordar la URL y descargar la página (corta audio, vídeo y JS)."""
        current = self.web_view.url().toString()
        if current and current != "about:blank":
            self.saved_url = current
            self.settings.setValue("last_url", current)
        self.web_view.page().setAudioMuted(True)
        self.web_view.setUrl(QUrl("about:blank"))
        self._suspended = True

    def restore_page(self):
        """Al mostrar: volver a cargar la última URL si la vista estaba suspendida."""
        self.web_view.page().setAudioMuted(False)
        if self._suspended:
            self._suspended = False
            self.web_view.setUrl(QUrl(self.saved_url))

    def eventFilter(self, obj, event):
        """Filter events - Split View is now passive, no focus changes"""
        return super().eventFilter(obj, event)
    def _on_url_input_return(self):
        """Handle URL input return pressed"""
        url = self.url_input.text().strip()
        self.load_url(url)
    def load_url(self, url):
        """Load a URL programmatically"""
        # Una carga explícita sustituye a la restauración de la URL guardada
        self._suspended = False
        self.web_view.page().setAudioMuted(False)
        if isinstance(url, str):
            if not url.startswith(('http://', 'https://', 'file://', 'about:')):
                url = 'https://' + url
            self.web_view.setUrl(QUrl(url))
        elif isinstance(url, QUrl):
            self.web_view.setUrl(url)
    def on_url_changed(self, url):
        """Handle URL changed - update local address bar"""
        url_str = url.toString()
        self.url_input.setText(url_str)

        # Save persistence
        self.settings.setValue("last_url", url_str)
    def on_load_started(self):
        """Handle load started"""
        self.btn_reload.setIcon(QIcon("icons/stop.svg"))
        self.btn_reload.clicked.disconnect()
        self.btn_reload.clicked.connect(lambda: self.web_view.stop())
    def on_load_finished(self, success):
        """Handle load finished"""
        self.btn_reload.setIcon(QIcon("icons/refresh.svg"))
        try:
            self.btn_reload.clicked.disconnect()
        except:
            pass
        self.btn_reload.clicked.connect(lambda: self.web_view.reload())

        # Update styling based on success/fail?
    def on_title_changed(self, title):
        """Handle title changed"""
        # Could show tooltip or update something else
        pass
    def _on_link_hovered(self, url: str):
        """Guarda la URL del enlace sobre el que está el cursor."""
        self._hovered_link_url = url
    def _show_context_menu(self, pos: QPoint):
        """Muestra menú contextual personalizado con opción de abrir en nueva pestaña."""
        menu = QMenu(self)

        link_url = self._hovered_link_url.strip()
        current_url = self.web_view.url().toString()

        if link_url and link_url not in ("", "about:blank"):
            open_tab_action = QAction(QIcon("icons/newtab.svg"), tr("Abrir enlace en nueva pestaña"), self)
            open_tab_action.triggered.connect(lambda: self.open_in_new_tab.emit(link_url))
            menu.addAction(open_tab_action)
            menu.addSeparator()
        open_current_action = QAction(QIcon("icons/newtab.svg"), tr("Abrir página actual en nueva pestaña"), self)
        open_current_action.triggered.connect(lambda: self.open_in_new_tab.emit(current_url))
        menu.addAction(open_current_action)

        menu.addSeparator()

        back_action = QAction(QIcon("icons/back.svg"), tr("Atrás"), self)
        back_action.setEnabled(self.web_view.history().canGoBack())
        back_action.triggered.connect(self.web_view.back)
        menu.addAction(back_action)

        forward_action = QAction(QIcon("icons/forward.svg"), tr("Adelante"), self)
        forward_action.setEnabled(self.web_view.history().canGoForward())
        forward_action.triggered.connect(self.web_view.forward)
        menu.addAction(forward_action)

        reload_action = QAction(QIcon("icons/refresh.svg"), tr("Recargar"), self)
        reload_action.triggered.connect(self.web_view.reload)
        menu.addAction(reload_action)

        menu.exec(self.web_view.mapToGlobal(pos))
    def get_current_url(self):
        """Get current URL"""
        return self.web_view.url().toString()


class SplitViewSettingsWidget(QWidget):
    """Settings widget for Split View plugin"""

    def __init__(self, plugin_instance):
        super().__init__()
        self.plugin = plugin_instance
        self.init_ui()
    def init_ui(self):
        """Initialize settings UI"""
        layout = QVBoxLayout(self)

        # Title
        title = QLabel(tr("<h2>Split View Settings</h2>"))
        layout.addWidget(title)

        # Description
        desc = QLabel(
            tr("The Split View plugin allows you to keep a webpage visible "
            "while browsing in other tabs. It appears as a clean, borderless "
            "browser tab alongside your main tabs.")
        )
        desc.setWordWrap(True)
        layout.addWidget(desc)

        # Status
        status_group = QGroupBox(tr("Plugin Status"))
        status_layout = QVBoxLayout()

        status_info = QLabel(
            tr("<b>Status:</b> {value}", value='Enabled' if self.plugin.is_active() else 'Disabled')
        )
        status_layout.addWidget(status_info)

        if self.plugin.is_active():
            active_info = QLabel(
                tr("<b>Split View Visible:</b> {value}", value='Yes' if self.plugin.split_view_visible else 'No')
            )
            status_layout.addWidget(active_info)

            if self.plugin.split_view_widget:
                current_url = self.plugin.split_view_widget.get_current_url()
                url_info = QLabel(tr("<b>Current URL:</b> {current_url}", current_url=current_url))
                url_info.setWordWrap(True)
                status_layout.addWidget(url_info)
        status_group.setLayout(status_layout)
        layout.addWidget(status_group)

        # URL Management
        url_group = QGroupBox(tr("Change Split View URL"))
        url_layout = QVBoxLayout()

        url_layout.addWidget(QLabel(tr("Enter a new URL to load in the split view:")))

        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("https://example.com")

        # Load current URL if split view is active
        if self.plugin.split_view_widget:
            current_url = self.plugin.split_view_widget.get_current_url()
            self.url_input.setText(current_url)
        url_layout.addWidget(self.url_input)

        button_layout = QHBoxLayout()

        load_url_btn = QPushButton(QIcon("icons/link.svg"), "")
        load_url_btn.setToolTip(tr("Load URL"))
        load_url_btn.clicked.connect(self.load_url_in_split_view)
        button_layout.addWidget(load_url_btn)

        save_default_btn = QPushButton(QIcon("icons/ide_save.svg"), "")
        save_default_btn.setToolTip(tr("Save as Default"))
        save_default_btn.clicked.connect(self.save_as_default)
        button_layout.addWidget(save_default_btn)

        url_layout.addLayout(button_layout)

        url_group.setLayout(url_layout)
        layout.addWidget(url_group)

        # Usage instructions
        usage_group = QGroupBox(tr("How to Use"))
        usage_layout = QVBoxLayout()

        instructions = QLabel(
            tr("1. Click the split button in the right sidebar to toggle split view<br>"
            "2. The page will appear as a clean, borderless tab<br>"
            "3. Navigate normally in your other tabs<br>"
            "4. The split view stays visible and synchronized<br>"
            "5. Click the split button again to hide it")
        )
        instructions.setWordWrap(True)
        usage_layout.addWidget(instructions)

        usage_group.setLayout(usage_layout)
        layout.addWidget(usage_group)

        layout.addStretch()
    def load_url_in_split_view(self):
        """Load URL in split view"""
        url = self.url_input.text().strip()
        if not url:
            QMessageBox.warning(self, tr("No URL"), tr("Please enter a URL"))
            return
        if self.plugin.split_view_widget:
            self.plugin.split_view_widget.load_url(url)
            QMessageBox.information(self, tr("Success"), tr("Loading: {url}", url=url))
        else:
            QMessageBox.warning(self, tr("Split View Not Active"), 
                              tr("Please enable split view first by clicking the sidebar button"))
    def save_as_default(self):
        """Save current URL as default"""
        url = self.url_input.text().strip()
        if url:
            settings = QSettings("Tellectus", "SplitViewPlugin")
            settings.setValue("last_url", url)
            QMessageBox.information(
                self,
                tr("Success"),
                tr("Default URL saved: {url}", url=url)
            )


class SplitViewPlugin(PluginBase):
    """
    Split View Plugin - Allows keeping a fixed webpage visible while browsing.

    Features:
    - Fixed side panel with web view
    - Customizable URL
    - Toggle visibility with sidebar button
    - Persistent settings
    """

    def __init__(self):
        super().__init__()
        self.browser = None
        self.split_view_widget = None
        self.sidebar_action = None
        self.main_splitter = None
        self.split_view_visible = False
    def get_metadata(self) -> PluginMetadata:
        """Define plugin metadata"""
        return PluginMetadata(
            id="split_view",
            name="Split View",
            version="2.1.1",
            author="Tellectus Team",
            description=tr("Keep a webpage visible as a clean, borderless tab with full navigation integration. "
                       "Click the split view to control it with browser's back/forward buttons and URL bar."),
            min_browser_version="1.0.0",
            max_browser_version="999.0.0",
            dependencies=[],
            permissions=["toolbar", "ui_modification"]
        )
    def initialize(self, browser_instance) -> bool:
        """Initialize the plugin"""
        try:
            print("[SplitViewPlugin] Initializing...")
            self.browser = browser_instance

            # Create split view widget with browser instance
            self.split_view_widget = SplitViewWidget(self.browser)
            self.split_view_widget.setMinimumWidth(300)
            self.split_view_widget.setMaximumWidth(800)
            self.split_view_widget.hide()  # Hidden by default

            # Connect close signal from widget
            self.split_view_widget.close_requested.connect(self.hide_split_view)

            # Conectar "Abrir en nueva pestaña" al método del navegador principal
            self.split_view_widget.open_in_new_tab.connect(self._open_url_in_main_tab)

            # Find the main content splitter
            if hasattr(self.browser, 'centralWidget'):
                central = self.browser.centralWidget()
                if central:
                    # Find the splitter in the layout
                    for child in central.findChildren(QSplitter):
                        if child.orientation() == Qt.Horizontal:
                            self.main_splitter = child
                            break
                    if self.main_splitter:
                        # Insert split view widget into splitter
                        # Order: [sidebar, advanced_panel, tabs, split_view]
                        self.main_splitter.insertWidget(3, self.split_view_widget)
                        print("[SplitViewPlugin] Split view widget added to main splitter")
            # NO agregar botón al sidebar - se accede desde menú contextual de pestañas
            # El menú contextual se maneja en tabs.py

            # Connect to tab change events to lose focus when switching tabs
            if hasattr(self.browser, 'tab_manager') and hasattr(self.browser.tab_manager, 'tabs'):
                self.browser.tab_manager.tabs.currentChanged.connect(self._on_tab_changed)
                print("[SplitViewPlugin] Connected to tab change events")
            print("[SplitViewPlugin] Initialized successfully")
            return True
        except Exception as e:
            print(f"[SplitViewPlugin] Initialization error: {e}")
            import traceback
            traceback.print_exc()
            return False
    def _open_url_in_main_tab(self, url: str):
        """Abre la URL recibida en una nueva pestaña del navegador principal (fuera de Split View)."""
        if not url or not self.browser:
            return
        try:
            url = (url or "").strip()
            if not url:
                return
            # API real del navegador: tab_manager.add_new_tab(url)
            if hasattr(self.browser, "tab_manager") and hasattr(self.browser.tab_manager, "add_new_tab"):
                self.browser.tab_manager.add_new_tab(url)
                return
            if hasattr(self.browser, "open_new_tab"):
                self.browser.open_new_tab(url)
                return
            if hasattr(self.browser, "add_new_tab"):
                self.browser.add_new_tab(url)
                return
            print(tr("[SplitView] No se encontró método para abrir nueva pestaña. URL: {url}", url=url))
        except Exception as e:
            print(tr("[SplitView] Error al abrir en nueva pestaña: {e}", e=e))
    def shutdown(self) -> bool:
        """Shutdown the plugin"""
        try:
            print("[SplitViewPlugin] Shutting down...")

            # Desconectar del gestor de pestañas (si no, cada recarga suma otra conexión)
            tab_manager = getattr(self.browser, "tab_manager", None)
            if tab_manager is not None and hasattr(tab_manager, "tabs"):
                try:
                    tab_manager.tabs.currentChanged.disconnect(self._on_tab_changed)
                except (RuntimeError, TypeError):
                    pass
            # Destruir la vista: sacarla del splitter y liberar la página
            if self.split_view_widget:
                self.split_view_widget.hide()
                self.split_view_widget.setParent(None)
                self.split_view_widget.deleteLater()
                self.split_view_widget = None
            self.main_splitter = None
            self.browser = None
            self.split_view_visible = False

            print("[SplitViewPlugin] Shutdown complete")
            return True
        except Exception as e:
            print(f"[SplitViewPlugin] Shutdown error: {e}")
            return False
    def _on_tab_changed(self, index):
        """Called when user switches to a different tab"""
        print(f"[SplitViewPlugin] Tab changed to index {index}")

        # Force update URL bar with the new tab's URL
        if hasattr(self.browser, 'tab_manager') and hasattr(self.browser.tab_manager, 'tabs'):
            current_browser = self.browser.tab_manager.tabs.widget(index)
            if current_browser and hasattr(self.browser, 'url_bar'):
                self.browser.url_bar.setText(current_browser.url().toString())
                print(f"[SplitViewPlugin] Updated URL bar after tab change: {current_browser.url().toString()}")
    def get_settings_widget(self):
        """Return settings widget"""
        return SplitViewSettingsWidget(self)

    # ------------------------------------------------------------------
    # Asistente y control por voz
    # ------------------------------------------------------------------

    _NUMBERS = {"uno": 1, "una": 1, "primera": 1, "dos": 2, "segunda": 2, "tres": 3, "tercera": 3,
                "cuatro": 4, "cuarta": 4, "cinco": 5, "quinta": 5, "seis": 6, "sexta": 6,
                "siete": 7, "septima": 7, "ocho": 8, "octava": 8, "nueve": 9, "novena": 9,
                "diez": 10, "decima": 10}

    def get_assistant_tools(self):
        """«Pon la pestaña 2 al lado», «cierra la vista dividida»..."""
        if self.split_view_widget is None:
            return []
        side = r"(?:al lado|a un lado|a la derecha|en (?:la )?vista dividida|en paralelo)"
        return [{
            "tag": "split",
            "name": "Split View",
            "prompt": ("Split View plugin (a second web page beside the current one):\n"
                       "- <split>tab 2</split> shows tab 2 beside the current tab; <split>current</split> the current page.\n"
                       "- <split>url https://...</split> opens that address beside the current tab.\n"
                       "- <split>close</split> closes the side view; <split>show</split> shows it again."),
            "run": self._assistant_run,
            "direct_llm": False,
            "direct": [
                (rf"(?:pon|abre|muestra|coloca)(?:me)? (?:la )?(?:pestana|tab) (?:numero )?(\w+) {side}", "tab {}"),
                (rf"(?:pon|abre|muestra)(?:me)? la (\w+) pestana {side}", "tab {}"),
                (rf"(?:pon|abre|muestra|deja)(?:me)? (?:esta|la) (?:pagina|pestana|web)(?: actual)? {side}", "current"),
                (r"(?:cierra|quita|oculta) (?:la )?(?:vista dividida|vista lateral|pagina de al lado|"
                 r"pantalla dividida)", "close"),
                (r"(?:abre|muestra|activa) (?:la )?(?:vista dividida|vista lateral|pantalla dividida)", "show"),
            ],
        }]

    def _assistant_run(self, arg, done):
        verb, _, rest = (arg or "").strip().partition(" ")
        verb, rest = verb.lower(), rest.strip()
        tabs = getattr(getattr(self.browser, "tab_manager", None), "tabs", None)
        if verb == "close":
            self.hide_split_view()
            done(True, tr("Vista dividida cerrada."), "")
        elif verb == "show":
            self.show_split_view()
            done(True, tr("Vista dividida abierta."), "")
        elif verb in ("tab", "current"):
            if tabs is None:
                done(False, tr("No hay pestañas."), "")
                return
            if verb == "current":
                index = tabs.currentIndex()
            else:
                key = rest.lower()
                number = int(key) if key.isdigit() else self._NUMBERS.get(
                    key.replace("é", "e").replace("á", "a"), 0)
                index = number - 1
            if not 0 <= index < tabs.count():
                done(False, tr("No existe la pestaña {n}.", n=rest or "?"),
                     f"[Browser] There are {tabs.count()} tabs.")
                return
            self.open_tab_in_split_view(index)
            title = (tabs.tabText(index) or "").strip()[:60]
            done(True, tr("Mostrando «{title}» al lado.", title=title or index + 1), "")
        elif verb == "url" and rest:
            url = rest if "://" in rest else "https://" + rest
            self.split_view_widget.load_url(url)
            if not self.split_view_visible:
                self.show_split_view()
            done(True, tr("Abriendo {url} al lado.", url=url), "")
        else:
            done(False, tr("Orden no válida para la vista dividida: {arg}", arg=arg),
                 "[Browser] Unknown <split> command. Use tab N, current, url, close or show.")
    def open_tab_in_split_view(self, tab_index):
        """Open the specified tab URL in split view"""
        try:
            if not hasattr(self.browser, 'tab_manager'):
                return
            # Get the tab widget
            tab_widget = self.browser.tab_manager.tabs.widget(tab_index)
            if not tab_widget:
                return
            # Get the URL from the tab
            url = tab_widget.url().toString()

            # Load in split view
            if self.split_view_widget:
                self.split_view_widget.load_url(url)
            # Show split view if hidden
            if not self.split_view_visible:
                self.show_split_view()
            print(f"[SplitViewPlugin] Opened tab {tab_index} in split view: {url}")
        except Exception as e:
            print(f"[SplitViewPlugin] Error opening tab in split view: {e}")
            import traceback
            traceback.print_exc()
    def show_split_view(self):
        """Show split view"""
        try:
            if not self.split_view_widget:
                return
            # Show split view
            self.split_view_widget.restore_page()
            self.split_view_widget.show()
            self.split_view_visible = True

            # Adjust splitter sizes
            if self.main_splitter:
                total_width = self.main_splitter.width()
                split_view_width = 450  # Default width (slightly wider for better usability)

                sizes = self.main_splitter.sizes()
                if len(sizes) >= 4:
                    # Index 0: Sidebar (preserved)
                    # Index 1: Advanced Panel (preserved)
                    # Index 2: Tabs (Main Content)
                    # Index 3: Split View

                    # Calculate available space for content (excluding sidebar/advanced)
                    sidebar_width = sizes[0] + sizes[1]
                    available_width = total_width - sidebar_width

                    sizes[2] = available_width - split_view_width
                    sizes[3] = split_view_width

                    self.main_splitter.setSizes(sizes)
            print("[SplitViewPlugin] Split view shown")
        except Exception as e:
            print(f"[SplitViewPlugin] Error showing split view: {e}")
            import traceback
            traceback.print_exc()
    def hide_split_view(self):
        """Hide split view"""
        try:
            if not self.split_view_widget:
                return
            # Hide split view (y descargar la página para que no siga sonando)
            self.split_view_widget.hide()
            self.split_view_widget.suspend_page()
            self.split_view_visible = False

            # Adjust splitter sizes
            if self.main_splitter:
                sizes = self.main_splitter.sizes()
                if len(sizes) >= 4:
                    # Give split view space back to tabs
                    sizes[2] = sizes[2] + sizes[3]
                    sizes[3] = 0
                    self.main_splitter.setSizes(sizes)
            print("[SplitViewPlugin] Split view hidden")
        except Exception as e:
            print(f"[SplitViewPlugin] Error hiding split view: {e}")
            import traceback
            traceback.print_exc()
    def toggle_split_view(self):
        """Toggle split view visibility"""
        if self.split_view_visible:
            self.hide_split_view()
        else:
            self.show_split_view()
    def on_browser_startup(self):
        """Called when browser starts"""
        print("[SplitViewPlugin] Browser startup detected")
    def on_browser_shutdown(self):
        """Called when browser shuts down"""
        print("[SplitViewPlugin] Browser shutdown detected")
        # Save state
        if self.split_view_widget:
            settings = QSettings("Tellectus", "SplitViewPlugin")
            settings.setValue("last_visible", self.split_view_visible)


# ============================================================================
# Plugin Module Interface - Required by UnifiedPluginManager
# ============================================================================

_plugin_instance = None


def initialize_plugin():
    """
    Initialize the plugin - required by UnifiedPluginManager.
    Creates and returns a plugin instance.
    """
    global _plugin_instance
    try:
        print("[split_view] initialize_plugin() called")
        _plugin_instance = SplitViewPlugin()
        print("[split_view] Plugin instance created successfully")
        return True
    except Exception as e:
        print(f"[split_view] Error creating plugin instance: {e}")
        import traceback
        traceback.print_exc()
        return False


def get_plugin_instance():
    """Get the plugin instance"""
    return _plugin_instance


def shutdown_plugin():
    """Shutdown the plugin"""
    global _plugin_instance
    if _plugin_instance:
        _plugin_instance.shutdown()
        _plugin_instance = None
    return True


# El gestor de plugins de versiones anteriores busca `shutdown` en el módulo
shutdown = shutdown_plugin
