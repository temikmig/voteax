"""Generate benchmark tables and charts from sanitized measurements."""

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path
from statistics import median

from plot import write_plot

TRIAL = re.compile(r"(read|mixed|write-hot|write-uniform|race)-\d+-t\d+\.json")
LABELS = {
    "write-hot": "Запись, 90 % в первый вариант",
    "write-uniform": "Равномерная запись",
    "read": "Чтение",
    "mixed": "Чтение и запись",
    "race": "Повторы и закрытие",
}
NAMES = {
    "write-hot": "Перекос 90 %",
    "write-uniform": "Равномерно",
    "read": "Чтение",
    "mixed": "Общий пик",
}


def run_files(directory: Path) -> list[dict]:
    return [
        json.loads(path.read_text())
        for path in sorted(directory.iterdir())
        if TRIAL.fullmatch(path.name)
    ]


def cell(samples: list[float], precision: int = 1) -> str:
    if not samples:
        return "—"
    value = f"{median(samples):.{precision}f}"
    if len(samples) > 1:
        value += f" ({min(samples):.{precision}f}–{max(samples):.{precision}f})"
    return value


def values(runs: list[dict], part: str, quantile: int) -> list[float]:
    return [
        stats[f"p({quantile})"]
        for run in runs
        if f"p({quantile})" in (stats := run[f"{part}_stats_ms"])
    ]


def aggregate_rates(runs: list[dict]) -> list[float]:
    return [
        run["successful_read_aggregations"] / run["read_window_seconds"]
        for run in runs
        if run.get("read_window_seconds") and "successful_read_aggregations" in run
    ]


def passes(profile: str, runs: list[dict]) -> bool:
    if len(runs) < 3 or not all(
        run["complete"] and run["integrity"]["consistent"] for run in runs
    ):
        return False
    if any(
        not run["attempts"] or run["errors"] / run["attempts"] >= 0.01 for run in runs
    ):
        return False
    if profile != "read":
        post = values(runs, "vote", 95)
        if len(post) != len(runs) or max(post) > 500:
            return False
    if profile in ("read", "mixed"):
        get = values(runs, "read_peak" if profile == "mixed" else "read", 95)
        if len(get) != len(runs) or max(get) > 300:
            return False
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("--out", type=Path, default=Path("load"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    runs = run_files(args.data)
    if not runs:
        raise SystemExit("Нет законченных нагрузочных прогонов")

    groups = defaultdict(list)
    for run in runs:
        groups[run["profile"], run["n"]].append(run)
    stand = json.loads((args.data / "stand.json").read_text())
    if any(
        run["revision"] != stand["revision"] or run["seed"] != stand["seed"]
        for run in runs
    ):
        raise SystemExit("В каталоге смешаны различные ревизии или seed")
    lines = [
        "# Результаты замеров",
        "",
        "k6, FastAPI и PostgreSQL работали отдельными процессами на одном Mac. "
        "По ТЗ k6 запускается на отдельной машине. Эти замеры описывают локальный "
        "стенд в согласованной конфигурации.",
        "",
        f"- Ревизия приложения: `{stand['revision']}`.",
        f"- Система и сеть: {stand['platform']}, {stand['network']}.",
        f"- Машина: {stand.get('hardware_model', '—')}, "
        f"{stand.get('hardware_memory_bytes', 0) / 2**30:g} ГиБ памяти.",
        f"- PostgreSQL: {stand['postgres']}. Процессов API: {stand['app_processes']}.",
        f"- Генератор: {stand['k6']}. Логических CPU: {stand['cpu_count']}.",
        f"- Seed: {stand['seed']}. k6, API и БД работали на одном Mac.",
    ]
    settings = stand.get("postgres_settings")
    if settings:
        formatted = ", ".join(f"`{key}={value}`" for key, value in settings.items())
        lines.append(f"- Параметры PostgreSQL: {formatted}.")
    lines += [
        "",
        "Задержки и скорость чтения приведены как медиана по завершённым прогонам "
        "с диапазоном в скобках. Ошибки, пропуски итераций и расхождения учитываются "
        "по всем сохранённым прогонам, в том числе неполным.",
        "",
        "| Профиль | N | Полных | GET/с | Голосов/с | POST p95, мс | POST p99, мс | "
        "GET p95, мс | Ошибок / попыток | Пропуски | Расхождения |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    incomplete_count = sum(not run["complete"] for run in runs)
    vote_lines: dict[str, dict[int, list[float]]] = defaultdict(dict)
    aggregate_lines: dict[str, dict[int, list[float]]] = defaultdict(dict)
    for (profile, n), candidates in sorted(groups.items()):
        complete = [run for run in candidates if run["complete"]]
        post95 = values(complete, "vote", 95)
        post99 = values(complete, "vote", 99)
        get95 = values(complete, "read_peak" if profile == "mixed" else "read", 95)
        speed = [r["read_rps"] for r in complete if r["read_attempts"]]
        write_speed = [r["vote_rps"] for r in complete if r["vote_attempts"]]
        errors = sum(r["errors"] for r in candidates)
        attempts = sum(r["attempts"] for r in candidates)
        drops = sum(r["dropped"] for r in candidates)
        mismatches = sum(not r["integrity"]["consistent"] for r in candidates)
        error_pct = f" ({errors * 100 / attempts:.2f} %)" if attempts else ""
        lines.append(
            f"| {LABELS[profile]} | {n} | {len(complete)}/{len(candidates)} | "
            f"{cell(speed)} | {cell(write_speed)} | {cell(post95)} | {cell(post99)} | "
            f"{cell(get95)} | "
            f"{errors}/{attempts}{error_pct} | {drops} | {mismatches} |"
        )
        if profile in ("write-uniform", "write-hot"):
            if post95:
                vote_lines[NAMES[profile]][n] = post95
            incomplete_post = values(
                [run for run in candidates if not run["complete"]], "vote", 95
            )
            if incomplete_post:
                vote_lines[NAMES[profile] + " (неполный)"][n] = incomplete_post
        if profile in ("read", "mixed"):
            measured = aggregate_rates(complete)
            if measured:
                aggregate_lines[NAMES[profile]][n] = measured
            incomplete_rates = aggregate_rates(
                [run for run in candidates if not run["complete"]]
            )
            if incomplete_rates:
                aggregate_lines[NAMES[profile] + " (неполный)"][n] = incomplete_rates
    if vote_lines:
        write_plot(
            args.out / "vote-p95.svg",
            title="Задержка записи во время волны",
            x_label="Новых голосов за пять секунд",
            y_label="p95, мс",
            levels=[100, 500, 1000],
            series=vote_lines,
            limit=500,
        )
        lines.extend(["", "![p95 задержки записи](vote-p95.svg)"])
    if aggregate_lines:
        write_plot(
            args.out / "aggregations.svg",
            title="Агрегации результатов в PostgreSQL",
            x_label="Экранов в модели с двухсекундным обновлением",
            y_label="Агрегаций в секунду",
            levels=[100, 500, 1000],
            series=aggregate_lines,
        )
        lines.extend(["", "![Агрегации результатов в секунду](aggregations.svg)"])
        lines.append(
            "Частота рассчитывается по успешно обслуженным запросам сводки "
            "в измерительном окне. На базовом пути каждый такой запрос выполняет "
            "одну SQL-агрегацию. Серии с пометкой «неполный» показывают "
            "наблюдённые частоты при неполной доставке."
        )
    confirmed = [
        n
        for n in (100, 500, 1000)
        if all(
            passes(profile, groups[profile, n])
            for profile in ("write-hot", "write-uniform", "read", "mixed")
        )
    ]
    lines.extend(["", "## Граница проверки", ""])
    lines.append(
        f"Наибольшая ступень, подтвердившая серверные цели во всех четырёх "
        f"профилях за три прогона, — {max(confirmed)}."
        if confirmed
        else "На момент записи отчёта общей подтверждённой серверной ступени нет."
    )
    confirmed_write = [
        n
        for n in (100, 500, 1000)
        if all(
            passes(profile, groups[profile, n])
            for profile in ("write-hot", "write-uniform")
        )
    ]
    if confirmed_write:
        best = max(confirmed_write)
        lines.append(
            f"Отдельная запись без фоновых чтений подтвердила "
            f"{best} голосов за пять секунд ({best // 5} POST/с) "
            "в обоих распределениях."
        )
    lines.append(
        "Задержка проектора измеряется отдельно и не экстраполируется "
        "на остальные ступени."
    )
    incomplete = [run for run in runs if not run["complete"]]
    if incomplete:
        first = min(run["n"] for run in incomplete)
        attempts = sum(run["attempts"] for run in runs)
        errors = sum(run["errors"] for run in runs)
        dropped = sum(run["dropped"] for run in runs)
        lines.extend(
            [
                "",
                f"Всего прогонов {len(runs)}, полных {len(runs) - incomplete_count}, "
                f"неполных {incomplete_count}. k6 пропустил {dropped} итераций. "
                f"Неожиданных ошибок {errors} на {attempts} отправок.",
                "",
                f"Первая ступень с неполным прогоном — N={first}. "
                "Наблюдавшиеся задержки относятся к отправленным запросам "
                "и не подтверждают целевую пропускную способность.",
                "",
                "| Профиль | N | Прогон | GET/с | GET p95, мс | POST p95, мс | "
                "Попыток голосования | Пропуски | Ошибки | "
                "GET 429 / другие 4xx / 5xx / прочие |",
                "| --- |" + " ---: |" * 9,
            ]
        )
        for run in incomplete:
            profile = run["profile"]
            get = values([run], "read_peak" if profile == "mixed" else "read", 95)
            post = values([run], "vote", 95)
            rate = [run["read_rps"]] if run["planned_reads"] else []
            categories = " / ".join(
                str(run.get("read_status_counts", {}).get(key, 0))
                for key in ("429", "other4xx", "5xx", "other")
            )
            lines.append(
                f"| {LABELS[profile]} | {run['n']} | {run['trial']} | "
                f"{cell(rate)} | {cell(get)} | {cell(post)} | {run['vote_attempts']} | "
                f"{run['dropped']} | {run['errors']} | {categories} |"
            )
        lines.append(
            "Категория «прочие» включает запросы без HTTP-ответа и ответы "
            "вне перечисленных групп."
        )
    mixed_telemetry = [
        run
        for run in runs
        if run["profile"] == "mixed"
        and run["complete"]
        and run.get("sql_telemetry_including_warmup")
    ]
    if mixed_telemetry:
        largest = max(run["n"] for run in mixed_telemetry)
        telemetry = [
            run["sql_telemetry_including_warmup"]
            for run in mixed_telemetry
            if run["n"] == largest
        ]
        relative = [
            100 * row["aggregate_exec_ms"] / row["all_exec_ms"]
            for row in telemetry
            if row["all_exec_ms"] > 0
        ]
        observed_calls = cell([row["aggregate_calls"] for row in telemetry], 0)
        lines.extend(
            [
                "",
                "## Работа PostgreSQL",
                "",
                f"В смешанном профиле N={largest} за прогрев и измерение "
                f"`pg_stat_statements` зафиксировал {observed_calls} "
                "вызовов запроса агрегации.",
                f"Доля времени исполнения этого запроса среди всех SQL: "
                f"{cell(relative)} %. Метрика не учитывает ожидание соединения, "
                "обработку HTTP и конкуренцию процессов за ресурсы Mac.",
            ]
        )
    if incomplete:
        observed = [
            run
            for run in incomplete
            if run["n"] == first and run.get("server_telemetry", {}).get("median_db_ms")
        ]
        if observed:
            db = [r["server_telemetry"]["median_db_ms"] for r in observed]
            server = [r["server_telemetry"]["median_server_ms"] for r in observed]
            lines.extend(
                [
                    "",
                    f"На первой неполной ступени медианы запросов сводки в API "
                    f"составили {cell(db)} мс работы с БД и {cell(server)} мс "
                    "всего на сервере. Эти агрегаты включают прогрев. "
                    "Они не выделяют отдельно время ожидания пула и планировщика.",
                ]
            )
        diagnostics = [
            row
            for run in incomplete
            if (row := run.get("sql_telemetry_including_warmup"))
            and row["aggregate_calls"] > 0
        ]
        if diagnostics:
            maximum = max(
                row["aggregate_exec_ms"] / row["aggregate_calls"] for row in diagnostics
            )
            lines.extend(
                [
                    "",
                    "В неполных сериях наибольшее среднее серверное SQL-время "
                    f"агрегации составило {maximum:.3f} мс за вызов. "
                    "Эти данные не подтвердили гипотезу о пределе "
                    "SQL-агрегации, поэтому измеряли базовый вариант без кэша.",
                ]
            )
    verifications = [run["integrity"] for run in runs]
    consistent = sum(row["consistent"] for row in verifications)
    recovered = sum(row.get("recovered_receipts", 0) for row in verifications)
    unresolved = sum(row.get("unresolved_receipts", 0) for row in verifications)
    race = [run for run in runs if run["profile"] == "race"]
    lines.extend(
        [
            "",
            "## Сверка голосов",
            "",
            f"Квитанции, данные БД и публичный итог совпали в {consistent} из "
            f"{len(verifications)} зафиксированных прогонов. "
            f"Число голосов без исходной квитанции, найденных через `/me`, "
            f"составило {recovered}. Число неуточнённых исходов — {unresolved}.",
        ]
    )
    if race:
        conflicts = sum(row["status_counts"].get("vote:409", 0) for row in race)
        repeats = sum(row["status_counts"].get("replay:200", 0) for row in race)
        lines.append(
            f"В отдельной гонке закрытия запросы после закрытия получили "
            f"{conflicts} ожидаемых ответов 409, успешных повторов — {repeats}."
        )
    delay_file = args.data / "screen-delay.json"
    if delay_file.exists():
        browser_stand = json.loads((args.data / "browser-stand.json").read_text())
        if browser_stand["revision"] != stand["revision"]:
            raise SystemExit("Браузерный прогон относится к другой ревизии")
        delay = json.loads(delay_file.read_text())
        traffic = delay["traffic"]
        counts = delay["integrity"]
        lines.extend(
            [
                "",
                "## Задержка проектора",
                "",
                f"Проб: {delay['completed']}. Медиана {delay['medianMs']:.0f} мс, "
                f"p95 {delay['p95Ms']:.0f} мс, максимум {delay['maxMs']:.0f} мс.",
                "Контрольные голоса шли по одному на фоне запланированных 50 GET/с. "
                f"Фактическая частота {traffic['achievedRps']:.2f} GET/с, "
                f"ошибок фоновых чтений {traffic['errors']} из {traffic['requests']}, "
                f"пропусков {traffic['skipped']}.",
                f"Итог сводки {counts['total']} "
                f"при ожидаемых {counts['expected']} голосах.",
            ]
        )
    (args.out / "results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
