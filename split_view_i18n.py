"""
Textos del plugin split_view en el idioma del navegador (español / inglés).

Los módulos del plugin importan ``from split_view_i18n import tr``. Con un
navegador con i18n (3.6.2+) se registra este catálogo y tr() traduce; con un
navegador anterior tr() devuelve el texto en español tal cual.
Catálogo generado: EN = español -> inglés, ES = inglés -> español.
"""

EN = {
    'Abrir enlace en nueva pestaña': 'Open link in a new tab',
    'Abrir página actual en nueva pestaña': 'Open current page in a new tab',
    'Adelante': 'Forward',
    'Atrás': 'Back',
    'Recargar': 'Reload',
    'Vista dividida que permite mantener una página web visible mientras navegas en otras pestañas': 'Split view that keeps a web page visible while you browse in other tabs',
    '[SplitView] Error al abrir en nueva pestaña: {e}': '[SplitView] Error opening in a new tab: {e}',
    '[SplitView] No se encontró método para abrir nueva pestaña. URL: {url}': '[SplitView] No method found to open a new tab. URL: {url}',
}

ES = {
    '1. Click the split button in the right sidebar to toggle split view<br>2. The page will appear as a clean, borderless tab<br>3. Navigate normally in your other tabs<br>4. The split view stays visible and synchronized<br>5. Click the split button again to hide it': '1. Pulsa el botón de vista dividida en la barra lateral derecha para mostrarla u ocultarla<br>2. La página aparece como una pestaña limpia, sin bordes<br>3. Navega con normalidad en tus otras pestañas<br>4. La vista dividida sigue visible y sincronizada<br>5. Pulsa de nuevo el botón para ocultarla',
    '<b>Current URL:</b> {current_url}': '<b>URL actual:</b> {current_url}',
    '<b>Split View Visible:</b> {value}': '<b>Vista dividida visible:</b> {value}',
    '<b>Status:</b> {value}': '<b>Estado:</b> {value}',
    '<h2>Split View Settings</h2>': '<h2>Ajustes de la vista dividida</h2>',
    'Back': 'Atrás',
    'Change Split View URL': 'Cambiar la URL de la vista dividida',
    'Close Split View': 'Cerrar vista dividida',
    'Default URL saved: {url}': 'URL predeterminada guardada: {url}',
    'Enter URL...': 'Escribe una URL...',
    'Enter a new URL to load in the split view:': 'Escribe una URL nueva para cargarla en la vista dividida:',
    'Forward': 'Adelante',
    'How to Use': 'Cómo se usa',
    "Keep a webpage visible as a clean, borderless tab with full navigation integration. Click the split view to control it with browser's back/forward buttons and URL bar.": 'Mantén una página web visible como una pestaña limpia, sin bordes y totalmente integrada. Pulsa en la vista dividida para controlarla con los botones atrás/adelante y la barra de URL del navegador.',
    'Load URL': 'Cargar URL',
    'Loading: {url}': 'Cargando: {url}',
    'No URL': 'Sin URL',
    'Please enable split view first by clicking the sidebar button': 'Activa primero la vista dividida con el botón de la barra lateral',
    'Please enter a URL': 'Escribe una URL',
    'Plugin Status': 'Estado del plugin',
    'Reload': 'Recargar',
    'Save as Default': 'Guardar como predeterminada',
    'Split View Not Active': 'La vista dividida no está activa',
    'Success': 'Hecho',
    'The Split View plugin allows you to keep a webpage visible while browsing in other tabs. It appears as a clean, borderless browser tab alongside your main tabs.': 'El plugin Split View mantiene una página web visible mientras navegas en otras pestañas. Aparece como una pestaña limpia, sin bordes, junto a tus pestañas principales.',
}

try:
    from i18n import register_catalog as _register, tr  # noqa: F401
except ImportError:  # navegador sin i18n
    def tr(text, **kw):
        if not kw:
            return text
        try:
            return text.format(**kw)
        except (KeyError, IndexError, ValueError):
            return text
else:
    _register(EN, "en")
    _register(ES, "es")
