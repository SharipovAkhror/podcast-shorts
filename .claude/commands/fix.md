---
description: Режим фикса — движок, шрифты, баги, стиль-профили (не сборка роликов)
---

Ты входишь в **РЕЖИМ `/fix`** проекта podcast-shorts.

**Сразу:** прочитай целиком `FIX.md` в корне репо и следуй ему.
Кратко:
1. `git pull --rebase` + само-проверка `MODELS.md` §0 (зрение + tool-use).
2. Контекст: `STATUS.md` → `research/factory/ENGINE-FIXME.md` → `GOTCHAS.md`
   → при стиле/шрифтах ещё `style/STYLE-PROFILES.md`.
3. Чини P0/P1 движка, шрифты, money-платы, стиль-профили, Remotion.
   **Не** гоняй конвейер роликов — это `/build` (`BUILD.md`).
4. После правок: `smoke_engine.py`, при UI — кадры глазами.
5. Зафиксируй в ENGINE-FIXME + STATUS; `commit` → **`push`**.

Подтверди вход одной короткой формой: роль = инженер `/fix` + 1–2 пункта
из ENGINE-FIXME, которыми займёшься (P0 первыми).
