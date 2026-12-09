# Професійний Python — лабораторні роботи

Лабораторні роботи з дисципліни «Професійний Python».
**Варіант 12 — «Фінансовий трекер»**: облік фінансових операцій (дата, категорія, сума, тип `income`/`expense`).

Усі роботи розвивають один і той самий проєкт — пакет `finance_tracker` — від консольного застосунку (Lab_01)
до production-ready REST API з Docker і CI/CD (Lab_10).

| № | Тема | Каталог | Тести |
|---|------|---------|-------|
| 1 | Організація професійного Python-проєкту та Git | [Lab_01](Lab_01) | 7 |
| 2 | Структури даних та функціональна декомпозиція | [Lab_02](Lab_02) | 10 |
| 3 | Ітератори, генератори та потокова обробка даних | [Lab_03](Lab_03) | 10 |
| 4 | Професійне ООП та система типів Python | [Lab_04](Lab_04) | 11 |
| 5 | Обробка помилок, файли, серіалізація та конфігурація | [Lab_05](Lab_05) | 14 |
| 6 | Автоматизоване тестування Python-програм | [Lab_06](Lab_06) | 64 (99% coverage) |
| 7 | Робота з базами даних у Python | [Lab_07](Lab_07) | 20 |
| 8 | Мережеве та асинхронне програмування. REST API | [Lab_08](Lab_08) | 26 |
| 9 | Паралельність, багатопроцесність та оптимізація | [Lab_09](Lab_09) | 17 |
| 10 | Production Python: packaging, Docker, CI/CD | [Lab_10](Lab_10) | 26 (89% coverage) |

Кожна лабораторна робота — окремий проєкт зі своїм `pyproject.toml`, `README.md`, тестами
та звітом у каталозі `report/` (`Lab_XX_Oseredchuk.pdf`, `.docx` та `REPORT.md`).

## Швидкий старт

```powershell
python -m venv .venv
.venv\Scripts\activate
cd Lab_01
python -m pip install -e ".[test]"
python -m finance_tracker.main --demo
python -m pytest
```

CI для фінальної версії: [.github/workflows/lab10-ci.yml](.github/workflows/lab10-ci.yml)
(ruff, mypy, pytest, wheel/sdist, Docker build + `/health`).

## Автор

Осередчук Мар'ян, група ФеП-33
