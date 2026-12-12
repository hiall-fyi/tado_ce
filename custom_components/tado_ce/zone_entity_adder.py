"""Adds a room's entities to a platform after setup, when Tado lists a room the platform has not built for."""
from __future__ import annotations

from collections.abc import Awaitable, Callable, Collection, Iterable
import inspect
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.core import callback

from .helpers import get_entity_zone_identity, get_entity_zone_ids
from .setup_entry_helpers import register_bridge_devices

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity import Entity
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import TadoConfigEntry, TadoDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

ZoneEntityBuild = Callable[[frozenset[str]], "Iterable[Entity] | Awaitable[Iterable[Entity]]"]


class ZoneEntityAdder:
    """Builds and adds the entities of each room the coordinator lists that this platform has not built for."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: TadoConfigEntry,
        coordinator: TadoDataUpdateCoordinator,
        async_add_entities: AddConfigEntryEntitiesCallback,
        known: Collection[str],
        build: ZoneEntityBuild,
        platform: str,
        update_before_add: bool,
        on_forget: Callable[[str], None] | None,
        on_remove: Callable[[str], None] | None = None,
    ) -> None:
        self._hass = hass
        self._entry = entry
        self._coordinator = coordinator
        self._async_add_entities = async_add_entities
        self._known = set(known)
        self._build = build
        self._platform = platform
        self._update_before_add = update_before_add
        self._on_forget = on_forget
        self._on_remove = on_remove
        self._failed: dict[str, str] = {}
        self._task: Any = None
        self._unsub: Callable[[], None] | None = None

    @property
    def known(self) -> frozenset[str]:
        """Rooms this platform has built or judged to need nothing."""
        return frozenset(self._known)

    def start(self) -> None:
        """Listen to the coordinator and register with it so a dropped room is forgotten."""
        self._unsub = self._coordinator.async_add_listener(self._handle_update)
        self._coordinator.zone_entity_adders.append(self)
        self._entry.async_on_unload(self.stop)

    def stop(self) -> None:
        """Stop listening and leave the coordinator's registry."""
        if self._unsub is not None:
            self._unsub()
            self._unsub = None
        if self._task is not None:
            self._task.cancel()
        if self in self._coordinator.zone_entity_adders:
            self._coordinator.zone_entity_adders.remove(self)

    def forget(self, zone_id: str) -> None:
        """Treat a removed room as unbuilt, so its return is added again."""
        self._failed.pop(zone_id, None)
        if self._on_remove is not None:
            self._on_remove(zone_id)
        self._unbuild(zone_id)

    def _unbuild(self, zone_id: str) -> None:
        if self._on_forget is not None:
            self._on_forget(zone_id)
        self._known.discard(zone_id)

    @callback
    def _handle_update(self) -> None:
        if not (get_entity_zone_ids(self._coordinator.data) - self._known):
            return
        if self._task is not None and not self._task.done():
            return
        self._task = self._entry.async_create_background_task(
            self._hass, self._async_add_new_rooms(), name=f"tado_ce {self._platform} add rooms",
        )

    async def _async_add_new_rooms(self) -> None:
        entities: list[Entity] = []
        added: list[str] = []
        for zone_id in sorted(get_entity_zone_ids(self._coordinator.data) - self._known):
            try:
                built = self._build(frozenset({zone_id}))
                built = list(await built if inspect.isawaitable(built) else built)
            except Exception as err:
                # Broad on purpose: one room failing to build must not stop the other rooms or platforms.
                self._log_failure(zone_id, err)
                continue
            entities.extend(built)
            added.append(zone_id)
        if not added:
            return
        data = self._coordinator.data or {}
        try:
            # Idempotent: registers a bridge no earlier room listed as its own device under the hub.
            register_bridge_devices(
                self._hass, self._entry.entry_id, self._coordinator.home_id, data.get("zones_info") or [], data.get("home_devices"),
            )
            if entities:
                self._async_add_entities(entities, self._update_before_add)
        except Exception as err:
            # Broad on purpose: one platform's failed tail must not stop the other platforms, the rooms are rebuilt next poll.
            for zone_id in added:
                self._unbuild(zone_id)
            self._log_failure(added[0], err)
            self._failed.update(dict.fromkeys(added[1:], self._failed[added[0]]))
            return
        for zone_id in added:
            self._failed.pop(zone_id, None)
        self._known.update(added)
        identity = self._coordinator.entity_zone_identity
        if identity is not None:
            current = get_entity_zone_identity(self._coordinator.data)
            for zone_id in added:
                if zone_id in current:
                    identity.setdefault(zone_id, current[zone_id])
        _LOGGER.info("%s: added %d entity(ies) for new room(s) %s", self._platform, len(entities), ", ".join(added))

    def _log_failure(self, zone_id: str, err: Exception) -> None:
        if self._failed.get(zone_id) == repr(err):
            return
        self._failed[zone_id] = repr(err)
        _LOGGER.warning(
            "%s: could not add the entities of room %s, retrying on the next poll", self._platform, zone_id, exc_info=True,
        )


def start_zone_entity_adder(
    hass: HomeAssistant,
    entry: TadoConfigEntry,
    coordinator: TadoDataUpdateCoordinator,
    async_add_entities: AddConfigEntryEntitiesCallback,
    build: ZoneEntityBuild,
    platform: str,
    built: Iterable[Entity] = (),
    update_before_add: bool = True,
    on_forget: Callable[[str], None] | None = None,
    known_from_data: bool = True,
    on_remove: Callable[[str], None] | None = None,
) -> ZoneEntityAdder:
    """Start adding rooms listed after setup; the rooms listed now count as built unless known_from_data is False; the rooms of the setup entities always count."""
    known = set(get_entity_zone_ids(coordinator.data)) if known_from_data else set()
    known.update(zone_id for entity in built if isinstance(zone_id := getattr(entity, "_zone_id", None), str))
    adder = ZoneEntityAdder(
        hass, entry, coordinator, async_add_entities, known, build, platform, update_before_add, on_forget, on_remove,
    )
    adder.start()
    return adder
