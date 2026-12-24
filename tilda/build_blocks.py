"""Режет статические страницы Fulfil.pro на отдельные Vibe-блоки Тильды.

На выходе:
  out/_head.html            — общий код для «Настройки сайта → Ещё → HTML-код для HEAD»
  out/<страница>/NN-slug.html — по одному файлу на блок, в порядке вставки
  out/<страница>/_preview.html — сборка блоков обратно в страницу для проверки
  out/_upload/              — картинки, которые нужно загрузить в Тильду
  out/MANIFEST.md           — что куда вставлять и что заменить

Запуск:  python tilda/build_blocks.py
"""

from __future__ import annotations

import argparse
import base64
import functools
import hashlib
import io
import json
import sys
from html import unescape as html_unescape
from html.parser import HTMLParser
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
TILDA = ROOT / "tilda"
OUT = TILDA / "out"
ASSETS = ROOT / "assets"

WRAP = ".fx-block"

PAGES = {
    "index": "Главная",
    "wildberries": "Фулфилмент для Wildberries",
    "ozon": "Фулфилмент для Ozon",
    "yandex-market": "Фулфилмент для Яндекс Маркета",
    "avito": "Фулфилмент для Авито",
    "fbs": "Фулфилмент по модели FBS",
    "fbo": "Фулфилмент по модели FBO",
    "upakovka": "Упаковка товаров для маркетплейсов",
    "tarify": "Тарифы",
    "privacy-policy": "Политика конфиденциальности",
    "contacts": "Контакты",
    "about": "О компании",
    "terms": "Условия использования",
    "dostavka": "Доставка товаров на маркетплейсы",
    "dostavka-wb": "Доставка до склада Wildberries",
    "pereupakovka": "Переупаковка товаров",
    "palletnoe": "Паллетное хранение на складе",
    "otvetstvennoe-hranenie": "Ответственное хранение товаров",
    "dostavka-ozon": "Доставка до склада Ozon",
    "dbs": "Фулфилмент по модели DBS",
    "vakansii": "Вакансии",
    "otzyvy": "Отзывы",
    "kopaking": "Копакинг для маркетплейсов",
    "markirovka": "Маркировка товаров для маркетплейсов",
    "kross-doking": "Кросс-докинг для маркетплейсов",
    "uslugi-3pl": "Услуги 3PL оператора",
    "pechat-etiketok": "Печать этикеток для маркетплейсов",
    "lamoda": "Фулфилмент для Lamoda",
    "blog": "Блог",
    "blog-article": "Статья блога (шаблон)",
    "egor-eremeycev": "Эксперт — Егор Еремейцев",
}

# Адреса страниц в Тильде — подставляются вместо ссылок на .html файлы.
PAGE_URLS = {
    "index.html": "/",
    "wildberries.html": "/fulfilment-dlya-wildberries/",
    "ozon.html": "/fulfilment-dlya-ozon/",
    "yandex-market.html": "/fulfilment-dlya-yandeks-marketa/",
    "avito.html": "/fulfilment-dlya-avito/",
    "fbs.html": "/fulfilment-po-modeli-fbs/",
    "fbo.html": "/fulfilment-po-modeli-fbo/",
    "upakovka.html": "/upakovka-tovarov-dlya-marketplejsov/",
    "tarify.html": "/tarify/",
    "privacy-policy.html": "/privacy-policy/",
    "about.html": "/about/",
    "contacts.html": "/contacts/",
    "terms.html": "/terms/",
    "dostavka.html": "/dostavka-tovarov-na-marketplejsy/",
    "dostavka-wb.html": "/dostavka-do-sklada-wildberries/",
    "pereupakovka.html": "/pereupakovka-tovarov/",
    "palletnoe.html": "/palletnoe-khranenie-na-sklade/",
    "otvetstvennoe-hranenie.html": "/otvetstvennoe-khranenie-tovarov-na-sklade/",
    "dostavka-ozon.html": "/dostavka-do-sklada-ozon/",
    "dbs.html": "/fulfilment-po-modeli-dbs/",
    "vakansii.html": "/vakansii/",
    "otzyvy.html": "/otzyvy/",
    "kopaking.html": "/kopaking-dlya-marketplejsov/",
    "markirovka.html": "/markirovka-tovarov-dlya-marketplejsov/",
    "kross-doking.html": "/kross-doking-dlya-marketplejsov/",
    "uslugi-3pl.html": "/uslugi-3pl-operatora/",
    "pechat-etiketok.html": "/pechat-etiketok-dlya-marketplejsov/",
    "lamoda.html": "/fulfilment-dlya-lamoda/",
    "blog.html": "/blog/",
    "blog-article.html": "/blog/fbs-wildberries/",
    "egor-eremeycev.html": "/about/egor-eremeycev/",
}

# 3.4 — порог появления кнопки «Наверх», px. Уезжает в data-атрибут блока шапки.
BACK_TO_TOP = {
    "index": 600,
    "wildberries": 400,
    "ozon": 600,
    "yandex-market": 600,
    "avito": 600,
    "fbs": 600,
    "fbo": 400,
    "upakovka": 600,
    "tarify": 600,
    "privacy-policy": 600,
    "contacts": 600,
    "about": 600,
    "terms": 600,
    "dostavka": 600,
    "dostavka-wb": 600,
    "pereupakovka": 600,
    "palletnoe": 600,
    "otvetstvennoe-hranenie": 600,
    "dostavka-ozon": 600,
    "dbs": 600,
    "vakansii": 600,
    "otzyvy": 600,
    "kopaking": 600,
    "markirovka": 600,
    "kross-doking": 600,
    "uslugi-3pl": 600,
    "pechat-etiketok": 600,
    "lamoda": 600,
    "blog": 600,
    "blog-article": 600,
    "egor-eremeycev": 600,
}

# Блоки, которые в Тильде собираются, но остаются скрытыми: контент ещё не
# согласован. Пометка уходит в шапку блока и в манифест, чтобы при переносе
# было видно, что блок нужно скрыть, а не пропустить.
HIDDEN_BLOCKS = {
    ("yandex-market", "trust"): "отзывы не согласованы с заказчиком",
    ("avito", "trust"): "отзывы не согласованы с заказчиком",
    ("avito", "team"): "вместо фотографий сотрудников заглушки",
    ("fbo", "cases"): "кейсы не про FBO — выводятся по решению заказчика (ТЗ, блок 10)",
    ("fbo", "trust"): "отзывы не согласованы с заказчиком",
    ("fbo", "team"): "вместо фотографий сотрудников заглушки",
    ("upakovka", "works"): "вместо фотографий работ заглушки — фото предоставляет клиент",
    ("tarify", "trust"): "отзывы не согласованы с заказчиком",
    ("dostavka", "cases"): "кейсов по доставке пока нет",
    ("dostavka", "trust"): "отзывы не согласованы с заказчиком",
    ("dostavka", "team"): "вместо фотографий сотрудников заглушки",
    ("dostavka-wb", "cases"): "кейсов по доставке пока нет",
    ("dostavka-wb", "trust"): "отзывы не согласованы с заказчиком",
    ("dostavka-wb", "team"): "вместо фотографий сотрудников заглушки",
    ("pereupakovka", "cases"): "кейсы-заглушки, реальных пока нет",
    ("pereupakovka", "trust"): "отзывы не согласованы с заказчиком",
    ("pereupakovka", "team"): "вместо фотографий сотрудников заглушки",
    ("palletnoe", "cases"): "кейсы-заглушки, реальных пока нет",
    ("palletnoe", "trust"): "отзывы не согласованы с заказчиком",
    ("palletnoe", "team"): "вместо фотографий сотрудников заглушки",
    ("otvetstvennoe-hranenie", "cases"): "кейсы-заглушки, реальных пока нет",
    ("otvetstvennoe-hranenie", "trust"): "отзывы не согласованы с заказчиком",
    ("otvetstvennoe-hranenie", "team"): "вместо фотографий сотрудников заглушки",
    ("dostavka-ozon", "cases"): "кейсов по доставке пока нет",
    ("dostavka-ozon", "trust"): "отзывы не согласованы с заказчиком",
    ("dostavka-ozon", "team"): "вместо фотографий сотрудников заглушки",
    ("dbs", "cases"): "кейсы-заглушки, реальных пока нет",
    ("dbs", "trust"): "отзывы не согласованы с заказчиком",
    ("dbs", "team"): "вместо фотографий сотрудников заглушки",
    ("otzyvy", "letters"): "сканы благодарственных писем еще не переданы",
    ("kopaking", "trust"): "отзывы не согласованы с заказчиком",
    ("kopaking", "team"): "вместо фотографий сотрудников заглушки",
    ("markirovka", "cases"): "кейсы-заглушки, реальных пока нет",
    ("markirovka", "trust"): "отзывы не согласованы с заказчиком",
    ("markirovka", "team"): "вместо фотографий сотрудников заглушки",
    ("kross-doking", "cases"): "кейсы-заглушки, реальных пока нет",
    ("kross-doking", "trust"): "отзывы не согласованы с заказчиком",
    ("kross-doking", "team"): "вместо фотографий сотрудников заглушки",
    ("uslugi-3pl", "cases"): "кейсы-заглушки, реальных пока нет",
    ("uslugi-3pl", "trust"): "отзывы не согласованы с заказчиком",
    ("uslugi-3pl", "team"): "вместо фотографий сотрудников заглушки",
    ("pechat-etiketok", "cases"): "кейсы-заглушки, реальных пока нет",
    ("pechat-etiketok", "trust"): "отзывы не согласованы с заказчиком",
    ("pechat-etiketok", "team"): "вместо фотографий сотрудников заглушки",
    ("lamoda", "cases"): "кейсы-заглушки, реальных пока нет",
    ("lamoda", "trust"): "отзывы не согласованы с заказчиком",
    ("lamoda", "team"): "вместо фотографий сотрудников заглушки",
}

# Для этой страницы ТЗ требует FAQPage именно в HEAD. Сборщик не дублирует
# разметку в блоке FAQ, а кладёт готовый код в _faq-jsonld.html для настроек страницы.
FAQ_JSONLD_HEAD_PAGES = {"upakovka"}

# 3.3 — адрес прайса. Если очистить, в блоках останется метка [[PRICE_PDF]].
# Ссылка на Google Drive работает только при открытом доступе «всем, у кого есть
# ссылка»: иначе посетитель попадает на страницу входа Google вместо загрузки.
PRICE_URL = "https://drive.google.com/uc?export=download&id=1Doz-Co2V56QAH8noWO5zawxSYTFtIpzA"
PRICE_FILE = "assets/docs/Fulfil_pro_Прайс_на_услуги_2026_финальный.pdf"

# Классы, которые навешивает JS, — при сопоставлении правил их игнорируем.
STATE_CLASSES = {
    "is-active", "is-open", "is-visible", "is-passed", "is-done",
    "is-hidden", "selected", "fx-block", "fx-toast", "fx-back-to-top",
    "article-layout--no-toc",
}

# Эти элементы живут в <body>, а не внутри блока: рантайм создаёт их сам,
# поэтому их стили не скоупим.
UNSCOPED_PREFIXES = (".toast", ".back-to-top", ".fx-")

# Векторные логотипы встраиваем прямо в блок — они лёгкие и не требуют загрузки.
SVG_INLINE_LIMIT = 20_000
# Растр в блок не встраиваем: base64 раздувает код блока и мешает кешированию.
# Исключение — логотип в шапке, чтобы блок шапки был самодостаточным.
INLINE_RASTER = {"fulfil-logo.png"}

# Эти файлы нужны именно как fallback для браузеров без WebP, поэтому их нельзя
# автоматически перекодировать обратно в WebP при подготовке загрузок.
PRESERVE_UPLOAD_FORMAT = {
    "gallery-02-packaging.jpg",
    "egor-eremeycev.jpg",
    "blog-3pl-operator.jpg",
    "blog-barkod-wildberries.jpg",
    "blog-chto-takoe-fulfilment.jpg",
    "blog-fbo-i-fbs.jpg",
    "blog-fbs-wildberries.jpg",
    "blog-kgt-na-marketpleysah.jpg",
    "blog-klastery-ozon.jpg",
    "blog-komissii-ozon.jpg",
    "blog-logistika-wildberries.jpg",
    "blog-sklady-wildberries.jpg",
}

# Точечное качество webp для конкретных фото — по умолчанию 78 (см. encode_webp).
# Ниже — фото первого экрана главной: заметно тяжелее среднего блока, поэтому
# сжаты плотнее среднего; на глаз разница при таком отображении не видна.
PHOTO_QUALITY = {
    "hero-00-warehouse.webp": 72,
    "hero-00-warehouse-mobile.webp": 66,
    "warehouse-scale-c.png": 68,
}
DEFAULT_QUALITY = 78

# Если картинки лежат на своём хостинге (Тильда, CDN, GitHub Pages), передайте
# базовый адрес: `python tilda/build_blocks.py --assets-base https://.../assets/`.
# Тогда вместо меток [[UPLOAD:…]] в блоки подставятся готовые ссылки.
ASSETS_BASE = ""

# Если Vibe-блок изолирован (например, рендерится в iframe), общий код из HEAD
# до него не долетает. Тогда собираем каждый блок со своей копией базы:
# `python tilda/build_blocks.py --standalone`.
STANDALONE = False

# Компромисс между двумя крайностями: стили лежат в блоке, поэтому редактор Тильды
# показывает его как надо, а рантайм и шрифты подключаются один раз из HEAD.
# Скрипт весит вдвое больше стилей и для вида в админке не нужен.
# `python tilda/build_blocks.py --styles-in-blocks`
STYLES_IN_BLOCKS = False


# ----------------------------------------------------------------- CSS parser

@dataclass
class Rule:
    index: int
    selectors: list[str]
    body: str
    media: str = ""

    def render(self, scoped: bool = True, wrap: str = WRAP) -> str:
        selector = ", ".join(scope_selector(s, wrap) if scoped else s for s in self.selectors)
        return f"{selector}{{{self.body}}}"


@dataclass
class Raw:
    index: int
    text: str
    media: str = ""


def strip_comments(text: str) -> str:
    return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


def split_top_level(text: str, separator: str = ",") -> list[str]:
    parts, depth, current = [], 0, []
    for char in text:
        if char in "([":
            depth += 1
        elif char in ")]":
            depth -= 1
        if char == separator and depth == 0:
            parts.append("".join(current))
            current = []
        else:
            current.append(char)
    parts.append("".join(current))
    return [p.strip() for p in parts if p.strip()]


def read_block(text: str, start: int) -> tuple[str, int]:
    """Читает содержимое { … } начиная с позиции открывающей скобки."""
    depth, i = 0, start
    while i < len(text):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1:i], i + 1
        i += 1
    raise ValueError("Незакрытая фигурная скобка в CSS")


def parse_css(text: str, media: str = "", counter: list[int] | None = None) -> list:
    counter = counter if counter is not None else [0]
    nodes: list = []
    i = 0
    while i < len(text):
        if text[i].isspace():
            i += 1
            continue
        brace = text.find("{", i)
        semicolon = text.find(";", i)
        if brace == -1 and semicolon == -1:
            break
        if brace == -1 or (semicolon != -1 and semicolon < brace):
            statement = text[i:semicolon + 1].strip()
            if statement:
                counter[0] += 1
                nodes.append(Raw(counter[0], statement, media))
            i = semicolon + 1
            continue

        prelude = text[i:brace].strip()
        body, i = read_block(text, brace)

        if prelude.startswith("@media") or prelude.startswith("@supports"):
            nested = media + " and " + prelude if media else prelude
            nodes.extend(parse_css(body, nested, counter))
        elif prelude.startswith("@"):
            counter[0] += 1
            nodes.append(Raw(counter[0], f"{prelude}{{{body}}}", media))
        else:
            counter[0] += 1
            nodes.append(Rule(counter[0], split_top_level(prelude), body.strip(), media))
    return nodes


# ---------------------------------------------------------------- CSS scoping

def scope_selector(selector: str, wrap: str = WRAP) -> str:
    s = selector.strip()
    if not s:
        return s
    if s.startswith(UNSCOPED_PREFIXES):
        return s
    if s == "*":
        return f"{wrap}, {wrap} *"
    if s.startswith("*"):
        return f"{wrap} {s}"
    if s == ":root" or s == "html" or s == "body":
        return wrap
    for prefix in (":root", "html", "body"):
        if s.startswith(prefix + " "):
            return f"{wrap} {s[len(prefix) + 1:]}"
        if s.startswith(prefix + ":") or s.startswith(prefix + "."):
            return wrap + s[len(prefix):]
    return f"{wrap} {s}"


def selector_tokens(selector: str) -> tuple[set[str], set[str]]:
    classes = set(re.findall(r"\.([A-Za-z_][\w-]*)", selector)) - STATE_CLASSES
    ids = set(re.findall(r"#([A-Za-z_][\w-]*)", selector))
    return classes, ids


def render_nodes(nodes: list, scoped: bool = True, wrap: str = WRAP) -> str:
    """Собирает CSS обратно, группируя соседние правила по медиазапросу."""
    chunks: list[str] = []
    current_media = None
    buffer: list[str] = []

    def flush() -> None:
        if not buffer:
            return
        if current_media:
            chunks.append(f"{current_media}{{{''.join(buffer)}}}")
        else:
            chunks.append("".join(buffer))
        buffer.clear()

    for node in nodes:
        if node.media != current_media:
            flush()
            current_media = node.media
        buffer.append(node.render(scoped, wrap) if isinstance(node, Rule) else node.text)
    flush()
    return "".join(chunks)


def drop_subgrid(css: str) -> str:
    """Убирает зависимость карточек от строк родительской сетки.

    В вёрстке карточки объявлены как `grid-row: span N` + `grid-template-rows: subgrid`:
    так их внутренние части выравниваются между колонками. Но эта связь рвётся, если
    между сеткой и карточкой появляется лишний элемент, — а редактор Тильды оборачивает
    элементы, чтобы сделать их редактируемыми, и секции в админке схлопываются.

    Переводим карточки в обычные элементы сетки: колонки и рамки на месте, соседи по
    ряду по-прежнему тянутся до общей высоты. Ровно так эта же вёрстка уже работает
    на мобильных — там `subgrid` отключён в медиазапросах.
    """
    css = re.sub(r"grid-template-rows:\s*subgrid", "grid-template-rows: none", css)
    css = re.sub(r"grid-template-rows:\s*repeat\(\s*\d+\s*,\s*auto\s*\)", "grid-template-rows: none", css)
    css = re.sub(r"grid-row:\s*span\s+\d+", "grid-row: auto", css)
    return css


def minify_css(css: str) -> str:
    css = strip_comments(css)
    css = re.sub(r"\s+", " ", css)
    css = re.sub(r"\s*([{}:;,>])\s*", r"\1", css)
    css = re.sub(r";}", "}", css)
    return css.strip()


# ------------------------------------------------------------------- картинки


_inline_cache: dict[str, str | None] = {}
_uploads: dict[str, Path] = {}


def encode_webp(path: Path, max_width: int, quality: int) -> bytes:
    source = Image.open(path)
    has_alpha = "A" in source.getbands() or "transparency" in source.info
    image = source.convert("RGBA" if has_alpha else "RGB")
    if image.width > max_width:
        image = image.resize(
            (max_width, round(image.height * max_width / image.width)),
            Image.Resampling.LANCZOS,
        )
    buffer = io.BytesIO()
    image.save(buffer, format="WEBP", quality=quality, method=6)
    return buffer.getvalue()


def inline_asset(name: str) -> str | None:
    """Возвращает data-URI для лёгкой векторной графики, иначе None."""
    if name in _inline_cache:
        return _inline_cache[name]

    path = ASSETS / name
    result: str | None = None
    if path.exists():
        if path.suffix.lower() == ".svg":
            svg = re.sub(r"<\?xml.*?\?>", "", path.read_text(encoding="utf-8"), flags=re.S)
            svg = re.sub(r">\s+<", "><", svg).strip()
            # URL-кодирование вместо base64: та же картинка примерно на треть короче,
            # а код блока и так упирается в ограничения редактора Тильды.
            encoded = quote(svg, safe="/:=;,.-_() ")
            candidate = f"data:image/svg+xml,{encoded}"
            result = candidate if len(candidate) <= SVG_INLINE_LIMIT else None
        elif name in INLINE_RASTER:
            payload = encode_webp(path, 320, 80)
            result = "data:image/webp;base64," + base64.b64encode(payload).decode("ascii")

    _inline_cache[name] = result
    return result


def export_upload(name: str) -> str:
    """Готовит webp для загрузки в Тильду и возвращает имя файла."""
    path = ASSETS / name
    target_name = name if name in PRESERVE_UPLOAD_FORMAT else Path(name).stem + ".webp"
    if name not in _uploads:
        upload_dir = OUT / "_upload"
        upload_dir.mkdir(parents=True, exist_ok=True)
        target = upload_dir / target_name
        if path.exists():
            if name in PRESERVE_UPLOAD_FORMAT:
                shutil.copyfile(path, target)
            else:
                quality = PHOTO_QUALITY.get(name, DEFAULT_QUALITY)
                target.write_bytes(encode_webp(path, 1600, quality))
        _uploads[name] = target
    return target_name


# --------------------------------------------------------------- разбор HTML

@dataclass
class Block:
    slug: str
    title: str
    html: str
    classes: set[str] = field(default_factory=set)
    ids: set[str] = field(default_factory=set)
    css: list = field(default_factory=list)
    uploads: list[str] = field(default_factory=list)


SLUG_TITLES = {
    "header": "Шапка и меню",
    "footer": "Подвал",
    "hero": "Первый экран с формой",
    "page-hero": "Первый экран с формой",
    "fbs-strip": "Полоса FBS",
    "marketplaces": "Маркетплейсы",
    "tariffs": "Тарифы",
    "price": "Тарифы",
    "quiz": "Квиз-калькулятор",
    "steps": "Как мы работаем",
    "schemes": "Схемы работы",
    "lk": "Личный кабинет",
    "savings": "Экономия",
    "warehouse": "Склад",
    "guarantees": "Гарантии",
    "cases": "Кейсы",
    "reviews": "Отзывы",
    "team": "Команда",
    "faq": "Вопросы и ответы",
    "final-cta": "Финальная форма",
    "advantages": "Преимущества",
    "cycle": "Цикл работ",
    "start": "Как начать",
    "svc": "Дополнительные услуги",
    "trust": "Доверие и клиенты",
    "flow": "Процесс",
    "compare": "Сравнение FBS и FBO",
    "mp": "Маркетплейсы",
    "fc": "Фулфилмент-центр",
    "policy": "Текст политики",
    "types": "Виды упаковки",
    "marketplaces-std": "Стандарты маркетплейсов",
    "works": "Примеры работ",
    "extras": "Дополнительные услуги",
    "contacts-hero": "Первый экран с контактами",
    "contacts-map": "Адрес и карта",
    "contacts-visit": "Экскурсия на склад",
    "contacts-final": "Форма обратной связи",
    "requisites": "Юридическая информация",
    "about-story": "История компании",
    "clients": "Клиенты",
    "about-cta": "Финальная форма",
    "terms-hero": "Первый экран",
    "terms": "Текст условий",
    "calc": "Калькулятор",
    "what": "Что это",
    "when": "Когда нужно",
    "services": "Услуги",
    "materials": "Материалы",
    "returns": "Возвраты",
    "pallets": "Паллеты",
    "placement": "Размещение",
    "goods": "Какие товары",
    "audience": "Кому подходит",
    "contract": "Договор",
    "vs-rent": "Сравнение с арендой",
    "requirements": "Требования",
    "refusal": "Причины отказа",
    "addons": "Дополнительные услуги",
    "extra": "Дополнительно",
    "vac-terms": "Условия работы",
    "jobs": "Открытые вакансии",
    "vac-empty": "Текст при отсутствии вакансий",
    "vac-photos": "Фотографии склада",
    "otz-yandex": "Отзывы на Яндекс Картах",
    "otz-platforms": "Где еще есть отзывы",
    "letters": "Благодарственные письма",
    "kits": "Виды наборов",
    "barcode": "Штрихкод и маркировка набора",
    "control": "Контроль",
    "roles": "Кто что делает",
    "codes": "Работа с кодами",
    "errors": "Ошибки маркировки",
    "waiting": "Ожидание отгрузки",
    "includes": "Что входит",
    "labels": "Виды этикеток",
    "prep": "Подготовка товара",
    "blog-hero": "Шапка блога",
    "blog-feed": "Список статей",
    "article-hero": "Шапка статьи и обложка",
    "article-body": "Текст статьи, FAQ и об авторе",
    "blog-also": "Читайте также",
    "author-hero": "Визитка эксперта",
    "author-bio": "Опыт и подход",
    "author-skills": "Компетенции",
    "author-posts": "Статьи автора",
}


def collect_tokens(html: str) -> tuple[set[str], set[str]]:
    classes: set[str] = set()
    for match in re.findall(r'class="([^"]*)"', html):
        classes.update(match.split())
    ids = set(re.findall(r'id="([^"]*)"', html))
    return classes - STATE_CLASSES, ids


def section_slug(tag: str, taken: set[str]) -> str:
    ident = re.search(r'id="([^"]+)"', tag)
    classes = re.search(r'class="([^"]*)"', tag)
    candidates: list[str] = []
    if classes:
        names = [c for c in classes.group(1).split() if c not in {"section", "section--light", "section--navy"}]
        candidates.extend(names)
    if ident:
        candidates.insert(0 if not candidates else 1, ident.group(1))
    for candidate in candidates:
        slug = re.sub(r"[^a-z0-9-]", "-", candidate.lower()).strip("-")
        if slug and slug not in taken:
            return slug
    base = candidates[0] if candidates else "block"
    slug = re.sub(r"[^a-z0-9-]", "-", base.lower()).strip("-") or "block"
    counter = 2
    while f"{slug}-{counter}" in taken:
        counter += 1
    return f"{slug}-{counter}"


def js_array_to_json(source: str) -> list:
    """Превращает литерал массива из inline-скрипта в данные."""
    text = source.strip().rstrip(";")
    text = re.sub(r"(\{|,)\s*(\w+)\s*:", r'\1"\2":', text)
    text = re.sub(r"'([^']*)'", lambda m: json.dumps(m.group(1), ensure_ascii=False), text)
    text = re.sub(r",\s*([\]}])", r"\1", text)
    return json.loads(text)


def prepare_html(html: str, block: Block) -> str:
    # Ссылки на соседние страницы → адреса страниц Тильды.
    # Отдельно — ссылки с якорем вида index.html#tariffs: их даёт единое меню,
    # когда нужного раздела на текущей странице нет.
    for source, target in PAGE_URLS.items():
        html = html.replace(f'href="{source}#', f'href="{target}#')
        html = html.replace(f'href="{source}"', f'href="{target}"')

    # Прайс лежит в Тильде, а не рядом с блоком.
    html = html.replace(f'href="{PRICE_FILE}"', f'href="{PRICE_URL or "[[PRICE_PDF]]"}"')

    # В вёрстке есть правила вида `img[src*="megamarket"]`. После загрузки в Тильду
    # адрес картинки меняется, поэтому помечаем каждый <img> исходным именем файла,
    # а селекторы в CSS переводим на data-asset (см. main()).
    def tag_image(match: re.Match) -> str:
        tag = match.group(0)
        source = re.search(r'src="assets/([A-Za-z0-9._-]+)"', tag)
        if not source or "data-asset=" in tag:
            return tag
        return tag.replace("<img", f'<img data-asset="{source.group(1)}"', 1)

    html = re.sub(r"<img\b[^>]*>", tag_image, html)

    # Комментарии в вёрстке — это пометки для клиента, и в них тоже встречаются пути
    # к картинкам («было фото склада: assets/…»). Их подменять нельзя, иначе блок
    # начинает числиться как требующий картинку, которой в нём нет.
    comments: list[str] = []

    def stash_comment(match: re.Match) -> str:
        comments.append(match.group(0))
        return f"\x00COMMENT{len(comments) - 1}\x00"

    html = re.sub(r"<!--.*?-->", stash_comment, html, flags=re.S)

    def replace_asset(match: re.Match) -> str:
        name = match.group(1)
        if not (ASSETS / name).exists():
            return match.group(0)  # заглушки в комментариях вёрстки трогать нечего
        inline = inline_asset(name)
        if inline:
            return inline
        target = export_upload(name)
        if target not in block.uploads:
            block.uploads.append(target)
        return f"{ASSETS_BASE}{target}" if ASSETS_BASE else f"[[UPLOAD:{target}]]"

    html = re.sub(r"assets/([A-Za-z0-9._-]+)", replace_asset, html)
    html = re.sub(r"\x00COMMENT(\d+)\x00", lambda m: comments[int(m.group(1))], html)
    return html


def jsonld_scripts(source: str) -> list[tuple[str, str]]:
    """JSON-LD исходной страницы: [(тип, готовый <script>)]. Единственный источник разметки —
    микроданных в вёрстке нет, дублей не будет. Порядок — как в исходнике."""
    result = []
    for raw in re.findall(r'<script type="application/ld\+json">\s*(.*?)\s*</script>', source, flags=re.S):
        data = json.loads(raw)
        payload = json.dumps(data, ensure_ascii=False, indent=2).replace("</", "<\\/")
        result.append((data.get("@type", ""), f'<script type="application/ld+json">{payload}</script>'))
    return result


def top_level_sections(body: str) -> list[str]:
    """Секции верхнего уровня. Внутри секции бывают вложенные <section>
    (разделы на странице условий) — они остаются частью своего блока."""
    result, depth, start = [], 0, 0
    for tag in re.finditer(r"<(/?)section\b[^>]*>", body):
        if not tag.group(1):
            if depth == 0:
                start = tag.start()
            depth += 1
        else:
            depth -= 1
            if depth == 0:
                result.append(body[start:tag.end()])
    return result


# Калькуляторы: имя настройки на странице → файл с логикой.
CALCS = {
    "WB_CALC": "calc-wb.js",
    "REPACK_CALC": "calc-repack.js",
    "PALLET_CALC": "calc-pallet.js",
    "STORAGE_CALC": "calc-storage.js",
    "KIT_CALC": "calc-kit.js",
    "LABEL_CALC": "calc-label.js",
}


def calc_script(source: str) -> str:
    """Калькулятор: прайс со страницы и логика из calc-*.js уезжают в блок
    калькулятора — в Тильде отдельных файлов страницы нет."""
    for name, script in CALCS.items():
        config = re.search(rf"window\.{name}\s*=\s*\{{.*?\n\s*\}};", source, flags=re.S)
        if config:
            logic = (ROOT / script).read_text(encoding="utf-8")
            return f"\n<script>{config.group(0)}</script>\n<script>{logic}</script>"
    return ""


def build_blocks(page: str) -> list[Block]:
    source = (ROOT / f"{page}.html").read_text(encoding="utf-8")
    blocks: list[Block] = []
    taken: set[str] = set()

    header = re.search(r'(<header class="site-header">.*?</header>)', source, flags=re.S)
    if header:
        blocks.append(Block("header", SLUG_TITLES["header"], header.group(1)))
        taken.add("header")

    body = re.search(r"<main[^>]*>(.*?)</main>", source, flags=re.S).group(1)
    for html in top_level_sections(body):
        tag = html[:html.index(">") + 1]
        slug = section_slug(tag, taken)
        taken.add(slug)
        key = slug.split("-")[0] if slug not in SLUG_TITLES else slug
        title = SLUG_TITLES.get(slug) or SLUG_TITLES.get(key) or slug
        blocks.append(Block(slug, title, html))

    footer = re.search(r'(<footer class="footer">.*?</footer>)', source, flags=re.S)
    if footer:
        blocks.append(Block("footer", SLUG_TITLES["footer"], footer.group(1)))

    calc = calc_script(source)
    if calc:
        next(block for block in blocks if 'id="calc"' in block.html).html += calc

    # Конфиг квиза из inline-скрипта уезжает внутрь блока с квизом. У страницы
    # Яндекс Маркета логика вынесена в отдельный файл, поэтому читаем массив
    # шагов и оттуда: так статическая страница и Tilda остаются одним источником
    # правды, без второй вручную поддерживаемой копии вопросов.
    steps_match = re.search(r"window\.QUIZ_STEPS\s*=\s*(\[.*?\]);", source, flags=re.S)
    if not steps_match:
        sidecar = ROOT / f"{page}.js"
        if sidecar.exists():
            sidecar_source = sidecar.read_text(encoding="utf-8")
            steps_match = re.search(
                r"(?:const|let|var)\s+\w*QuizSteps\s*=\s*(\[.*?\]);",
                sidecar_source,
                flags=re.S,
            )
    counts_contact = "window.QUIZ_COUNT_CONTACT = true" in source
    market_match = re.search(r"window\.QUIZ_MARKETPLACE\s*=\s*'([^']*)'", source)
    if steps_match:
        config = {
            "steps": js_array_to_json(steps_match.group(1)),
            "countContact": counts_contact,
            "marketplace": market_match.group(1) if market_match else (
                "Яндекс Маркет" if page == "yandex-market" else ""
            ),
        }
        # Подписи кнопок и текст успеха — из той же inline-настройки, что и для
        # статической страницы (script.js), чтобы не держать вторую копию.
        for key, name in (("toContactLabel", "QUIZ_TO_CONTACT_LABEL"),
                          ("submitLabel", "QUIZ_SUBMIT_LABEL"),
                          ("successMessage", "QUIZ_SUCCESS"),
                          ("nextLabel", "QUIZ_NEXT_LABEL"),
                          ("contactTitle", "QUIZ_CONTACT_TITLE"),
                          ("scheme", "QUIZ_SCHEME"),
                          ("source", "QUIZ_SOURCE"),
                          ("formName", "QUIZ_FORM_NAME"),
                          ("successToast", "QUIZ_SUCCESS_TOAST")):
            found = re.search(rf"window\.{name}\s*=\s*'([^']*)'", source)
            if found:
                config[key] = found.group(1)
        if page == "yandex-market":
            config["formName"] = "Квиз — Яндекс Маркет"
            config["successMessage"] = (
                "Спасибо! Заявка отправлена. Менеджер свяжется с вами и подготовит "
                "предварительный расчёт в течение 30 минут в рабочее время."
            )
        for block in blocks:
            if "quizContent" in block.html:
                payload = json.dumps(config, ensure_ascii=False).replace("</", "<\\/")
                block.html += (
                    f'\n<script type="application/json" class="fx-quiz-config">{payload}</script>'
                )
                break

    # Структурированные данные (FAQPage, BreadcrumbList, Service) лежат в исходной
    # странице отдельными <script type="application/ld+json"> вне <main>, поэтому при
    # нарезке на блоки они терялись. Обычно возвращаем FAQPage в блок вопросов, а
    # остальные типы — в первый экран. Для страниц из FAQ_JSONLD_HEAD_PAGES FAQ
    # выдаётся отдельным файлом для HEAD и в body не дублируется.
    def block_for(schema_type: str) -> Block | None:
        marker = 'class="faq__list"' if schema_type == "FAQPage" else 'class="breadcrumbs"'
        return next((item for item in blocks if marker in item.html), None)

    for schema_type, schema in jsonld_scripts(source):
        if schema_type == "FAQPage":
            target = OUT / page
            target.mkdir(parents=True, exist_ok=True)
            in_head = page in FAQ_JSONLD_HEAD_PAGES
            note = (
                "     Вставить в HEAD страницы; в блок FAQ эта разметка намеренно не добавлена. -->\n"
                if in_head else
                "     Уже есть внутри блока FAQ — сюда вставлять только если требуется в HEAD. -->\n"
            )
            (target / "_faq-jsonld.html").write_text(
                "<!-- Fulfil.pro · FAQPage для «Настройки страницы → Ещё → HTML-код внутрь HEAD».\n"
                + note + schema + "\n", encoding="utf-8")
            if in_head:
                continue
        target_block = block_for(schema_type)
        if target_block is None:
            continue
        target_block.html += "\n" + schema

    for block in blocks:
        block.html = prepare_html(block.html, block)
        block.classes, block.ids = collect_tokens(block.html)

    return blocks


# ----------------------------------------------------------- раскладка стилей

def assign_rules(nodes: list, pages: dict[str, list[Block]]) -> tuple[list, dict[tuple[str, str], list]]:
    """Делит правила на общие (в HEAD) и блочные."""
    head: list = []
    per_block: dict[tuple[str, str], list] = {}
    owners: dict[int, tuple[str, str] | None] = {}

    for node in nodes:
        if isinstance(node, Raw):
            owners[node.index] = None
            continue

        matched: set[tuple[str, str]] = set()
        generic = False
        for selector in node.selectors:
            if selector.startswith(UNSCOPED_PREFIXES):
                generic = True
                break
            classes, ids = selector_tokens(selector)
            if not classes and not ids:
                generic = True
                break
            for page, blocks in pages.items():
                for block in blocks:
                    if classes <= block.classes and ids <= block.ids:
                        matched.add((page, block.slug))

        # Правило уезжает в блок, только если во всём проекте его использует
        # ровно один блок. Всё остальное (общее, ненайденное, глобальное) — в HEAD.
        owners[node.index] = next(iter(matched)) if not generic and len(matched) == 1 else None

    for node in nodes:
        owner = owners[node.index]
        if owner is None:
            head.append(node)
        else:
            per_block.setdefault(owner, []).append(node)

    return head, per_block


# ------------------------------------------------------------------- вывод

# Начертания, которые реально встречаются на сайте — проверено обходом всех
# четырёх страниц по вычисленным стилям (getComputedStyle), а не по CSS-правилам:
# Manrope 400/500/600/700 — текст, Onest 500/600/700 — заголовки и цифры.
# Один файл на насыщенность, с полным набором символов (не разбито на cyrillic/
# latin через unicode-range) — так совпадает со слотами загрузчика шрифтов
# Тильды: там ровно один файл на Light/Normal/Medium/Semibold/Bold, без подмножеств.
# Собраны инструментом варьируемых начертаний (varLib.instancer) из официальных
# исходников Google Fonts — тот же контур букв, что был бы через Google Fonts.
FONT_FACES = [
    ("Manrope", 400, "Manrope-400.woff"),
    ("Manrope", 500, "Manrope-500.woff"),
    ("Manrope", 600, "Manrope-600.woff"),
    ("Manrope", 700, "Manrope-700.woff"),
    ("Onest", 500, "Onest-500.woff"),
    ("Onest", 600, "Onest-600.woff"),
    ("Onest", 700, "Onest-700.woff"),
]

# Адреса, которые Тильда выдала после загрузки 7 файлов из assets/fonts/.
FONT_URLS: dict[str, str] = {
    "Manrope-400.woff": "https://static.tildacdn.com/tild3131-6564-4537-a466-393266356432/Manrope-400.woff",
    "Manrope-500.woff": "https://static.tildacdn.com/tild6633-3034-4562-a537-616136373635/Manrope-500.woff",
    "Manrope-600.woff": "https://static.tildacdn.com/tild3764-3634-4635-b633-363031643538/Manrope-600.woff",
    "Manrope-700.woff": "https://static.tildacdn.com/tild6563-3137-4035-b064-636633363262/Manrope-700.woff",
    "Onest-500.woff": "https://static.tildacdn.com/tild3431-6638-4737-b034-363438656334/Onest-500.woff",
    "Onest-600.woff": "https://static.tildacdn.com/tild6230-3830-4032-b665-396630333438/Onest-600.woff",
    "Onest-700.woff": "https://static.tildacdn.com/tild3133-6538-4565-a636-363834616431/Onest-700.woff",
}


def font_faces_css() -> str:
    parts = []
    for family, weight, file in FONT_FACES:
        url = FONT_URLS.get(file) or f"[[FONT:{file}]]"
        parts.append(
            f"@font-face{{font-family:'{family}';font-style:normal;font-weight:{weight};"
            f"font-display:swap;src:url({url}) format('woff');}}"
        )
    return "".join(parts)


def chrome_css(head_nodes: list) -> str:
    """Тост и кнопку «наверх» рантайм кладёт в <body>, вне блоков.

    Переменные и базовую типографику отдаём им отдельным правилом, чтобы не
    выносить :root на весь сайт Тильды.
    """
    variables = ""
    for node in head_nodes:
        if isinstance(node, Rule) and node.selectors == [":root"] and not node.media:
            variables = node.body.strip().rstrip(";")
            break
    declarations = "; ".join(filter(None, [
        variables,
        'font-family: "Manrope", sans-serif',
        "font-size: 16px",
        "line-height: 1.5",
        "box-sizing: border-box",
    ]))
    return f".fx-toast, .fx-back-to-top {{{declarations}}}"


def base_css(head_nodes: list) -> str:
    return minify_css(chrome_css(head_nodes) + render_nodes(head_nodes))


def matched_anywhere(nodes: list, pages: dict[str, list[Block]]) -> set[int]:
    """Индексы правил, которые находят свой элемент хоть в одном блоке."""
    found: set[int] = set()
    for node in nodes:
        if isinstance(node, Raw):
            continue
        for selector in node.selectors:
            classes, ids = selector_tokens(selector)
            if not classes and not ids:
                continue
            for blocks in pages.values():
                if any(classes <= block.classes and ids <= block.ids for block in blocks):
                    found.add(node.index)
                    break
            if node.index in found:
                break
    return found


def rules_for_block(nodes: list, block: Block, matched: set[int]) -> list:
    """Правила, нужные одному блоку: свои, общие и те, что вешает JavaScript.

    Автономному блоку незачем нести стили всех остальных секций — с полной базой
    он весит под 70–100 КБ, и разметка уезжает в самый хвост кода.
    """
    selected: list = []
    for node in nodes:
        if isinstance(node, Raw):
            selected.append(node)
            continue
        # Классы вроде quiz__option появляются только после работы скрипта,
        # в статической разметке их нет — такие правила нужны всем блокам.
        if node.index not in matched:
            selected.append(node)
            continue
        for selector in node.selectors:
            classes, ids = selector_tokens(selector)
            generic = selector.startswith(UNSCOPED_PREFIXES) or (not classes and not ids)
            if generic or (classes <= block.classes and ids <= block.ids):
                selected.append(node)
                break
    return selected


@functools.lru_cache(maxsize=1)
def runtime_js() -> str:
    """Сжатая версия рантайма — вставляется в HEAD.

    Источник (fx-runtime.js) остаётся читаемым с комментариями — правится он,
    а не результат. Сжатие вдвое снижает объём одного куска кода, который
    приходится копировать в поле настроек сайта целиком за один раз: чем он
    больше, тем выше шанс потерять хвост при вставке в текстовое поле Тильды.
    Если terser недоступен (нет npm/сети) — используем исходник как есть,
    сборка не должна падать из-за отсутствия инструмента.
    """
    source = TILDA / "fx-runtime.js"
    try:
        npx = "npx.cmd" if sys.platform == "win32" else "npx"
        result = subprocess.run(
            [npx, "--yes", "terser", str(source), "-c", "-m"],
            capture_output=True, text=True, timeout=60,
            encoding="utf-8", errors="replace",
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout
    except (OSError, subprocess.SubprocessError):
        pass
    print("  [runtime_js] terser недоступен — используется несжатый fx-runtime.js")
    return source.read_text(encoding="utf-8")


def write_head(head_nodes: list) -> str:
    document = (
        "<!-- Fulfil.pro · общий код для всех страниц.\n"
        "     Вставить в «Настройки сайта → Ещё → HTML-код для вставки внутрь HEAD».\n"
        "     Обновляется только через tilda/build_blocks.py — руками не править. -->\n"
        f"<style>{font_faces_css()}</style>\n"
        # Когда стили лежат в блоках, база в HEAD несёт только шрифты и рантайм —
        # иначе каждое правило оказалось бы на странице дважды.
        + ("" if STYLES_IN_BLOCKS else f"<style>{base_css(head_nodes)}</style>\n")
        + f"<script>{runtime_js()}</script>\n"
    )
    (OUT / "_head.html").write_text(document, encoding="utf-8")
    return document


# Поле «HTML-код внутрь HEAD» в Тильде режет содержимое примерно на 64 КБ —
# проверено вживую: код обрывался ровно на этой границе, посреди CSS-значения,
# а сразу за обрывом шли остальные скрипты, что лежат в том же поле (аналитика,
# пиксели). Общий бюджет один на всё, что там есть, значит сжимать наш кусок
# бесполезно — рано или поздно вместе с остальным всё равно упрёмся в потолок.
# Выход — вынести стили и скрипт в два файла и оставить в HEAD только ссылки
# на них. Файл, загруженный через «Загрузить файл» в любом Vibe-блоке, получает
# обычный публичный адрес static.tildacdn.com — привязан к странице только
# интерфейс, где его потом менять, а не сам адрес: он открывается и работает
# с любой страницы сайта, как и адреса картинок из out/_upload/.
#
# Заполняется адресами после загрузки файлов в Тильду:
# {"fulfil.css": "https://static.tildacdn.com/...", "fulfil.js": "https://…"}.
# Пока пусто — в коде остаются метки [[ASSET:имя]].
ASSET_URLS: dict[str, str] = {}


def write_external_base(head_nodes: list) -> None:
    """База двумя файлами плюс код для HEAD со ссылками на них.

    Код внутри HEAD грузится с каждой страницей заново. Отдельные файлы браузер
    берёт из кеша, поэтому вторая и следующие страницы открываются без них.
    """
    assets = OUT / "_assets"
    assets.mkdir(parents=True, exist_ok=True)
    # Шрифты лежат прямо в fulfil.css — файл сам по себе полный, ссылок
    # на Google Fonts в коде для HEAD после этого не остаётся.
    css = font_faces_css() + base_css(head_nodes)
    js = runtime_js()
    (assets / "fulfil.css").write_text(css, encoding="utf-8")
    (assets / "fulfil.js").write_text(js, encoding="utf-8")

    css_url = ASSET_URLS.get("fulfil.css") or "[[ASSET:fulfil.css]]"
    js_url = ASSET_URLS.get("fulfil.js") or "[[ASSET:fulfil.js]]"
    document = (
        "<!-- Fulfil.pro · общий код для всех страниц, вариант с внешними файлами.\n"
        "\n"
        "     1. Загрузите out/_assets/fulfil.css и out/_assets/fulfil.js в любой\n"
        "        Vibe-блок через «Загрузить файл» — так же, как грузили шрифты.\n"
        "     2. Пришлите оба адреса — впишу их в build_blocks.py и пересоберу.\n"
        "     3. Вставьте готовый код в «Настройки сайта → Ещё → HTML-код внутрь HEAD».\n"
        "\n"
        "     Отличие от _head.html: там стили и скрипт лежат прямо в коде страницы\n"
        "     и качаются заново на каждой. Здесь браузер берёт их из кеша. -->\n"
        f'<link rel="stylesheet" href="{css_url}">\n'
        f'<script src="{js_url}" defer></script>\n'
    )
    (OUT / "_head-external.html").write_text(document, encoding="utf-8")


def write_base_block(page: str, head_nodes: list) -> str:
    """То же, что _head.html, но отдельным блоком — если в HEAD код не доходит."""
    document = (
        f"<!-- Fulfil.pro · {PAGES[page]} · блок 00 — база (стили и скрипты).\n"
        "     Вариант для случая, когда код из настроек сайта не применяется:\n"
        "     вставьте этот блок ПЕРВЫМ на странице, тогда HEAD трогать не нужно.\n"
        "     Если база уже стоит в HEAD — этот блок не нужен. -->\n"
        f"<style>{font_faces_css()}</style>\n"
        f"<style>{base_css(head_nodes)}</style>\n"
        f"<script>{runtime_js()}</script>\n"
    )
    target = OUT / page
    target.mkdir(parents=True, exist_ok=True)
    (target / "00-base.html").write_text(document, encoding="utf-8")
    return document


def write_block(page: str, order: int, block: Block, nodes: list, matched: set[int] | None = None) -> str:
    notes = ""
    hidden = HIDDEN_BLOCKS.get((page, block.slug))
    if hidden:
        notes += f"\n     Блок вставить и скрыть в Тильде: {hidden}."
    if block.uploads:
        listing = "\n".join(f"       [[UPLOAD:{name}]] → загрузите out/_upload/{name}" for name in block.uploads)
        notes += (
            "\n     Перед вставкой замените метки на адреса файлов, загруженных в Тильду:\n"
            f"{listing}"
        )
    document = f"<!-- Fulfil.pro · {PAGES[page]} · блок {order:02d} — {block.title}{notes} -->\n"
    if STANDALONE:
        document += f"<style>{font_faces_css()}</style>\n"

    # Разметка идёт перед стилями: на отрисовку это не влияет, зато если редактор
    # обрежет длинный код, потеряется оформление, а не половина контента.
    # Стили уезжают в блок и в автономной сборке, и в компромиссном режиме,
    # а вот шрифты со скриптом — только в автономной.
    css_here = STANDALONE or STYLES_IN_BLOCKS

    extra = ""
    if block.slug == "header" and page in BACK_TO_TOP:
        extra = f' data-fx-back-to-top="{BACK_TO_TOP[page]}"'
    document += (
        f'<div class="fx-block fx-{block.slug}" data-fx="{block.slug}"{extra}>\n'
        f'{block.html.strip()}\n</div>\n'
    )

    # В автономной сборке стили привязываем к классу самого блока. Иначе правила
    # разных блоков перемешиваются в общем каскаде: `.section` из последнего блока
    # оказывается ниже `.section--light` из третьего и перекрашивает его фон.
    scope = f"{WRAP}.fx-{block.slug}" if css_here else WRAP
    css = (
        minify_css(
            chrome_css(nodes)
            + render_nodes(rules_for_block(nodes, block, matched or set()), wrap=scope)
        )
        if css_here
        else (minify_css(render_nodes(block.css)) if block.css else "")
    )
    if css:
        document += f"<style>{css}</style>\n"
    if STANDALONE:
        document += f"<script>{runtime_js()}</script>\n"

    target = OUT / page
    target.mkdir(parents=True, exist_ok=True)
    (target / f"{order:02d}-{block.slug}.html").write_text(document, encoding="utf-8")
    return document


def write_preview(page: str, head: str, documents: list[str]) -> None:
    body = "\n".join(documents)
    # В превью подменяем метки на локальные файлы, чтобы увидеть картинки.
    body = re.sub(r"\[\[UPLOAD:([^\]]+)\]\]", r"../_upload/\1", body)
    html = (
        "<!doctype html>\n<html lang=\"ru\">\n<head>\n<meta charset=\"UTF-8\">\n"
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>Проверка блоков — {PAGES[page]}</title>\n{head}</head>\n"
        f"<body style=\"margin:0\">\n{body}\n</body>\n</html>\n"
    )
    (OUT / page / "_preview.html").write_text(html, encoding="utf-8")


def page_seo(page: str) -> list[dict]:
    """Что вписать в «Настройки страницы» Тильды: поля из <head> исходной страницы.

    В блоки это не попадает — title, description и Open Graph Тильда держит
    в настройках страницы, поэтому переносятся они только руками. Пульт
    показывает их готовым списком, чтобы не открывать исходник.
    """
    source = (ROOT / f"{page}.html").read_text(encoding="utf-8")
    head = source.split("</head>", 1)[0]

    def pick(pattern: str, text: str | None = None) -> str:
        found = re.search(pattern, head if text is None else text, re.I | re.S)
        return html_unescape(found.group(1)).strip() if found else ""

    def meta(name: str, attribute: str = "name") -> str:
        return pick(rf'<meta\s+{attribute}="{name}"\s+content="([^"]*)"')

    # H1 разбит тегами (<br>, <span>) — для сверки с ТЗ нужен текст одной строкой.
    heading = re.sub(r"<[^>]+>", " ", pick(r"<h1[^>]*>(.*?)</h1>", source))
    heading = re.sub(r"\s+", " ", heading).strip()

    fields = [
        {
            "label": "Заголовок (title)",
            "where": "Настройки страницы → Основное → Заголовок",
            "value": pick(r"<title>(.*?)</title>"),
        },
        {
            "label": "Описание (description)",
            "where": "Настройки страницы → Основное → Описание",
            "value": meta("description"),
        },
        {
            "label": "Адрес страницы",
            "where": "Настройки страницы → Основное → Адрес страницы",
            "value": PAGE_URLS[f"{page}.html"],
            "note": "должен совпасть с адресом в меню блоков — иначе ссылки между страницами разъедутся",
        },
        {
            "label": "Заголовок для соцсетей (og:title)",
            "where": "Настройки страницы → Facebook и другие соцсети → Заголовок",
            "value": meta("og:title", "property"),
        },
        {
            "label": "Описание для соцсетей (og:description)",
            "where": "Настройки страницы → Facebook и другие соцсети → Описание",
            "value": meta("og:description", "property"),
        },
    ]

    image = meta("og:image", "property")
    if image:
        fields.append({
            "label": "Картинка для соцсетей (og:image)",
            "where": "Настройки страницы → Facebook и другие соцсети → Изображение",
            "value": image,
            "note": "загрузите assets/og-cover.jpg в Тильду и поставьте её адрес, 1200×630",
        })

    fields.append({
        "label": "H1",
        "where": "уже в блоке первого экрана — вписывать никуда не нужно",
        "value": heading,
        "note": "справочно: H1 на странице должен остаться ровно один",
    })

    canonical = pick(r'<link\s+rel="canonical"\s+href="([^"]*)"')
    if canonical:
        fields.append({
            "label": "Canonical",
            "where": "Тильда ставит сама по адресу страницы — вставлять не нужно",
            "value": canonical,
            "note": "сверьте, что совпал с адресом страницы выше",
        })

    if '"@type": "FAQPage"' in source:
        in_head = page in FAQ_JSONLD_HEAD_PAGES
        faq_head_file = OUT / page / "_faq-jsonld.html"
        faq_head_code = (
            faq_head_file.read_text(encoding="utf-8")
            if in_head and faq_head_file.exists() else ""
        )
        fields.append({
            "label": "Разметка FAQ (JSON-LD)",
            "where": (
                "Настройки страницы → Ещё → HTML-код внутрь HEAD"
                if in_head else "уже внутри блока с вопросами — отдельно вставлять не нужно"
            ),
            "value": faq_head_code,
            "note": (
                "нажмите «Копировать» и вставьте код целиком в HEAD страницы"
                if in_head else
                f"если разметку попросят именно в HEAD — готовый код в out/{page}/_faq-jsonld.html"
            ),
            "warn": in_head,
        })

    # Эти два OG-тега Тильда не даёт заполнить отдельными полями интерфейса.
    # Для FBO ТЗ требует их статически в исходном HEAD, поэтому пульт отдаёт
    # готовый фрагмент с отдельной кнопкой копирования.
    if page == "fbo":
        og_site_name = meta("og:site_name", "property") or "Fulfil.pro"
        og_locale = meta("og:locale", "property") or "ru_RU"
        fields.append({
            "label": "Open Graph: site_name и locale",
            "where": "Настройки страницы → Ещё → HTML-код внутрь HEAD",
            "value": (
                f'<meta property="og:site_name" content="{og_site_name}">\n'
                f'<meta property="og:locale" content="{og_locale}">'
            ),
            "note": "добавьте ниже уже существующего кода в HEAD и опубликуйте страницу FBO",
            "warn": True,
        })

    if re.search(r'name="robots"[^>]*noindex', head, re.I):
        fields.append({
            "label": "robots: noindex",
            "where": "в Тильду НЕ переносить",
            "value": "",
            "note": "noindex в исходнике закрывает от поиска только копию на GitHub Pages; "
                    "на боевой странице индексацию оставьте открытой",
            "warn": True,
        })

    return fields


def write_copy_page(pages: dict[str, list[Block]], documents: dict[str, list[tuple]]) -> None:
    """Страница-пульт: копирует код блока в буфер и подставляет адреса картинок."""
    payload = {
        "pages": {
            page: {
                "title": PAGES[page],
                "seo": page_seo(page),
                "blocks": [
                    {
                        "order": order,
                        "slug": slug,
                        "title": title,
                        "uploads": uploads,
                        "code": code,
                        "hash": hashlib.sha1(code.encode("utf-8")).hexdigest()[:8],
                        # Пометка о скрытии есть в шапке самого кода, но там её видно
                        # только после вставки — в пульте она нужна до копирования.
                        "hidden": HIDDEN_BLOCKS.get((page, slug), ""),
                    }
                    for order, slug, title, code, uploads in documents[page]
                ],
            }
            for page in pages
        },
        "uploads": sorted({Path(target).name for target in _uploads.values()}),
    }

    # Пульт хранит отметки «вставлен» в localStorage браузера по ключу page/order,
    # который не знает о содержимом блока. Чтобы правка в исходниках не терялась
    # среди уже перенесённых блоков, сверяем хэш каждого блока с хэшем из прошлой
    # сборки (кеш живёт вне out/, потому что out/ целиком пересоздаётся при каждом
    # запуске) — и явно перечисляем изменившиеся блоки, чтобы пульт сам снял
    # отметку только с них, не трогая остальные.
    cache_path = TILDA / ".block-hash-cache.json"
    try:
        cache = json.loads(cache_path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        cache = {}
    # Старый формат кеша — плоский словарь «блок: хэш», без списка изменившихся.
    if "hashes" not in cache:
        cache = {"hashes": cache, "changed": []}
    previous_hashes = cache["hashes"]
    current_hashes = {
        f"{page}/{block['order']}": block["hash"]
        for page, data in payload["pages"].items()
        for block in data["blocks"]
    }
    changed = [
        block_id for block_id, current in current_hashes.items()
        if previous_hashes.get(block_id) != current
    ]
    # Повторный запуск сборки без правок не должен стирать список: пульт по нему
    # снимает отметки у блоков, перенесённых до появления посблочной сверки
    # хэшей. Список живёт до следующей правки исходников.
    if not changed:
        changed = cache.get("changed", [])
    cache_path.write_text(
        json.dumps({"hashes": current_hashes, "changed": changed}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    payload["changedThisBuild"] = changed

    template = (TILDA / "copy-template.html").read_text(encoding="utf-8")
    data = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    (OUT / "COPY.html").write_text(template.replace("__DATA__", data), encoding="utf-8")


def write_manifest(pages: dict[str, list[Block]]) -> None:
    lines = [
        "# Перенос Fulfil.pro в Tilda — карта блоков",
        "",
        "Собрано автоматически: `python tilda/build_blocks.py`. Правки вносите в исходники",
        "(`index.html`, `styles.css`, `tilda/fx-runtime.js`) и пересобирайте.",
        "",
        "## Порядок действий",
        "",
        "0. Удобнее всего переносить через пульт: откройте `out/COPY.html` — он копирует код блоков",
        "   по кнопке, помнит уже перенесённые и подставляет адреса картинок.",
    ]
    if STANDALONE:
        lines.append("1. Блоки самодостаточны, отдельной базы нет — переходите сразу к шагу 2.")
    else:
        lines += [
            "1. `out/<страница>/00-base.html` → первым блоком на каждой из 4 страниц.",
            "   Проверено вживую: 104 КБ (шрифты, стили, сжатый скрипт) помещаются в блок",
            "   целиком. Поле «HTML-код внутрь HEAD» для этого не годится — там общий бюджет",
            "   на всё, что уже стоит (аналитика, пиксели), и он режет примерно на 64 КБ.",
        ]
    lines += [
        "2. Загрузите картинки из `out/_upload/` в Тильду (любой блок с картинкой → «Загрузить» → скопировать адрес).",
        "3. На каждой странице добавляйте Vibe-блоки в порядке таблицы и вставляйте содержимое файла.",
        "4. Замените метки `[[UPLOAD:имя.webp]]` на адреса загруженных файлов.",
        "5. Добавьте на страницу стандартную форму Тильды с приёмником данных — см. `tilda/README.md`.",
        "",
    ]
    for page, blocks in pages.items():
        lines.append(f"## {PAGES[page]} — `/{'' if page == 'index' else page}`")
        lines.append("")
        lines.append("| № | Блок | Файл | Картинки |")
        lines.append("|---|------|------|----------|")
        if not STANDALONE:
            lines.append(f"| 00 | База — шрифты, стили, скрипт (см. шаг 1) | `out/{page}/00-base.html` | — |")
        for order, block in enumerate(blocks, start=1):
            uploads = ", ".join(block.uploads) if block.uploads else "—"
            hidden = HIDDEN_BLOCKS.get((page, block.slug))
            title = f"{block.title} — вставить и скрыть ({hidden})" if hidden else block.title
            lines.append(
                f"| {order:02d} | {title} | `out/{page}/{order:02d}-{block.slug}.html` | {uploads} |"
            )
        lines.append("")
    (OUT / "MANIFEST.md").write_text("\n".join(lines), encoding="utf-8")


class _ArticleTextExtractor(HTMLParser):
    """Извлекает текст статьи по тому же правилу, что script.js и fx-runtime.js:
    .article-prose (без .article-cta-inline и .article-toc-mobile) + .article-faq."""

    VOID_TAGS = {
        "area", "base", "br", "col", "embed", "hr", "img", "input",
        "link", "meta", "param", "source", "track", "wbr",
    }

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.prose_parts: list[str] = []
        self.faq_parts: list[str] = []
        self._stack: list[tuple[str, bool, bool, bool]] = []

    def _active(self) -> tuple[bool, bool, bool]:
        in_prose = any(item[1] for item in self._stack)
        in_faq = any(item[2] for item in self._stack)
        excluded = any(item[3] for item in self._stack)
        return in_prose, in_faq, excluded

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        classes = set((attr_map.get("class") or "").split())
        is_prose = "article-prose" in classes
        is_faq = "article-faq" in classes
        is_excluded = bool(classes & {"article-cta-inline", "article-toc-mobile"}) or tag in {"script", "style"}
        if tag not in self.VOID_TAGS:
            self._stack.append((tag, is_prose, is_faq, is_excluded))

    def handle_endtag(self, tag: str) -> None:
        for idx in range(len(self._stack) - 1, -1, -1):
            if self._stack[idx][0] == tag:
                del self._stack[idx:]
                break

    def handle_data(self, data: str) -> None:
        in_prose, in_faq, excluded = self._active()
        if excluded:
            return
        if in_prose:
            self.prose_parts.append(data)
        elif in_faq:
            self.faq_parts.append(data)


def format_reading_time(chars: int) -> str:
    # Совпадает с Math.max(1, Math.round(chars / 1500)) в JS (округление .5 вверх).
    mins = max(1, int(chars / 1500 + 0.5))
    mod10 = mins % 10
    mod100 = mins % 100
    if mod10 == 1 and mod100 != 11:
        word = "минута"
    elif 2 <= mod10 <= 4 and not (12 <= mod100 <= 14):
        word = "минуты"
    else:
        word = "минут"
    return f"{mins} {word} чтения"


def compute_article_reading_time(html_text: str) -> str | None:
    if "article-prose" not in html_text:
        return None
    parser = _ArticleTextExtractor()
    parser.feed(html_text)
    parser.close()
    combined = re.sub(r"\s+", " ", "".join(parser.prose_parts) + " " + "".join(parser.faq_parts)).strip()
    if not combined:
        return None
    return format_reading_time(len(combined))


def sync_reading_times() -> None:
    """Синхронизирует время чтения в исходных HTML: статья → главная блога / страница автора."""
    article_times: dict[str, str] = {}
    for page in PAGES:
        path = ROOT / f"{page}.html"
        if not path.exists():
            continue
        source = path.read_text(encoding="utf-8")
        label = compute_article_reading_time(source)
        if not label:
            continue
        article_times[f"{page}.html"] = label
        updated = re.sub(
            r'(<span\b[^>]*\bdata-reading-time\b[^>]*>)(.*?)(</span>)',
            rf"\g<1>{label}\g<3>",
            source,
            flags=re.S,
        )
        if updated != source:
            path.write_text(updated, encoding="utf-8")

    if not article_times:
        return

    for page in PAGES:
        path = ROOT / f"{page}.html"
        if not path.exists():
            continue
        source = path.read_text(encoding="utf-8")
        updated = source
        for article_file, label in article_times.items():
            updated = re.sub(
                rf'(<span\b[^>]*\bdata-reading-time-for="{re.escape(article_file)}"[^>]*>)(.*?)(</span>)',
                rf"\g<1>{label}\g<3>",
                updated,
                flags=re.S,
            )
        if updated != source:
            path.write_text(updated, encoding="utf-8")


def main() -> None:
    # Консоль Windows по умолчанию не в UTF-8, и сборка падала на последней строке.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    global ASSETS_BASE, STANDALONE, STYLES_IN_BLOCKS
    parser = argparse.ArgumentParser(description="Сборка Vibe-блоков Тильды из статических страниц")
    parser.add_argument(
        "--assets-base",
        default="",
        help="Базовый URL картинок; без него в блоки попадают метки [[UPLOAD:…]]",
    )
    parser.add_argument(
        "--styles-in-blocks",
        action="store_true",
        help="стили в каждом блоке, рантайм и шрифты — из HEAD",
    )
    parser.add_argument(
        "--standalone",
        action="store_true",
        help="Вложить базовые стили и рантайм в каждый блок — если общий код до блоков не доходит",
    )
    arguments = parser.parse_args()
    ASSETS_BASE = arguments.assets_base
    if ASSETS_BASE and not ASSETS_BASE.endswith("/"):
        ASSETS_BASE += "/"
    STANDALONE = arguments.standalone
    STYLES_IN_BLOCKS = arguments.styles_in_blocks

    sync_reading_times()

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)

    pages = {page: build_blocks(page) for page in PAGES}

    stylesheet = strip_comments((ROOT / "styles.css").read_text(encoding="utf-8"))
    stylesheet = stylesheet.replace("[src*=", "[data-asset*=")
    stylesheet = drop_subgrid(stylesheet)
    nodes = parse_css(stylesheet)
    # По умолчанию все стили едут в HEAD одним файлом — так браузер качает их
    # один раз и берёт из кеша на всех четырёх страницах. Раскладка по блокам
    # остаётся включаемой опцией: --standalone или --styles-in-blocks. Пустой
    # `pages` в assign_rules — не оптимизация, а гарантия: без него правила,
    # у которых в проекте ровно один хозяин, уезжают в per_block и там же
    # остаются молча отброшенными, если per_block никто не читает.
    head_nodes, per_block = assign_rules(nodes, pages if (STANDALONE or STYLES_IN_BLOCKS) else {})
    if STANDALONE or STYLES_IN_BLOCKS:
        for (page, slug), rules in per_block.items():
            for block in pages[page]:
                if block.slug == slug:
                    block.css = rules

    head = write_head(head_nodes)
    write_external_base(head_nodes)
    matched = matched_anywhere(nodes, pages) if (STANDALONE or STYLES_IN_BLOCKS) else set()
    catalogue: dict[str, list[tuple]] = {}
    for page, blocks in pages.items():
        entries: list[tuple] = []
        # В режиме со стилями в блоках база всё ещё нужна — ради рантайма.
        if not STANDALONE:
            entries.append(("00", "base", "База: стили и скрипты", write_base_block(page, head_nodes), []))
        for order, block in enumerate(blocks, start=1):
            document = write_block(
                page, order, block,
                nodes if (STANDALONE or STYLES_IN_BLOCKS) else head_nodes, matched)
            entries.append((f"{order:02d}", block.slug, block.title, document, block.uploads))
        catalogue[page] = entries
        # В автономном режиме база уже лежит внутри каждого блока, иначе отдаём её
        # в <head> превью — блок 00 в тело страницы тогда не дублируем.
        body = [entry[3] for entry in entries if STANDALONE or entry[0] != "00"]
        preview_head = "" if STANDALONE else head
        if page in FAQ_JSONLD_HEAD_PAGES:
            source = (ROOT / f"{page}.html").read_text(encoding="utf-8")
            preview_head += "\n" + "\n".join(
                schema for schema_type, schema in jsonld_scripts(source)
                if schema_type == "FAQPage"
            )
        write_preview(page, preview_head, body)

    write_copy_page(pages, catalogue)
    write_manifest(pages)

    total_blocks = sum(len(blocks) for blocks in pages.values())
    head_size = len(head)
    print(f"Блоков: {total_blocks}, страниц: {len(pages)}")
    print(f"_head.html: {head_size:,} символов")
    for page, blocks in pages.items():
        sizes = [
            (OUT / page / f"{order:02d}-{block.slug}.html").stat().st_size
            for order, block in enumerate(blocks, start=1)
        ]
        print(f"  {page}: {len(blocks)} блоков, максимальный {max(sizes):,} байт")
    if _uploads:
        print(f"Картинок на загрузку: {len(_uploads)} → out/_upload/")


if __name__ == "__main__":
    main()
