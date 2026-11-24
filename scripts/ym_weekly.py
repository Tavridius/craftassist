"""Недельное сравнение Яндекс Метрики для stalzone-helper.ru."""
import argparse
from collections import Counter
from datetime import date, timedelta

import ym_dump as ym


SEARCH = "ym:s:lastTrafficSource=='organic'"
VISITS = "ym:s:visits"
BOUNCE = "ym:s:bounceRate"


def report(token, end, metrics, dimension=None, filters=None):
    params = dict(ids=ym.COUNTER, date1=end - timedelta(days=6), date2=end,
                  metrics=",".join(metrics), accuracy="full", limit=10000, lang="ru")
    if dimension:
        params.update(dimensions=dimension, sort=dimension)
    if filters:
        params["filters"] = filters
    rows = []
    while True:
        page = ym.get(ym.STAT, token, offset=len(rows) + 1, **params)
        if "total_rows" not in page:
            raise SystemExit(f"Не удалось получить отчёт за неделю по {end}: {metrics}")
        if page.get("sampled"):
            raise SystemExit(f"Метрика применила выборку за неделю по {end}.")
        rows.extend(page["data"])
        if len(rows) >= page["total_rows"]:
            return rows
        if not page["data"]:
            raise SystemExit("Метрика вернула неполный список строк.")


def breakdown(rows):
    return {row["dimensions"][0]["name"]: row["metrics"] for row in rows}


def sections(pages):
    counts = Counter()
    for path, metrics in pages.items():
        section = "/" + path.strip("/").split("/", 1)[0]
        counts[section] += metrics[0]
    return {section: [count] for section, count in counts.items()}


def print_changes(title, previous, current, limit=None, daily=False):
    print(f"\n{title}")
    print("Ранее   Сейчас  Разница   Строка")
    keys = previous.keys() | current.keys()

    def visits(data, key):
        return data.get(key, [0])[0]

    if daily:
        ordered = sorted(keys)
    else:
        ordered = sorted(keys, key=lambda k: (-abs(visits(current, k) - visits(previous, k)), k))
    for key in ordered[:limit]:
        old, new = visits(previous, key), visits(current, key)
        details = ""
        if key in previous and key in current and len(previous[key]) == 2:
            details = f" (отказы {previous[key][1]:.1f}% → {current[key][1]:.1f}%)"
        print(f"{old:5.0f}  {new:7.0f}  {new-old:+7.0f}   {key}{details}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--to", type=date.fromisoformat, default=date.today() - timedelta(days=1),
                        help="последний день второй недели включительно, по умолчанию вчера")
    args = parser.parse_args()
    if args.to >= date.today():
        parser.error("выберите последний полностью завершившийся день или более раннюю дату")
    ends = (args.to - timedelta(days=7), args.to)
    token = ym.token()

    def pair(metrics, dimension=None, filters=None):
        return [report(token, end, metrics, dimension, filters) for end in ends]

    for label, end in zip(("Ранее", "Сейчас"), ends):
        print(f"{label}: с {end - timedelta(days=6)} по {end}")
    base_metrics = ym.BASE + ["ym:s:pageviews"]
    base = [rows[0]["metrics"] if rows else [0] * len(base_metrics)
            for rows in pair(base_metrics)]
    labels = ("Визиты", "Посетители", "Отказы, %", "Глубина", "Время, с", "Просмотры")
    print("\nПоказатель               Ранее      Сейчас")
    for label, old, new in zip(labels, *base):
        print(f"{label:<20} {old:9.2f}   {new:9.2f}")

    daily = []
    for end, rows in zip(ends, pair([VISITS], "ym:s:date")):
        by_date = breakdown(rows)
        week = {}
        for offset in range(7):
            day = end - timedelta(days=6 - offset)
            label = (day + (args.to - end)).isoformat()
            week[label] = by_date.get(day.isoformat(), [0])
        daily.append(week)
    print_changes("Визиты по дням (дата второй недели)", *daily, daily=True)

    for title, dimension, filters in [
        ("Источники", "ym:s:lastTrafficSource", None),
        ("Поисковые системы", "ym:s:lastSearchEngine", SEARCH),
        ("Новые и вернувшиеся", "ym:s:isNewUser", None),
        ("Устройства", "ym:s:deviceCategory", None),
    ]:
        rows = pair([VISITS, BOUNCE], dimension, filters)
        print_changes(title, *map(breakdown, rows))

    for title, filters in [("Все источники", None), ("Поиск", SEARCH)]:
        pages = list(map(breakdown, pair([VISITS, BOUNCE], "ym:s:startURLPath", filters)))
        print_changes(f"{title}: разделы входа", *map(sections, pages))
        print_changes(f"{title}: страницы входа, 25 крупнейших изменений", *pages, limit=25)

    goals = ym.get(ym.MGMT, token)
    if "goals" not in goals:
        raise SystemExit("Не удалось получить список целей.")
    print("\nЦелевые визиты")
    for goal in goals["goals"]:
        metric = f"ym:s:goal{goal['id']}visits"
        old, new = [rows[0]["metrics"][0] if rows else 0 for rows in pair([metric])]
        print(f"{goal['name']}: {old:.0f} → {new:.0f}")


if __name__ == "__main__":
    main()
