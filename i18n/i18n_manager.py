"""
i18n Manager - Multi-language Support System

Provides centralized text management for the MooaToon Launcher application.
Supports multiple languages via JSON files.
"""
import json
import logging
from pathlib import Path
from typing import Dict, Optional

class I18nManager:
    """Manages internationalization for the application"""

    SUPPORTED_LANGUAGES = {
        'ko': '한국어',
        'en': 'English',
        'ja': '日本語',
        'zh_CN': '简体中文'
    }

    def __init__(self, language: str = 'ko'):
        """
        Initialize the i18n manager

        Args:
            language: Language code (ko, en, ja, zh_CN)
        """
        self.current_language = language
        self.translations: Dict[str, str] = {}
        self.i18n_dir = Path(__file__).parent

        # Load translations
        self._load_translations()

    def _load_translations(self):
        """Load translation file for current language"""
        translation_file = self.i18n_dir / f"{self.current_language}.json"

        if not translation_file.exists():
            logging.warning(f"Translation file not found: {translation_file}")
            # Fallback to Korean
            if self.current_language != 'ko':
                translation_file = self.i18n_dir / "ko.json"
                if not translation_file.exists():
                    logging.error("Korean fallback translation file not found!")
                    self.translations = {}
                    return

        try:
            with open(translation_file, 'r', encoding='utf-8') as f:
                self.translations = json.load(f)
            logging.info(f"Loaded translations: {translation_file}")
        except Exception as e:
            logging.error(f"Failed to load translations from {translation_file}: {e}")
            self.translations = {}

    def get(self, key: str, **kwargs) -> str:
        """
        Get translated text for the given key

        Args:
            key: Translation key (e.g., 'main.title')
            **kwargs: Format arguments for the text

        Returns:
            Translated text, or the key itself if not found
        """
        text = self.translations.get(key, key)

        # Format with provided arguments
        if kwargs:
            try:
                text = text.format(**kwargs)
            except KeyError as e:
                logging.warning(f"Missing format argument for key '{key}': {e}")

        return text

    def set_language(self, language: str):
        """
        Change the current language

        Args:
            language: Language code (ko, en, ja, zh_CN)
        """
        if language not in self.SUPPORTED_LANGUAGES:
            logging.warning(f"Unsupported language: {language}, defaulting to Korean")
            language = 'ko'

        self.current_language = language
        self._load_translations()
        logging.info(f"Language changed to: {self.SUPPORTED_LANGUAGES[language]}")

    def get_current_language(self) -> str:
        """Get current language code"""
        return self.current_language

    def get_language_name(self, language: Optional[str] = None) -> str:
        """
        Get language display name

        Args:
            language: Language code (if None, uses current language)

        Returns:
            Language display name
        """
        lang = language if language else self.current_language
        return self.SUPPORTED_LANGUAGES.get(lang, lang)

    @classmethod
    def get_supported_languages(cls) -> Dict[str, str]:
        """Get dictionary of supported languages"""
        return cls.SUPPORTED_LANGUAGES.copy()


# Global i18n instance
_i18n_instance: Optional[I18nManager] = None


def init_i18n(language: str = 'ko') -> I18nManager:
    """
    Initialize global i18n instance

    Args:
        language: Initial language code

    Returns:
        I18nManager instance
    """
    global _i18n_instance
    _i18n_instance = I18nManager(language)
    return _i18n_instance


def get_i18n() -> I18nManager:
    """
    Get global i18n instance

    Returns:
        I18nManager instance

    Raises:
        RuntimeError: If i18n not initialized
    """
    global _i18n_instance
    if _i18n_instance is None:
        # Auto-initialize with default language
        _i18n_instance = I18nManager()
    return _i18n_instance


def tr(key: str, **kwargs) -> str:
    """
    Shorthand function for translation

    Args:
        key: Translation key
        **kwargs: Format arguments

    Returns:
        Translated text
    """
    return get_i18n().get(key, **kwargs)
