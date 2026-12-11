#!/usr/bin/env python3
"""
Split View Plugin for Katphi Browser
Advanced split view functionality with context menu integration
"""

from split_view_i18n import tr
__version__ = "2.1.2"
__author__ = "Katphi Team"
__description__ = tr("Vista dividida que permite mantener una página web visible mientras navegas en otras pestañas")

# Export main plugin components
from .plugin import (
    SplitViewPlugin,
    initialize_plugin,
    get_plugin_instance,
    shutdown_plugin
)

__all__ = [
    'SplitViewPlugin',
    'initialize_plugin',
    'get_plugin_instance',
    'shutdown_plugin'
]
