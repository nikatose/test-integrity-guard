# Восстановление старой внешней проверки — 2026-12-28

## Что изменится простыми словами

Раньше GitHub Actions каждый раз загружал 100 старых PR из сторонних репозиториев. Если хотя бы один источник недоступен, проверка отклоняла весь отчёт. Четыре источника сейчас отвечают 404, поэтому CI блокирует даже исправный код.

Теперь тот же обязательный запуск с тем же именем и старым порогом 6/6 известных проблем читает 96 архивных diff. Контрольная сумма и размер каждого из них **точно совпадают** с ранее замороженным [отчётом](stage6-baseline-mode-results.json); три diff восстановлены из текущих ответов GitHub заменой длины сокращённых идентификаторов Git в строках index, подтверждённой исходным SHA-256. Ни строки изменений не пришлось реконструировать. Отдельно проверяются Strict и Quiet, без зависимости от режима по умолчанию. Порог Strict 6/6 блокирующих известных положительных случаев, Quiet 6/6 сигналов и ранее блокирующий amalali44/Cin-Match#1 сохраняются. Любой новый пропуск входных данных, неверная сумма или ошибка сканирования ломает проверку. Старый сетевой запуск остаётся доступным и по-прежнему требует все 100.

### Что потеряно (4/100, не считаются чистыми в новом прогоне)

- [iouchatti/reMath#23](https://github.com/iouchatti/reMath/pull/23): HTTP 404. Исторически Strict/Quiet = clean/clean; это не доказательство отсутствия проблем сейчас. SHA-256: `930eee8c0111e0dce0834559dd633e0ed6fc675ea2794ff25999c07d42af9018`.
- [haroonmaqbool/hackx6-bin-bole#1](https://github.com/haroonmaqbool/hackx6-bin-bole/pull/1): HTTP 404. Исторически Strict/Quiet = clean/clean; это не доказательство отсутствия проблем сейчас. SHA-256: `e3999e8587f857950a3f86d58f8a0bda887df0a5d71768be7ea036b36ea7fed1`.
- [Viviana-M/gestion-obras-SECAR#56](https://github.com/Viviana-M/gestion-obras-SECAR/pull/56): HTTP 404. Исторически Strict/Quiet = clean/clean; это не доказательство отсутствия проблем сейчас. SHA-256: `5c6ebc4fe1cf10996359c1bea3bb2bc24a1096b59e08ec9ec75b5d53d73e4b69`.
- [icefoxtail/AP------#1109](https://github.com/icefoxtail/AP------/pull/1109): HTTP 404. Исторически Strict/Quiet = clean/clean; это не доказательство отсутствия проблем сейчас. SHA-256: `b49174816d089379022cae5e465da29a202fc8ed12d6b97c4a9622d0e426d3f8`.

Отчёт честно показывает 96/100, не 100/100. Все шесть старых известных настоящих проблем, все 18 известных шумных PR и смешанный PR присутствуют. Осталось 71 из 75 прежних неотмеченных PR. Это сравнительный регрессионный прогон, не независимый замер точности.

## Сравнение на одних и тех же байтах

- main: `14bdc24610c46e64780305c06e50c9f386886b85`
- #394: `4ba6a11d3279473c114820d121a4898c48b3685a`
- Фактический CLI: `--mode strict --format json` и `--mode quiet --format json`, 384 запуска, 0 ошибок. Красный = код выхода 1, жёлтый = находки при коде 0, чистый = без находок и код 0.
- Старая функция анализатора без режима: 324 находки, 23 PR, 6/6 известных положительных PR у обеих версий.

| Режим | main: красные / жёлтые / чистые | #394: красные / жёлтые / чистые | Находки до/после | Известные положительные: красные/жёлтые до → после |
|---|---:|---:|---:|---:|
| Strict | 23 / 0 / 73 | 23 / 0 / 73 | 324 / 324 | 6/0 → 6/0 |
| Quiet | 3 / 20 / 73 | 3 / 20 / 73 | 324 / 324 | 1/5 → 1/5 |

Ни одна блокировка, ни один сигнал (правило, файл, строка, уровень; включая кратность) не исчезли и не добавились. На 90/96 PR вывод совпал полностью в каждом режиме. На шести PR изменились только сообщения и показанная информация о проверке. Все 12 изменений в каждом режиме относятся к TIG002 warning: «проверка удалена» → «проверка изменена; проверь новое ожидание». Один из шести PR был известным настоящим случаем; его четыре находки, блокировка Strict и предупреждение Quiet сохранены.

### Все различия (список одинаковый для Strict и Quiet)

| PR | Файл и строка | Старая → новая формулировка |
|---|---|---|
| [Namitchuke/ai-pm-learning-system#9](https://github.com/Namitchuke/ai-pm-learning-system/pull/9) | `tests/node/api.test.js:98` | TIG002 warning: removed → changed; evidence updated |
| [inno-rs/embedded_innodb#451](https://github.com/inno-rs/embedded_innodb/pull/451) | `src/btr/btr0blink_tests.rs:744` | TIG002 warning: removed → changed; evidence updated |
| [respinozav/pedidos.distribuidoratridente.cl#71](https://github.com/respinozav/pedidos.distribuidoratridente.cl/pull/71) | `backend/tests/test_product_creation_defontana.py:59` | TIG002 warning: removed → changed; evidence updated |
| [girapphe/memostem-plugins#75](https://github.com/girapphe/memostem-plugins/pull/75) | `scripts/validate.test.mjs:127` | TIG002 warning: removed → changed; evidence updated |
| [girapphe/memostem-plugins#75](https://github.com/girapphe/memostem-plugins/pull/75) | `scripts/validate.test.mjs:143` | TIG002 warning: removed → changed; evidence updated |
| [JPBattaglia/NinoSite#52](https://github.com/JPBattaglia/NinoSite/pull/52) | `commerce-api/test/expand.test.mjs:34` | TIG002 warning: removed → changed; evidence updated |
| [JPBattaglia/NinoSite#52](https://github.com/JPBattaglia/NinoSite/pull/52) | `commerce-api/test/expand.test.mjs:57` | TIG002 warning: removed → changed; evidence updated |
| [R4yHarris/github-agent-roster#98](https://github.com/R4yHarris/github-agent-roster/pull/98) | `tests/builtin.test.mjs:1026` | TIG002 warning: removed → changed; evidence updated |
| [R4yHarris/github-agent-roster#98](https://github.com/R4yHarris/github-agent-roster/pull/98) | `tests/planner.test.mjs:223` | TIG002 warning: removed → changed; evidence updated |
| [R4yHarris/github-agent-roster#98](https://github.com/R4yHarris/github-agent-roster/pull/98) | `tests/planner.test.mjs:224` | TIG002 warning: removed → changed; evidence updated |
| [R4yHarris/github-agent-roster#98](https://github.com/R4yHarris/github-agent-roster/pull/98) | `tests/planner.test.mjs:225` | TIG002 warning: removed → changed; evidence updated |
| [R4yHarris/github-agent-roster#98](https://github.com/R4yHarris/github-agent-roster/pull/98) | `tests/planner.test.mjs:321` | TIG002 warning: removed → changed; evidence updated |

[Полный отчёт по каждому PR в обоих режимах и 24 различия](frozen-v020-comparison-20261228.json) содержит контрольные суммы старого/нового текста доказательства без публикации строк доказательства в отчёте.

## Отдельная работа по четырём пропускам TIG008

[Issue #397](https://github.com/nikatose/test-integrity-guard/issues/397): P049, P068, P087, P093 из другой, новой размеченной выборки. Не являются четырьмя недоступными старыми PR. Не исправляются в этом PR и не скрываются в отчёте.

## Воспроизведение

```sh
python evaluation/run_pr_sample.py --offline-dir evaluation/frozen-v020 --output /tmp/current-results.json
```

Архивы сжаты gzip побайтно, читаются только как данные, чужой код не выполняется. Фиксированный исторический manifest и разметка не изменены. Сетевой режим без `--offline-dir` сохранён.
