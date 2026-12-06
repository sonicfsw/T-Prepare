#!/usr/bin/env python3
"""Запустить все тесты: python3 run_tests.py (из любой директории)."""

from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parent


def read_results(path):
    """Read only this run's JUnit report, including collection/setup errors."""
    counts = {"passed": 0, "failed": 0, "skipped": 0}
    failures = []
    for case in ET.parse(path).iter("testcase"):
        if case.find("failure") is not None or case.find("error") is not None:
            counts["failed"] += 1
            failures.append(f"{case.get('classname', '')} :: {case.get('name', '')}")
        elif case.find("skipped") is not None:
            counts["skipped"] += 1
        else:
            counts["passed"] += 1
    return counts, failures


def run_suite(name, command, directory, report):
    print(f"\n{'=' * 72}\n{name}\n{'=' * 72}", flush=True)
    started = time.monotonic()
    try:
        code = subprocess.run(command, cwd=directory, check=False).returncode
    except OSError as error:
        print(f"Не удалось запустить: {error}", flush=True)
        code = 1
    try:
        counts, failures = read_results(report)
        if not sum(counts.values()):
            raise ValueError("В отчёте нет тестов")
    except (OSError, ET.ParseError, ValueError) as error:
        print(f"Нет результатов этого набора: {error}", flush=True)
        counts, failures = None, []
    return {
        "name": name,
        "ok": code == 0 and counts is not None and counts["failed"] == 0,
        "code": code,
        "counts": counts,
        "failures": failures,
        "seconds": time.monotonic() - started,
    }


def main():
    python = ROOT / "backend" / ".venv" / (
        "Scripts/python.exe" if sys.platform == "win32" else "bin/python"
    )
    python = str(python) if python.is_file() else sys.executable
    npm = shutil.which("npm") or "npm"
    print("Запускаю все тесты. PASSED / ✓ — прошёл, FAILED / × — ошибка.", flush=True)
    # Unique reports prevent a failed startup from showing an old successful run.
    with TemporaryDirectory(prefix="tprepare-tests-") as temporary:
        backend_report = Path(temporary) / "backend.xml"
        frontend_report = Path(temporary) / "frontend.xml"
        results = [
            run_suite(
                "Сервер: Django (unit + интеграционные)",
                [python, "-m", "pytest", "-v", "--cov", "--cov-report=term-missing",
                 "--cov-report=xml:coverage.xml", "--cov-report=json:coverage.json",
                 f"--junitxml={backend_report}"],
                ROOT / "backend", backend_report,
            ),
            run_suite(
                "Клиент: Vue (сервисы + компоненты + маршруты)",
                [npm, "run", "test:coverage", "--", "--reporter=verbose",
                 "--reporter=junit", f"--outputFile={frontend_report}"],
                ROOT / "vue-project", frontend_report,
            ),
        ]

    print(f"\n{'=' * 72}\nИТОГ\n{'=' * 72}")
    total = {"passed": 0, "failed": 0, "skipped": 0}
    for result in results:
        status = "OK" if result["ok"] else "ОШИБКА"
        print(f"\n[{status}] {result['name']} — {result['seconds']:.1f} с")
        counts = result["counts"]
        if counts is None:
            print("  Результаты недоступны — см. ошибку запуска выше.")
        else:
            print(f"  Прошло: {counts['passed']}; упало: {counts['failed']}; "
                  f"пропущено: {counts['skipped']}")
            for key in total:
                total[key] += counts[key]
        for failure in result["failures"]:
            print(f"  НЕ ПРОШЁЛ: {failure}")
        if result["code"]:
            print(f"  Код завершения: {result['code']} (подробности выше).")
    print(f"\nВсего по полученным отчётам: прошло {total['passed']}, "
          f"упало {total['failed']}, пропущено {total['skipped']}.")
    if all(result["ok"] for result in results):
        print("Все наборы тестов прошли успешно.")
        return 0
    print("Есть ошибки тестов или запуска. Проверьте сообщения выше.")
    print("Зависимости: backend/.venv/bin/python -m pip install -r backend/requirements-test.txt")
    print("             npm --prefix vue-project ci")
    return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nПрогон прерван пользователем; полный результат не получен.")
        sys.exit(130)
