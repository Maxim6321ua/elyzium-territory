# Території — Elyzium

[English](README.md) · **Українська**

Точки 10x10 і заводи 20x20 для захоплення: таймери, бос-бари, підсилювачі й дохід.

## Можливості
- Точки платять на баланс, заводи кидають предмети
- Підсилювачі заводів
- Мітки на панелі локатора (з BP elysium-waypoints)

## Встановлення
1. Відкрийте **Releases** праворуч і завантажте **`endstone_territory-1.0.0-py3-none-any.whl`** з останнього релізу.
2. Скопіюйте файл `.whl` у папку `plugins/` вашого сервера [Endstone](https://github.com/EndstoneMC/endstone).
3. Перезапустіть сервер. У консолі має з’явитися `Enabling territory`.

**Вимоги:** Endstone 0.11 або новіший, Bedrock Dedicated Server 1.26.60+, Python 3.10+.

### Інші плагіни Elyzium
- **elyzium-economy** — необов’язково, дає додаткові можливості

## Команди
| Команда | Що робить | Використання |
|---|---|---|
| `/territory` | Захват територій | `/territory`<br>`/territory <action: str> [option: str]` |

## Дозволи
| Дозвіл | Що дає | За замовчуванням |
|---|---|---|
| `territory.use` | Меню захвату територій | усі |
| `territory.admin` | Створення, перейменування і видалення точок захвату | ніхто (видати окремо) |

Дозволи видаються будь-яким плагіном дозволів (на Elyzium — [elyzium-ranks](https://github.com/Maxim6321ua/elyzium-ranks), `/rank`).

## Налаштування
Стандартний конфіг — `src/endstone_territory/config.toml`; під час першого запуску він копіюється в `plugins/territory/config.toml` у папці сервера (правити там, потім перезапуск). Розділи/опції верхнього рівня: `size`, `capture_seconds`, `income_seconds`, `income_min`, `income_max`, `iron_chance`, `gold_chance`, `diamond_chance`, `notify_cooldown`, `max_owned`, `particle`, `particle_interval`, `particle_radius`, `factory_size`, `factory_capture_seconds`, `factory_iron`, `factory_gold`, `factory_diamond`, `factory_iron_seconds`, `factory_gold_seconds`, `factory_diamond_seconds`, `npc_type`, `booster_block`, `booster_hits`, `booster_multiplier`, `booster_drops`, `waypoints`, `database`.

## Мови
Усі тексти — ключі `ely.*`: гравець з українською мовою гри бачить українську, решта — англійську. Серверні тексти беруться з `lang.json`, вшитого у wheel. Форми й перекладні повідомлення чату перекладає клієнт, тож встановіть пак ресурсів **Elyzium Texts** — файл **`elyzium-texts.mcpack`** додано до кожного релізу цього плагіна (розпакуйте в `resource_packs/`, додайте у `world_resource_packs.json` і поставте `texturepack-required=true`; без нього гравці бачитимуть сирі ключі на кшталт `ely.arena.title`).

## Примітки
Моделі NPC заводів — у **elyzium-leaderboards-pack** (`elyzium-leaderboards-pack.mcaddon` додано до релізу цього плагіна).

## Збірка з вихідників
```bash
pip install build
python -m build --wheel   # wheel з’явиться в dist/
```

## Автор і ліцензія
Автор — **[Maxim6321ua](https://github.com/Maxim6321ua)**, **[Timoxa Craft Studio (TCS)](https://timoxacraft.com)**.

Ліцензія [MIT](LICENSE): плагін можна використовувати, змінювати й поширювати, зокрема на серверах з донатом, якщо зберігати повідомлення про авторські права з іменем автора. Якщо робите форк чи свій плагін на основі цього — вкажіть Timoxa Craft Studio і дайте посилання на цей репозиторій.

---

## 💬 Спільнота

Бета-збірки, баг-репорти та голосування за нові функції:

[![Discord](https://discord.com/api/guilds/1461404933600444530/widget.png?style=banner2)](https://discord.gg/xTBa3JYG8n) [![Telegram](https://timoxacraft.com/live/telegram.png)](https://t.me/addonsmaxim)

[![YouTube](https://timoxacraft.com/live/youtube.png)](https://www.youtube.com/@TimoxaCraftStudio) [![TikTok](https://timoxacraft.com/live/tiktok.png)](https://www.tiktok.com/@timoxacraftstudio)

[![Website](https://timoxacraft.com/live/site.png)](https://timoxacraft.com)

Знайшли баг або маєте ідею? Напишіть нам — оновлення виходять завдяки вашим відгукам.

Створено **Timoxa Craft Studio (TCS)** · частина набору плагінів Elyzium Network.
