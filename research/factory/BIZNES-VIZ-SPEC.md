# BIZNES-VIZ — обобщение ERP-viz (спека, 2026-07-18)

> Было: «ERP-viz» только для ERP-тем.  
> Стало: **biznes-viz** — узнаваемые бизнес-интерфейсы (KPI, график, таблица,
> дашборд) для **любой** бизнес-темы.  
> База: `VISUAL-LAYERS-2026.md`. Это **3-й вид кадра** (люди / b-roll / viz).  
> ⛔ Не generative image — **код-UI** (React → Remotion).

## 1. Зачем
Зритель (директор 100–500 чел) **узнаёт** «отчёт/Excel/дашборд» без объяснений.
Сильнее абстрактного b-roll «офис» на money/system битах.

## 2. Framework stack (разрешённый, MIT/Apache)

| Слой | Библиотека | Роль |
|------|------------|------|
| KPI cards / layout | **Tremor** (MIT) или тонкий свой | карточки метрик |
| Charts | **Recharts** (MIT) | line/bar/area, animate on mount |
| Heavy charts (later) | ECharts | sparingly |
| Table look | HTML/CSS «spreadsheet» skin (не обязательно Handsontable в рендере) | Excel-узнаваемость |
| Motion | Remotion `interpolate` / `spring` | reveal rows, count-up |
| Brand | dark bg `#0E0E0E` + soft gold `#E8C84A` + Onest/Anton | DNA |

Принцип: **generic** — не логотип Odoo, не скрин чужого SaaS (права).

## 3. Компоненты v1 (минимум)

| id | Имя | Когда ставить | Данные из конфига |
|----|-----|---------------|-------------------|
| `kpi-row` | 3 KPI-карточки | «метрики/результат» | `[{label,value,delta}]` |
| `line-up` | Линейный рост | «рост/динамикa» | `[{t,v}]` + title |
| `sheet` | Таблица 4×5 | «отчёт/хаос в Excel» | headers + rows |
| `compare` | До / После | «было-стало» | left/right KPI |
| `alert` | Красный флаг + цифра | «риск/ложь» | value + caption |

Дозировка: **1 viz на 15–25с** контента max; не каждый бит.

## 4. Конфиг (additive в short JSON)

```json
{
  "viz_map": [
    {
      "start": 12.0,
      "end": 14.2,
      "type": "kpi-row",
      "props": {
        "items": [
          {"label": "Muammo", "value": "50", "tone": "warn"},
          {"label": "Va'da", "value": "0", "tone": "muted"},
          {"label": "Haqiqat", "value": "100", "tone": "gold"}
        ]
      }
    }
  ]
}
```

Интеграция:
- **Option A (предпочт.):** Remotion composition `BiznesViz` в text-layer timeline  
  (тот же webm alpha overlay) — один compositing path.  
- **Option B:** prefab mp4/webm clips в `assets/viz/` — быстрее MVP, хуже data-bind.

Рекомендация: **A** для KPI/line; **B** только если Remotion deps тяжёлые.

## 5. Честность цифр (закон)
Значения на viz = **дословно** из речи / vtt.  
Сказал «3–5» → UI «3–5», не «5». Critic checklist: сверка props ↔ transcript.

## 6. Инженерный план

### Phase 0 — spec (этот файл) ✅
### Phase 1 — prototype stills
- 3 PNG mock (kpi / line / sheet) в brand colors → `assets/mocks/biznes-viz-*.png`  
- Owner eye-check **до** кода в конвейере  

### Phase 2 — Remotion
- `textengine/src/BiznesViz/*.tsx`  
- props из words.json `viz` field  
- unit: render 2s webm alpha  

### Phase 3 — make_short wire
- parse `viz_map` → inject into words payload  
- composite already overlays text layer — viz rides free  

### Phase 4 — shelf
- 5–10 data templates (growth, churn, cost, headcount…)  
- runbook: когда какой type  

## 7. Acceptance
- [ ] 1 short использует 1 kpi-row на money-bit  
- [ ] Нет чужих логотипов / AI images  
- [ ] Цифры = vtt  
- [ ] Safe-zone: viz не лезет под 340px bottom / IG buttons  
- [ ] Self-score ≥8/10 owner or Lead  

## 8. Anti-slop
- Не ставить viz «потому что красиво»  
- Анимация < 400ms ease; hold ≥ 1.0s readable  
- Один акцент gold за план  

## 9. Связь
- `VISUAL-LAYERS-2026.md` · IDEAS-INBOX (ERP-viz expand)  
- LONGFORM overlays (chapter-bar) — соседний слой, не путать  
- Запрет generative: AGENTS  
