import sys
from pathlib import Path

from vocab import settings


def read_list(path: Path) -> list[str]:
    if not path.exists():
        raise ValueError(f"Нет файла {path}")
    words: list[str] = []
    seen: set[str] = set()
    for line, text in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        word = text.strip()
        if word == "":
            continue
        if not (word.isascii() and word.isalpha() and word.islower()):
            raise ValueError(f"{path.name}, строка {line}: «{word}» — не только буквы a–z")
        if word in seen:
            raise ValueError(f"{path.name}, строка {line}: «{word}» повторяется")
        seen.add(word)
        words.append(word)
    if not words:
        raise ValueError(f"Файл {path} пустой")
    return words


def load_word_lists() -> tuple[list[str], list[str]]:
    words = read_list(settings.WORDS_FILE)
    pseudowords = read_list(settings.PSEUDO_FILE)
    if len(words) != settings.VOCAB_SIZE:
        raise ValueError(f"В {settings.WORDS_FILE.name} {len(words)} слов, нужно {settings.VOCAB_SIZE}")
    if len(pseudowords) < settings.FULL_PSEUDO:
        raise ValueError(f"Псевдослов {len(pseudowords)}, для теста нужно хотя бы {settings.FULL_PSEUDO}")
    common = set(words) & set(pseudowords)
    if common:
        raise ValueError(f"Псевдослова есть среди настоящих: {', '.join(sorted(common))}")
    return words, pseudowords


def load_or_exit() -> tuple[list[str], list[str]]:
    try:
        return load_word_lists()
    except ValueError as error:
        sys.exit(f"Ошибка в данных: {error}")
