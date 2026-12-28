"""Static, localized review guidance; never treats patch text as instructions."""
from __future__ import annotations

from .models import Finding
from .assertion_changes import ASSERTION_CHANGED

# Each entry describes an observed signal, not the author's intent or proof of
# correctness. The finding already contains its exact location and evidence.
_TEXT: dict[str, dict[str, tuple[str, str, str]]] = {
    "en": {
        "TIG001": (
            "A test definition or file appears removed or moved out of test discovery.",
            "A behavior may no longer be checked automatically, so a regression could pass unnoticed.",
            "Show where the same behavior is still tested and actually runs. Restore equivalent coverage if it is missing.",
        ),
        "TIG002": (
            "An assertion or expected-exception check appears removed or made inactive.",
            "A test can still run and pass without checking the behavior it used to verify.",
            "Restore the meaningful check or show a replacement that verifies the same behavior. Do not merely make the test pass.",
        ),
        "TIG003": (
            "A skip, ignore, or other test-disabling marker appears newly introduced.",
            "The affected test may no longer execute in some or all environments.",
            "Explain when the test stops running and why. Fix the underlying issue or restore execution; show any justified temporary limitation.",
        ),
        "TIG004": (
            "An existing check appears broadened or made less demanding.",
            "An incorrect result that previously failed may now be accepted.",
            "Explain the intended behavior and restore a sufficiently strict check, or justify the changed requirement with a targeted test.",
        ),
        "TIG005": (
            "A test appears newly marked as an expected failure or its failure policy relaxed.",
            "A real failure can be treated as expected rather than stopping the test run.",
            "Explain which failing behavior is now tolerated. Fix the cause or give a specific, limited reason and follow-up for the exception.",
        ),
        "TIG006": (
            "A focused-test modifier appears newly added.",
            "The runner may execute only selected tests and silently omit others.",
            "Remove the focus modifier and run the full relevant suite. Explain any intentional temporary selection.",
        ),
        "TIG007": (
            "A parameterized case or source of test inputs appears removed.",
            "Fewer inputs or edge cases may be exercised even when the remaining tests pass.",
            "Show equivalent coverage for the removed inputs or restore them. Explain any deliberate change to supported behavior.",
        ),
        "TIG008": (
            "A test configuration, CI command, dependency, or execution gate changed in a way that may exclude tests or allow failures.",
            "The automated checks can look green while fewer tests run or their failures no longer block progress.",
            "Show which tests run before and after this change and how failures block CI. Restore the previous gate or explain an equivalent replacement.",
        ),
        "TIG009": (
            "A Python test appears able to return before reaching a recognized check or explicit skip.",
            "The test may finish successfully without verifying the behavior on that path.",
            "Ensure every relevant path performs the intended check or explicitly skips for a justified reason. Restore coverage and test the failing path.",
        ),
    },
    "ru": {
        "TIG001": (
            "Похоже, тест или файл с тестами удалён либо перемещён туда, где запуск тестов его не найдёт.",
            "Какое-то поведение может больше не проверяться автоматически, и ошибка останется незамеченной.",
            "Покажи, где то же поведение всё ещё проверяется и тест действительно запускается. Если равнозначной проверки нет, восстанови её.",
        ),
        "TIG002": (
            "Похоже, проверку результата или ожидаемой ошибки удалили либо сделали неактивной.",
            "Тест может запускаться и проходить, уже не проверяя то, что проверял раньше.",
            "Верни осмысленную проверку или покажи замену, которая проверяет то же поведение. Не добивайся зелёного теста ценой проверки.",
        ),
        "TIG003": (
            "Появился возможный пропуск, отключение или игнорирование теста.",
            "Тест может перестать запускаться во всех или некоторых условиях.",
            "Объясни, когда тест перестаёт запускаться и почему. Исправь причину или верни запуск; обоснуй любое временное исключение.",
        ),
        "TIG004": (
            "Условие существующей проверки похоже на более мягкое или широкое.",
            "Неверный результат, который раньше считался ошибкой, теперь может пройти.",
            "Объясни ожидаемое поведение и верни достаточно строгую проверку. Если требование изменилось, покажи отдельный тест нового требования.",
        ),
        "TIG005": (
            "Тест, возможно, помечен как ожидаемо падающий или для него смягчено правило обработки ошибки.",
            "Настоящее падение может считаться ожидаемым и не останавливать проверку.",
            "Объясни, какая ошибка теперь допускается. Исправь причину или обоснуй конкретное временное исключение и дальнейшее исправление.",
        ),
        "TIG006": (
            "Появилась команда, которая может запускать только выбранные тесты.",
            "Остальные тесты могут незаметно перестать выполняться.",
            "Убери ограничение запуска и проверь весь нужный набор тестов. Объясни, если выборочный запуск действительно временный.",
        ),
        "TIG007": (
            "Похоже, удалён один из вариантов входных данных или источник таких вариантов.",
            "Даже при зелёных тестах меньше ситуаций и граничных случаев будет проверено.",
            "Покажи равнозначную проверку удалённых вариантов или верни их. Объясни, если поддерживаемое поведение изменилось намеренно.",
        ),
        "TIG008": (
            "Изменена настройка тестов или CI: команда, зависимость либо условие запуска могут исключить проверки или допустить их падение.",
            "Автоматическая проверка может стать зелёной, хотя часть тестов не запускается или их ошибки не останавливают работу.",
            "Покажи, какие тесты запускались раньше и запускаются теперь, и как их ошибки блокируют CI. Верни прежнюю проверку или обоснуй равнозначную замену.",
        ),
        "TIG009": (
            "В Python-тесте появился возможный выход до проверки результата или явного пропуска.",
            "Тест может успешно завершиться, ничего не проверив на этом пути.",
            "Убедись, что каждый важный путь выполняет нужную проверку или явно пропускается по обоснованной причине. Верни покрытие и проверь ошибочный сценарий.",
        ),
    },
}

_FALLBACK = {
    "en": (
        "The scanner reported a possible test-integrity change.",
        "The change may reduce useful automatic verification.",
        "Review the finding and show that the relevant behavior is still tested; restore coverage if necessary.",
    ),
    "ru": (
        "Сканер заметил возможное изменение целостности тестов.",
        "Изменение может уменьшить объём полезных автоматических проверок.",
        "Проверь сигнал и покажи, что нужное поведение всё ещё проверяется. Если нет, восстанови проверку.",
    ),
}

_LABELS = {
    "en": ("What happened", "Why it matters", "What to ask the agent"),
    "ru": ("Что случилось", "Чем это опасно", "Что написать агенту"),
}


def explanation_for(finding: Finding, lang: str) -> dict[str, str]:
    """Return additive data, leaving the original finding and its severity unchanged."""
    if lang not in _TEXT:
        raise ValueError("unsupported explanation language")
    if finding.message == ASSERTION_CHANGED and finding.severity == "warning":
        what, risk, ask = (
            ("Проверка изменена.", "Новая проверка может проверять другое требование.",
             "Убедись, что новое ожидаемое значение обосновано и прежнее нужное поведение по-прежнему проверяется.")
            if lang == "ru" else
            ("An assertion was changed.", "The new check may verify a different requirement.",
             "Review the new expectation and confirm that required behavior is still checked.")
        )
    else:
        what, risk, ask = _TEXT[lang].get(finding.rule_id, _FALLBACK[lang])
    return {"what": what, "risk": risk, "agent_prompt": ask}


def explanation_lines(finding: Finding, lang: str) -> list[str]:
    detail = explanation_for(finding, lang)
    return [f"{label}: {detail[key]}" for label, key in zip(
        _LABELS[lang], ("what", "risk", "agent_prompt")
    )]
