# Territory — Elyzium

**English** · [Українська](README.uk.md)

Capturable 10x10 points and 20x20 factories with timers, boss bars, boosters and income.

## Features
- Points pay to the balance, factories drop items
- Factory boosters
- Locator bar waypoints (with elysium-waypoints BP)

## Installation
1. Open **Releases** on the right and download **`endstone_territory-1.0.0-py3-none-any.whl`** from the latest release.
2. Copy the `.whl` file into the `plugins/` folder of your [Endstone](https://github.com/EndstoneMC/endstone) server.
3. Restart the server. In the console you should see `Enabling territory`.

**Requirements:** Endstone 0.11 or newer, Bedrock Dedicated Server 1.26.60+, Python 3.10+.

### Other Elyzium plugins
- **elyzium-economy** — optional, enables extra features

## Commands
| Command | What it does | Usage |
|---|---|---|
| `/territory` | Territory capture | `/territory`<br>`/territory <action: str> [option: str]` |

## Permissions
| Permission | Gives | Default |
|---|---|---|
| `territory.use` | Territory capture menu | everyone |
| `territory.admin` | Create, rename and delete capture points | nobody (grant it) |

Grant permissions with any permission plugin (on Elyzium: [elyzium-ranks](https://github.com/Maxim6321ua/elyzium-ranks), `/rank`).

## Configuration
The default config is `src/endstone_territory/config.toml`; on first start it is copied to `plugins/territory/config.toml` in the server folder (edit it there, then restart). Comments in the file are in Ukrainian. Top-level sections/options: `size`, `capture_seconds`, `income_seconds`, `income_min`, `income_max`, `iron_chance`, `gold_chance`, `diamond_chance`, `notify_cooldown`, `max_owned`, `particle`, `particle_interval`, `particle_radius`, `factory_size`, `factory_capture_seconds`, `factory_iron`, `factory_gold`, `factory_diamond`, `factory_iron_seconds`, `factory_gold_seconds`, `factory_diamond_seconds`, `npc_type`, `booster_block`, `booster_hits`, `booster_multiplier`, `booster_drops`, `waypoints`, `database`.

## Languages
Every text is a lang key `ely.*`: players whose game is in Ukrainian see Ukrainian, everyone else sees English. Server-side texts use the `lang.json` bundled in the wheel. Forms and translatable chat messages are translated by the client, so install the **Elyzium Texts** resource pack — **`elyzium-texts.mcpack`** is attached to every release of this plugin (unzip it into `resource_packs/`, add it to `world_resource_packs.json` and set `texturepack-required=true`; without it players see raw keys like `ely.arena.title`).

## Notes
Factory NPC models are in the **elyzium-leaderboards-pack** (`elyzium-leaderboards-pack.mcaddon` is attached to this plugin's release).

## Building from source
```bash
pip install build
python -m build --wheel   # the wheel appears in dist/
```

## Author & license
Made by **[Maxim6321ua](https://github.com/Maxim6321ua)** — **[Timoxa Craft Studio (TCS)](https://timoxacraft.com)**.

Released under the [MIT License](LICENSE): you may use, change and share this plugin, also on servers with donations, as long as you keep the copyright notice with the author's name. If you fork it or build on it, please credit Timoxa Craft Studio and link back to this repository.

---

## 💬 Community

Beta builds, bug reports and voting on new features:

[![Discord](https://discord.com/api/guilds/1461404933600444530/widget.png?style=banner2)](https://discord.gg/xTBa3JYG8n) [![Telegram](https://timoxacraft.com/live/telegram.png)](https://t.me/addonsmaxim)

[![YouTube](https://timoxacraft.com/live/youtube.png)](https://www.youtube.com/@TimoxaCraftStudio) [![TikTok](https://timoxacraft.com/live/tiktok.png)](https://www.tiktok.com/@timoxacraftstudio)

[![Website](https://timoxacraft.com/live/site.png)](https://timoxacraft.com)

Found a bug or have an idea? Leave a comment — updates are driven by your feedback.

Made by **Timoxa Craft Studio (TCS)** · part of the Elyzium Network plugin set.
