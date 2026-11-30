import json

from endstone import Player
from endstone.form import ActionForm, Dropdown, ModalForm, TextInput

from .db import REWARDS, clean_name
from .i18n import T, lang_of, tr
from .logic import REWARD_COLORS, REWARD_NAMES, REWARD_WORDS, dimension_label, format_time, pid, rname, rword

ADMIN_PERMISSION = "territory.admin"
PAGE_SIZE = 18

ICON_BACK = "textures/items/arrow"
ICON_CANCEL = "textures/ui/cancel"
ICON_CONFIRM = "textures/ui/confirm"
ICON_LIST = "textures/items/book_writable"
ICON_CREATE = "textures/items/map_filled"
ICON_TP = "textures/items/ender_pearl"
ICON_DELETE = "textures/blocks/barrier"
ICON_RENAME = "textures/items/name_tag"
ICON_ADMIN = "textures/ui/permissions_op_crown"
ICON_POINT = "textures/items/map_empty"
ICON_FACTORY = "textures/items/iron_ingot"


def open_menu(plugin, player: Player, on_back=None, page: int = 0) -> None:
    points = _sorted(plugin)
    owned = sum(1 for point in points if point.owner_id == pid(player))
    free = sum(1 for point in points if point.is_free)
    lang = lang_of(player)
    content = tr(player, "ely.territory.menu.info", len(points), free, owned,
                 format_time(plugin.capture_seconds), format_time(plugin.factory_capture_seconds))
    form = ActionForm(title=T("ely.territory.menu.title"), content=content)
    page_points, page, pages = _page(points, page)
    for point in page_points:
        form.add_button(
            f"{_kind(point, lang)}§2{point.name} §8| {plugin.logic.status_line(point, lang)}",
            icon=ICON_POINT,
            on_click=_show_point(plugin, point.id, on_back),
        )
    _add_pager(form, page, pages, lambda p, nxt: open_menu(plugin, p, on_back, nxt))
    if player.has_permission(ADMIN_PERMISSION):
        form.add_button(T("ely.territory.menu.admin"), icon=ICON_ADMIN, on_click=lambda p: open_admin(plugin, p))
    _add_back(form, on_back)
    player.send_form(form)


def open_point(plugin, player: Player, point, on_back=None) -> None:
    people = plugin.logic.occupants(point)
    progress = point.progress.get(pid(player))
    lang = lang_of(player)
    lines = [tr(player, "ely.territory.point.info", point.name, plugin.logic.status_line(point, lang),
                f"{point.min_x} {point.anchor_y} {point.min_z}", dimension_label(point.dimension, lang),
                f"{point.max_x - point.min_x + 1}×{point.max_z - point.min_z + 1}",
                point.owner_name or tr(player, "ely.territory.point.nobody"))]
    if point.reward in REWARDS:
        lines.append(tr(player, "ely.territory.point.factory", f"{REWARD_COLORS[point.reward]}{rname(point.reward, lang)}",
                        plugin.income_period(point.reward)))
    else:
        lines.append(tr(player, "ely.territory.point.balance"))
    if progress is not None and point.owner_id != pid(player):
        left = plugin.capture_seconds_for(point) - progress
        lines.append(tr(player, "ely.territory.point.progress", format_time(left)))
    if len(people) >= 2 and point.owner_id != pid(player):
        lines.append(tr(player, "ely.territory.point.paused"))
    form = ActionForm(title=f"§l{point.name}", content="\n".join(lines))
    form.add_button(T("ely.territory.back"), icon=ICON_BACK, on_click=lambda p: open_menu(plugin, p, on_back))
    player.send_form(form)


def open_admin(plugin, player: Player) -> None:
    if not _admin(plugin, player):
        return
    points = plugin.storage.points
    owned = sum(1 for point in points.values() if not point.is_free)
    form = ActionForm(
        title="§lКерування територіями",
        content=(
            f"§7Точок і заводів: §f{len(points)}§7, зайнятих зараз: §e{owned}§7.\n"
            "§7Станьте на північно-західний кут.\n"
            f"§7Точка: {plugin.size}×{plugin.size}, ресурс на баланс.\n"
            f"§7Завод: {plugin.factory_size}×{plugin.factory_size}, предмети на землю. "
            f"Ліміт: {plugin.factory_caps['iron']} заліза, "
            f"{plugin.factory_caps['gold']} золота, {plugin.factory_caps['diamond']} діамантів."
        ),
    )
    form.add_button("§2Створити точку 10×10", icon=ICON_CREATE, on_click=lambda p: open_create(plugin, p))
    form.add_button("§6Створити завод 20×20", icon=ICON_FACTORY, on_click=lambda p: open_create_factory(plugin, p))
    form.add_button("§1Список точок", icon=ICON_LIST, on_click=lambda p: open_admin_list(plugin, p, 0))
    form.add_button("§8Закрити", icon=ICON_CANCEL)
    player.send_form(form)


def open_create(plugin, player: Player) -> None:
    if not _admin(plugin, player):
        return

    def submit(p: Player, data: str) -> None:
        if not _admin(plugin, p):
            return
        values = _parse(data)
        name = clean_name(values[0] if values else "")
        location = p.location
        min_x, min_z = location.block_x, location.block_z
        max_x = min_x + plugin.size - 1
        max_z = min_z + plugin.size - 1
        anchor_y = location.block_y - 1
        dimension = location.dimension.name
        other = plugin.storage.overlap(dimension, min_x, min_z, max_x, max_z)
        if other is not None:
            p.send_message(f"§cТут уже є точка §f«{other.name}»§c.")
            open_admin(plugin, p)
            return
        point = plugin.storage.create(name, dimension, min_x, min_z, max_x, max_z, anchor_y)
        p.send_message(
            f"§aСтворено §f«{point.name}» §7"
            f"({point.min_x}..{point.max_x}, {point.anchor_y}, {point.min_z}..{point.max_z})."
        )
        plugin.logger.info(f"{p.name} створив територію «{point.name}» (#{point.id})")
        open_admin(plugin, p)

    form = ModalForm(
        title="§lНова точка",
        controls=[TextInput("Назва", "Можна лишити порожнім")],
        on_submit=submit,
        on_close=lambda p: open_admin(plugin, p),
    )
    player.send_form(form)


def open_create_factory(plugin, player: Player) -> None:
    if not _admin(plugin, player):
        return
    options = _factory_options(plugin)
    if not options:
        player.send_message("§cУсі заводи вже створені: 3 залізних, 2 золотих і 1 діамантовий.")
        open_admin(plugin, player)
        return

    def submit(p: Player, data: str) -> None:
        if not _admin(plugin, p):
            return
        current = _factory_options(plugin)
        values = _parse(data)
        if len(values) < 2 or not current:
            p.send_message("§cУсі заводи вже створені.")
            open_admin(plugin, p)
            return
        name = clean_name(values[0] if values else "")
        try:
            index = int(values[1] or 0)
        except (TypeError, ValueError):
            index = 0
        index = min(max(0, index), len(current) - 1)
        reward = current[index][0]
        cap = plugin.factory_caps[reward]
        if plugin.storage.count_reward(reward) >= cap:
            p.send_message(f"§cЛіміт заводів «{REWARD_NAMES[reward]}» вже вичерпано.")
            open_admin(plugin, p)
            return
        location = p.location
        min_x, min_z = location.block_x, location.block_z
        size = plugin.factory_size
        max_x = min_x + size - 1
        max_z = min_z + size - 1
        anchor_y = location.block_y - 1
        dimension = location.dimension.name
        other = plugin.storage.overlap(dimension, min_x, min_z, max_x, max_z)
        if other is not None:
            p.send_message(f"§cТут уже є точка §f«{other.name}»§c.")
            open_admin(plugin, p)
            return
        point = plugin.storage.create(name, dimension, min_x, min_z, max_x, max_z, anchor_y, reward)
        p.send_message(
            f"§aСтворено завод §f«{point.name}» §7({REWARD_NAMES[reward]}, "
            f"{point.min_x}..{point.max_x}, {point.anchor_y}, {point.min_z}..{point.max_z})."
        )
        plugin.logger.info(f"{p.name} створив завод «{point.name}» ({reward}, #{point.id})")
        open_admin(plugin, p)

    form = ModalForm(
        title="§lНовий завод",
        controls=[
            TextInput("Назва", "Можна лишити порожнім"),
            Dropdown("Що падає", [label for _, label in options], 0),
        ],
        on_submit=submit,
        on_close=lambda p: open_admin(plugin, p),
    )
    player.send_form(form)


def open_exchange(plugin, player: Player, point) -> None:
    if point.reward not in REWARDS:
        return
    lang = lang_of(player)
    name = rname(point.reward, lang)
    word = rword(point.reward, lang)
    form = ActionForm(title=T("ely.territory.exchange.title", name),
                      content=tr(player, "ely.territory.exchange.info", point.name, word))
    form.add_button(T("ely.territory.exchange.button", word), icon=ICON_CONFIRM, on_click=lambda p: _deposit(plugin, p, point.id))
    form.add_button(T("ely.territory.close"), icon=ICON_CANCEL)
    player.send_form(form)


def open_admin_list(plugin, player: Player, page: int) -> None:
    if not _admin(plugin, player):
        return
    points = _sorted(plugin)
    form = ActionForm(title="§lТочки", content=f"§7Усього: §f{len(points)}")
    page_points, page, pages = _page(points, page)
    if not points:
        form.content = "§7Точок ще немає."
    for point in page_points:
        owner = point.owner_name or "§aвільна"
        form.add_button(
            f"{_kind(point)}§0{point.name} §8| {owner}",
            icon=ICON_POINT,
            on_click=_manage(plugin, point.id),
        )
    _add_pager(form, page, pages, lambda p, nxt: open_admin_list(plugin, p, nxt))
    form.add_button("§8Назад", icon=ICON_BACK, on_click=lambda p: open_admin(plugin, p))
    player.send_form(form)


def open_manage(plugin, player: Player, point) -> None:
    if not _admin(plugin, player):
        return
    owner = point.owner_name or "§aвільна"
    form = ActionForm(
        title=f"§l{point.name}",
        content=(
            f"§7X: §f{point.min_x}..{point.max_x}  §7Y: §f{point.anchor_y}  "
            f"§7Z: §f{point.min_z}..{point.max_z}\n"
            f"§7Вимір: §f{dimension_label(point.dimension)}\n"
            f"§7Тип: §f{_type_line(point)}\n"
            f"§7Власник: §f{owner}"
        ),
    )
    form.add_button("§5Телепорт", icon=ICON_TP, on_click=lambda p: _teleport(plugin, p, point))
    form.add_button("§3Перейменувати", icon=ICON_RENAME, on_click=lambda p: open_rename(plugin, p, point.id))
    form.add_button("§4Видалити", icon=ICON_DELETE, on_click=lambda p: confirm_delete(plugin, p, point.id))
    form.add_button("§8Назад", icon=ICON_BACK, on_click=lambda p: open_admin_list(plugin, p, 0))
    player.send_form(form)


def _teleport(plugin, player: Player, point) -> None:
    plugin.logic.teleport(player, point)
    current = plugin.storage.points.get(point.id)
    if current is None:
        open_admin(plugin, player)
        return
    open_manage(plugin, player, current)


def open_rename(plugin, player: Player, point_id: int) -> None:
    point = plugin.storage.points.get(point_id)
    if point is None or not _admin(plugin, player):
        return

    def submit(p: Player, data: str) -> None:
        current = plugin.storage.points.get(point_id)
        if current is None or not _admin(plugin, p):
            return
        values = _parse(data)
        name = clean_name(values[0] if values else "")
        if not name:
            p.send_message("§cВкажіть назву.")
            open_manage(plugin, p, current)
            return
        plugin.storage.rename(current, name)
        p.send_message(f"§aТепер точка називається §f«{name}»§a.")
        open_manage(plugin, p, current)

    form = ModalForm(
        title="§lНазва точки",
        controls=[TextInput("Назва", "", point.name)],
        on_submit=submit,
        on_close=lambda p: _reopen_manage(plugin, p, point_id),
    )
    player.send_form(form)


def confirm_delete(plugin, player: Player, point_id: int) -> None:
    point = plugin.storage.points.get(point_id)
    if point is None or not _admin(plugin, player):
        return
    form = ActionForm(title="§lВидалити точку", content=f"§7Видалити §f«{point.name}»§7? Захват на ній зникне.")
    form.add_button("§4Видалити", icon=ICON_CONFIRM, on_click=lambda p: _delete(plugin, p, point_id))
    form.add_button("§8Скасувати", icon=ICON_CANCEL, on_click=lambda p: _reopen_manage(plugin, p, point_id))
    player.send_form(form)


def _delete(plugin, player: Player, point_id: int) -> None:
    point = plugin.storage.points.get(point_id)
    if point is None or not _admin(plugin, player):
        return
    name = point.name
    plugin.logic.forget_npc(point)
    plugin.storage.delete(point)
    player.send_message(f"§aТочку §f«{name}» §aвидалено.")
    plugin.logger.info(f"{player.name} видалив територію «{name}» (#{point_id})")
    open_admin_list(plugin, player, 0)


def _reopen_manage(plugin, player: Player, point_id: int) -> None:
    point = plugin.storage.points.get(point_id)
    if point is None:
        open_admin_list(plugin, player, 0)
        return
    open_manage(plugin, player, point)


def _show_point(plugin, point_id: int, on_back):
    def handler(player: Player) -> None:
        point = plugin.storage.points.get(point_id)
        if point is None:
            player.send_message(tr(player, "ely.territory.gone"))
            open_menu(plugin, player, on_back)
            return
        open_point(plugin, player, point, on_back)

    return handler


def _manage(plugin, point_id: int):
    def handler(player: Player) -> None:
        point = plugin.storage.points.get(point_id)
        if point is None:
            player.send_message("§cЦієї точки вже немає.")
            open_admin_list(plugin, player, 0)
            return
        open_manage(plugin, player, point)

    return handler


def _kind(point, lang: str = "uk") -> str:
    if point.reward not in REWARDS:
        return ""
    return f"{REWARD_COLORS[point.reward]}{rname(point.reward, lang)} §8| "


def _type_line(point) -> str:
    if point.reward not in REWARDS:
        return "точка, ресурс на баланс"
    return f"завод, {REWARD_NAMES[point.reward].lower()} на землю"


def _factory_options(plugin) -> list[tuple[str, str]]:
    options = []
    for reward in REWARDS:
        cap = plugin.factory_caps[reward]
        have = plugin.storage.count_reward(reward)
        if have < cap:
            options.append((reward, f"{REWARD_NAMES[reward]} ({have}/{cap})"))
    return options


def _deposit(plugin, player: Player, point_id: int) -> None:
    point = plugin.storage.points.get(point_id)
    if point is None or point.reward not in REWARDS:
        player.send_message(tr(player, "ely.territory.factory_gone"))
        return
    economy = plugin.logic._economy()
    if economy is None:
        player.send_message(tr(player, "ely.territory.exchange.na"))
        return
    economy.storage.ensure(pid(player), player.name)
    added = economy.deposit(player, only=point.reward)
    amount = int(added.get(point.reward, 0))
    if amount <= 0:
        player.send_message(tr(player, "ely.territory.exchange.none", rword(point.reward, lang_of(player))))
        return
    color = REWARD_COLORS[point.reward]
    player.send_message(tr(player, "ely.territory.exchange.done", f"{color}+{amount} {rword(point.reward, lang_of(player))}"))


def _admin(plugin, player: Player) -> bool:
    if player.has_permission(ADMIN_PERMISSION):
        return True
    player.send_message(tr(player, "ely.territory.no_permission"))
    return False


def _parse(data: str) -> list:
    try:
        values = json.loads(data)
    except (TypeError, ValueError):
        return []
    return values if isinstance(values, list) else []


def _sorted(plugin) -> list:
    return sorted(plugin.storage.points.values(), key=lambda point: point.id)


def _page(points: list, page: int) -> tuple[list, int, int]:
    pages = max(1, (len(points) + PAGE_SIZE - 1) // PAGE_SIZE)
    page = min(max(0, page), pages - 1)
    start = page * PAGE_SIZE
    return points[start : start + PAGE_SIZE], page, pages


def _add_pager(form: ActionForm, page: int, pages: int, go) -> None:
    if pages <= 1:
        return
    if page > 0:
        form.add_button(T("ely.territory.page.prev"), icon=ICON_BACK, on_click=lambda p, nxt=page - 1: go(p, nxt))
    if page + 1 < pages:
        form.add_button(T("ely.territory.page.next", page + 2, pages), icon=ICON_LIST, on_click=lambda p, nxt=page + 1: go(p, nxt))


def _add_back(form: ActionForm, on_back) -> None:
    if on_back is None:
        form.add_button(T("ely.territory.close"), icon=ICON_CANCEL)
        return
    form.add_button(T("ely.territory.back"), icon=ICON_BACK, on_click=on_back)
