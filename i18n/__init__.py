"""
i18n Package - Multi-language Support

Exports:
    - I18nManager: Main i18n management class
    - init_i18n: Initialize global i18n instance
    - get_i18n: Get global i18n instance
    - tr: Shorthand translation function
"""

from .i18n_manager import I18nManager, init_i18n, get_i18n, tr

__all__ = ['I18nManager', 'init_i18n', 'get_i18n', 'tr']
