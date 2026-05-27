#!/usr/bin/env python3
from __future__ import annotations

import re
import sys
import unicodedata

DIGITS = ("zero", "um", "dois", "três", "quatro", "cinco", "seis", "sete", "oito", "nove")
TEENS = {
    10: "dez",
    11: "onze",
    12: "doze",
    13: "treze",
    14: "quatorze",
    15: "quinze",
    16: "dezesseis",
    17: "dezessete",
    18: "dezoito",
    19: "dezenove",
}
TENS = {
    20: "vinte",
    30: "trinta",
    40: "quarenta",
    50: "cinquenta",
    60: "sessenta",
    70: "setenta",
    80: "oitenta",
    90: "noventa",
}
HUNDREDS = {
    100: "cem",
    200: "duzentos",
    300: "trezentos",
    400: "quatrocentos",
    500: "quinhentos",
    600: "seiscentos",
    700: "setecentos",
    800: "oitocentos",
    900: "novecentos",
}
MONTHS = {
    1: "janeiro",
    2: "fevereiro",
    3: "março",
    4: "abril",
    5: "maio",
    6: "junho",
    7: "julho",
    8: "agosto",
    9: "setembro",
    10: "outubro",
    11: "novembro",
    12: "dezembro",
}
ORDINALS = {
    1: "primeiro",
    2: "segundo",
    3: "terceiro",
    4: "quarto",
    5: "quinto",
    6: "sexto",
    7: "sétimo",
    8: "oitavo",
    9: "nono",
    10: "décimo",
}
STATES = {
    "AC": "Acre",
    "AL": "Alagoas",
    "AP": "Amapá",
    "AM": "Amazonas",
    "BA": "Bahia",
    "CE": "Ceará",
    "DF": "Distrito Federal",
    "ES": "Espírito Santo",
    "GO": "Goiás",
    "MA": "Maranhão",
    "MT": "Mato Grosso",
    "MS": "Mato Grosso do Sul",
    "MG": "Minas Gerais",
    "PA": "Pará",
    "PB": "Paraíba",
    "PR": "Paraná",
    "PE": "Pernambuco",
    "PI": "Piauí",
    "RJ": "Rio de Janeiro",
    "RN": "Rio Grande do Norte",
    "RS": "Rio Grande do Sul",
    "RO": "Rondônia",
    "RR": "Roraima",
    "SC": "Santa Catarina",
    "SP": "São Paulo",
    "SE": "Sergipe",
    "TO": "Tocantins",
}
WIND = {
    "N": "norte",
    "S": "sul",
    "E": "leste",
    "W": "oeste",
    "NE": "nordeste",
    "NW": "noroeste",
    "SE": "sudeste",
    "SW": "sudoeste",
    "ENE": "leste-nordeste",
    "ESE": "leste-sudeste",
    "NNE": "norte-nordeste",
    "NNW": "norte-noroeste",
    "SSE": "sul-sudeste",
    "SSW": "sul-sudoeste",
    "WNW": "oeste-noroeste",
    "WSW": "oeste-sudoeste",
}
UNITS = {
    "mm": ("milímetro", "milímetros"),
    "cm": ("centímetro", "centímetros"),
    "km": ("quilômetro", "quilômetros"),
    "kg": ("quilograma", "quilogramas"),
    "g": ("grama", "gramas"),
    "ml": ("mililitro", "mililitros"),
    "l": ("litro", "litros"),
    "kb": ("quilobyte", "quilobytes"),
    "mb": ("megabyte", "megabytes"),
    "gb": ("gigabyte", "gigabytes"),
    "tb": ("terabyte", "terabytes"),
    "ms": ("milissegundo", "milissegundos"),
}


def under_thousand(value: int) -> str:
    if value < 10:
        return DIGITS[value]
    if value < 20:
        return TEENS[value]
    if value < 100:
        ten = value // 10 * 10
        remainder = value % 10
        return TENS[ten] if not remainder else f"{TENS[ten]} e {DIGITS[remainder]}"
    if value == 100:
        return HUNDREDS[100]
    hundred = value // 100 * 100
    remainder = value % 100
    prefix = "cento" if hundred == 100 else HUNDREDS[hundred]
    return prefix if not remainder else f"{prefix} e {under_thousand(remainder)}"


def int_words(value: int) -> str:
    if value < 0:
        return f"menos {int_words(abs(value))}"
    if value < 1000:
        return under_thousand(value)
    for divisor, singular, plural in ((1_000_000_000, "bilhão", "bilhões"), (1_000_000, "milhão", "milhões")):
        if value >= divisor:
            major, remainder = divmod(value, divisor)
            words = f"{int_words(major)} {singular if major == 1 else plural}"
            return words if not remainder else f"{words} e {int_words(remainder)}"
    thousands, remainder = divmod(value, 1000)
    words = "mil" if thousands == 1 else f"{int_words(thousands)} mil"
    return words if not remainder else f"{words} e {int_words(remainder)}"


def split_number(raw: str) -> tuple[str, str, str]:
    cleaned = raw.strip().replace(" ", "").replace("\u00a0", "").replace("\u202f", "")
    sign = ""
    if cleaned.startswith(("+", "-")):
        sign, cleaned = cleaned[0], cleaned[1:]
    if "," in cleaned:
        integer, fraction = cleaned.split(",", 1)
        return sign, integer.replace(".", "") or "0", re.sub(r"\D", "", fraction)
    if "." in cleaned:
        parts = cleaned.split(".")
        if len(parts) > 1 and all(len(part) == 3 for part in parts[1:]):
            return sign, "".join(parts) or "0", ""
        return sign, parts[0] or "0", re.sub(r"\D", "", "".join(parts[1:]))
    return sign, re.sub(r"\D", "", cleaned) or "0", ""


def number_words(raw: str) -> str:
    sign, integer, fraction = split_number(raw)
    words = int_words(int(integer))
    if sign == "-":
        words = f"menos {words}"
    if fraction:
        words = f"{words} vírgula {' '.join(DIGITS[int(digit)] for digit in fraction)}"
    return words


def is_one(raw: str) -> bool:
    sign, integer, fraction = split_number(raw)
    return sign != "-" and int(integer) == 1 and (not fraction or int(fraction) == 0)


def transform(text: str) -> str:
    text = text.replace("\u00a0", " ").replace("\u202f", " ")
    text = re.sub(r"(?<!\w)[~≈]\s*", "aproximadamente ", text)
    text = re.sub(
        r"(?m)^(\s*)(\d{1,2})[.)]\s+",
        lambda m: f"{m.group(1)}- {ORDINALS.get(int(m.group(2)), int_words(int(m.group(2))))}: ",
        text,
    )
    text = re.sub(r"\(([A-Z]{2})\)", lambda m: f"({STATES.get(m.group(1), m.group(1))})", text)
    text = re.sub(
        r"\b(N|S|E|W|NE|NW|SE|SW|ENE|ESE|NNE|NNW|SSE|SSW|WNW|WSW)\b",
        lambda m: WIND.get(m.group(1), m.group(1)),
        text,
    )
    text = remove_repeated_wind_direction(text)
    text = re.sub(
        r"R\$\s*([+-]?(?:\d{1,3}(?:\.\d{3})+|\d+))(?:,(\d{1,2}))?",
        lambda m: currency_words(m.group(1), m.group(2) or ""),
        text,
    )
    text = re.sub(r"\b(\d{1,2})/(\d{1,2})/(\d{2,4})\b", date_words, text)
    text = re.sub(r"\b(\d{1,2}):(\d{2})\b", lambda m: time_words(m.group(1), m.group(2)), text)
    text = re.sub(r"\b(\d{1,2})h(?:(\d{2}))?\b", lambda m: time_words(m.group(1), m.group(2)), text, flags=re.I)
    text = re.sub(
        r"(?<![\w/])([+-]?\d+(?:[,.]\d+)?)\s*(?:°|º)\s*C\s*(?:[-–—‑]|\ba\b|\be\b|\baté\b)\s*([+-]?\d+(?:[,.]\d+)?)\s*(?:°|º)?\s*C\b",
        lambda m: f"{number_words(m.group(1))} a {number_words(m.group(2))} graus Celsius",
        text,
        flags=re.I,
    )
    text = re.sub(r"\bentre ([^,.()\n]+?) a ([^,.()\n]+? graus Celsius)", r"entre \1 e \2", text)
    text = re.sub(r"\be\s+e\b", "e", text, flags=re.I)
    text = re.sub(r"(?<![\w/])([+-]?\d+(?:[,.]\d+)?)\s*(?:°|º)\s*C\b", lambda m: f"{number_words(m.group(1))} graus Celsius", text, flags=re.I)
    text = re.sub(r"(?<![\w/])([+-]?\d+(?:[,.]\d+)?)\s*%", lambda m: f"{number_words(m.group(1))} por cento", text)
    text = re.sub(
        r"(?<![\w/])([+-]?\d+(?:[,.]\d+)?)\s*[-–—‑]\s*([+-]?\d+(?:[,.]\d+)?)\s*km\s*/\s*h\b",
        lambda m: f"{number_words(m.group(1))} a {number_words(m.group(2))} quilômetros por hora",
        text,
        flags=re.I,
    )
    text = re.sub(r"(?<![\w/])([+-]?\d+(?:[,.]\d+)?)\s*km\s*/\s*h\b", lambda m: f"{number_words(m.group(1))} quilômetros por hora", text, flags=re.I)
    text = re.sub(r"(?<![\w/])([+-]?\d+(?:[,.]\d+)?)\s*(mm|cm|km|kg|g|ml|l|kb|mb|gb|tb|ms)\b", unit_words, text, flags=re.I)
    text = re.sub(r"\bkm\s*/\s*h\b", "quilômetros por hora", text, flags=re.I)
    text = re.sub(r"[ \t]+[–—‑-][ \t]+", ", ", text)
    text = re.sub(r"(?<![\w/@#:+/.-])([+-]?\d+(?:[,.]\d+)?)(?![\w/@#:/.-])", lambda m: number_words(m.group(1)), text)
    return text


def remove_repeated_wind_direction(text: str) -> str:
    for label in sorted(set(WIND.values()), key=len, reverse=True):
        label_pattern = re.escape(label).replace(r"\-", r"[-‑]")
        text = re.sub(rf"\b{label_pattern}\s*\({re.escape(label)}\)", label, text, flags=re.I)
    return text


def currency_words(reais_raw: str, cents_raw: str) -> str:
    reais = int(split_number(reais_raw)[1])
    cents = int(cents_raw.ljust(2, "0")[:2]) if cents_raw else 0
    parts = []
    if reais:
        parts.append(f"{int_words(reais)} {'real' if reais == 1 else 'reais'}")
    if cents:
        parts.append(f"{int_words(cents)} {'centavo' if cents == 1 else 'centavos'}")
    return " e ".join(parts) if parts else "zero reais"


def date_words(match: re.Match[str]) -> str:
    day, month, year_raw = int(match.group(1)), int(match.group(2)), match.group(3)
    if not 1 <= day <= 31 or month not in MONTHS:
        return match.group(0)
    year = int(year_raw) + 2000 if len(year_raw) == 2 else int(year_raw)
    return f"{int_words(day)} de {MONTHS[month]} de {int_words(year)}"


def time_words(hour_raw: str, minute_raw: str | None) -> str:
    hour = int(hour_raw)
    if hour > 23:
        return f"{int_words(hour)} horas"
    if minute_raw is None:
        return f"{int_words(hour)} horas"
    minute = int(minute_raw)
    return f"{int_words(hour)} horas" if minute == 0 else f"{int_words(hour)} horas e {int_words(minute)} minutos"


def unit_words(match: re.Match[str]) -> str:
    number, unit = match.group(1), match.group(2).lower()
    singular, plural = UNITS[unit]
    return f"{number_words(number)} {singular if is_one(number) else plural}"


def normalize(text: str) -> str:
    parts = re.split(r"(```.*?```|`[^`\n]+`)", text, flags=re.S)
    return "".join(part if part.startswith("`") else transform(part) for part in parts).strip()


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--":
        text = sys.stdin.read()
    elif len(sys.argv) > 1:
        text = " ".join(sys.argv[1:])
    else:
        text = sys.stdin.read()
    sys.stdout.write(normalize(text))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
