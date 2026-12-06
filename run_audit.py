import json
from pathlib import Path
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parent


def python_findings(report):
    dependencies = report["dependencies"]
    findings = []
    for package in dependencies:
        # A skipped dependency must not be reported as a clean audit.
        if "skip_reason" in package or "vulns" not in package:
            raise ValueError(f"Не проверен пакет {package.get('name')}: {package}")
        for vulnerability in package["vulns"]:
            fixes = ", ".join(vulnerability["fix_versions"]) or "нет опубликованной версии"
            aliases = ", ".join(vulnerability.get("aliases", []))
            findings.append(
                f"{package['name']} {package['version']} — {vulnerability['id']}"
                f"{f' ({aliases})' if aliases else ''}\n"
                f"  Исправленные версии: {fixes}"
            )
    return findings, f"Проверено Python-пакетов: {len(dependencies)}"


def npm_findings(report):
    if report.get("error"):
        raise ValueError(str(report["error"]))
    vulnerabilities = report["vulnerabilities"]
    counts = report["metadata"]["vulnerabilities"]
    findings = []
    for name, vulnerability in vulnerabilities.items():
        lines = [f"{name} — {vulnerability['severity']}; уязвимый диапазон: {vulnerability['range']}"]
        for advisory in vulnerability["via"]:
            if isinstance(advisory, str):
                lines.append(f"  Через зависимость: {advisory}")
            else:
                lines.append(f"  {advisory['title']}\n  {advisory['url']}")
        fix = vulnerability["fixAvailable"]
        if isinstance(fix, dict):
            lines.append(f"  Исправление: {fix['name']} {fix['version']}")
        else:
            lines.append("  Обновление доступно" if fix else "  Автоматическое исправление недоступно")
        findings.append("\n".join(lines))
    summary = ", ".join(f"{level}: {counts[level]}" for level in ("low", "moderate", "high", "critical"))
    return findings, f"Затронутые npm-пакеты: {counts['total']} ({summary})"


def run_audit(name, command, parse):
    print(f"\n{'=' * 72}\n{name}\n{'=' * 72}", flush=True)
    print("Запрос к базе уязвимостей…", flush=True)
    try:
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
        if result.stderr.strip():
            print(result.stderr.strip(), flush=True)
        try:
            findings, summary = parse(json.loads(result.stdout))
        except (ValueError, KeyError, TypeError) as error:
            if result.stdout.strip():
                print(result.stdout.strip())
            raise ValueError(f"Не получен полный отчёт: {error}") from error
        print(summary)
        for finding in findings:
            print(f"\n{finding}")
        if result.returncode not in (0, 1) or (result.returncode == 1 and not findings):
            raise ValueError(f"Сканер завершился с кодом {result.returncode}")
        if findings:
            print(f"\nНайдены проблемы: {len(findings)}")
            return 1
        print("Известных уязвимостей не найдено.")
        return 0
    except (OSError, ValueError) as error:
        print(f"ОШИБКА ПРОВЕРКИ: {error}", flush=True)
        return 2


def main():
    executable = ROOT / "backend" / ".venv" / (
        "Scripts/python.exe" if sys.platform == "win32" else "bin/python"
    )
    python = str(executable) if executable.is_file() else sys.executable
    npm = shutil.which("npm") or "npm"
    print("Аудит безопасности зависимостей T-Prepare", flush=True)
    print(f"Python: {python}", flush=True)
    print("Проверяются также тестовые зависимости и инструменты разработки.", flush=True)
    checks = [
        ("Python: requirements приложения и тестов",
         [python, "-m", "pip_audit", "-r", str(ROOT / "backend/requirements-test.txt"),
          "--strict", "--progress-spinner", "off", "--format", "json"], python_findings),
        ("Python: фактически установленное окружение",
         [python, "-m", "pip_audit", "--strict", "--progress-spinner", "off", "--format", "json"],
         python_findings),
        ("Frontend: package-lock.json",
         [npm, "audit", "--prefix", str(ROOT / "vue-project"), "--json"], npm_findings),
    ]
    results = [(name, run_audit(name, command, parse)) for name, command, parse in checks]
    print(f"\n{'=' * 72}\nИТОГ АУДИТА\n{'=' * 72}")
    labels = {0: "ЧИСТО", 1: "УЯЗВИМОСТИ", 2: "ОШИБКА"}
    for name, code in results:
        print(f"[{labels[code]}] {name}")
    code = max(code for _, code in results)
    if code == 0:
        print("Все проверки завершены: известных уязвимостей не найдено.")
    elif code == 1:
        print("Обновите затронутые зависимости, повторите аудит и тестирование.")
    else:
        print("Аудит неполный. Проверьте доступ к сети и наличие npm / pip-audit.")
        print("Установка сканера: backend/.venv/bin/python -m pip install -r backend/requirements-audit.txt")
    return code


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nАудит прерван. Полный результат не получен.")
        sys.exit(130)
