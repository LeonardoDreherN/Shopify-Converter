import json
import os

from deep_translator import GoogleTranslator

CACHE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache", "translations_cache.json")


def _carregar_cache():
    if os.path.exists(CACHE_PATH):
        try:
            with open(CACHE_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def _salvar_cache():
    os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
    with open(CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(_cache, f, ensure_ascii=False, indent=2)


_cache = _carregar_cache()


def traduzir(texto):

    if texto is None:
        return ""

    texto = str(texto).strip()

    if texto == "":
        return ""

    if texto in _cache:
        return _cache[texto]

    try:
        traduzido = GoogleTranslator(
            source='pt',
            target='en'
        ).translate(texto)

    except Exception as e:
        print(f"Erro ao traduzir: {e}")
        return texto

    _cache[texto] = traduzido
    _salvar_cache()

    return traduzido
