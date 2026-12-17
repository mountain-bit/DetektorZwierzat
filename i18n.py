import json
import os


class I18n:
    """Simple JSON-based localization manager with auto-discovery of locale files."""

    def __init__(self, locales_dir=None, default_lang="pl", fallback_lang="en", settings_file="app_settings.json"):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        self.locales_dir = locales_dir or os.path.join(base_dir, "locales")
        self.settings_path = os.path.join(base_dir, settings_file)
        self.fallback_lang = fallback_lang
        self.translations = {}
        self.languages = {}  # {code: display_name}
        self._listeners = []

        self.load_locales()

        saved_lang = self._load_saved_language()
        if saved_lang in self.translations:
            self.current_lang = saved_lang
        elif default_lang in self.translations:
            self.current_lang = default_lang
        elif self.translations:
            self.current_lang = next(iter(self.translations))
        else:
            self.current_lang = default_lang

    def load_locales(self):
        """Loads all *.json files from the locales directory."""
        self.translations.clear()
        self.languages.clear()

        if not os.path.isdir(self.locales_dir):
            return

        for filename in sorted(os.listdir(self.locales_dir)):
            if not filename.endswith(".json"):
                continue
            code = os.path.splitext(filename)[0]
            path = os.path.join(self.locales_dir, filename)
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if not isinstance(data, dict):
                    continue
                meta = data.get("_meta", {})
                display_name = meta.get("name", code.upper()) if isinstance(meta, dict) else code.upper()
                self.translations[code] = data
                self.languages[code] = display_name
            except Exception as e:
                print(f"Failed to load locale '{filename}': {e}")

    def _load_saved_language(self):
        try:
            if os.path.exists(self.settings_path):
                with open(self.settings_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                return data.get("language")
        except Exception:
            pass
        return None

    def _save_language(self, lang_code):
        try:
            data = {}
            if os.path.exists(self.settings_path):
                with open(self.settings_path, "r", encoding="utf-8") as f:
                    existing = json.load(f)
                    if isinstance(existing, dict):
                        data = existing
            data["language"] = lang_code
            with open(self.settings_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def get_available_languages(self):
        """Returns a list of (code, display_name) tuples."""
        return list(self.languages.items())

    def get_language(self):
        return self.current_lang

    def get_language_name(self, code=None):
        code = code or self.current_lang
        return self.languages.get(code, code.upper())

    def set_language(self, lang_code):
        if lang_code not in self.translations or lang_code == self.current_lang:
            return False
        self.current_lang = lang_code
        self._save_language(lang_code)
        for callback in list(self._listeners):
            try:
                callback()
            except Exception as e:
                print(f"Error in language change listener: {e}")
        return True

    def subscribe(self, callback):
        if callback not in self._listeners:
            self._listeners.append(callback)

    def unsubscribe(self, callback):
        if callback in self._listeners:
            self._listeners.remove(callback)

    def t(self, key, **kwargs):
        """Translates a key with optional format placeholders."""
        value = self.translations.get(self.current_lang, {}).get(key)
        if value is None:
            value = self.translations.get(self.fallback_lang, {}).get(key)
        if value is None:
            value = key
        if kwargs and isinstance(value, str):
            try:
                return value.format(**kwargs)
            except (KeyError, ValueError):
                return value
        return value


i18n = I18n()
t = i18n.t
