from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import uuid4

import pygame as pg

from py_game.menu.base_menu import Menu
from py_game.network.lobby import HostLobbyController
from py_game.network.enums import LobbyStatus
from py_game.network.decks import reconstruct_remote_deck, serialize_deck_selection
from py_game.network.protocol import MessageType
from py_game.network.session import (
    ConnectionState,
    LanClient,
    LanHost,
    discover_local_ip,
    explain_connection_error,
    hello_payload,
    parse_join_target,
)
from py_game.ui.outlook import draw_outlook, outlook_lines
from utils.database_utils import DBUtil

if TYPE_CHECKING:
    from py_game.game import Game


class LanMenu(Menu):
    """Host/join setup and authoritative LAN lobby."""

    def __init__(self, game: "Game"):
        super().__init__(game)
        self.mode = "root"
        self.selected = 0
        self.message = self.tr("lan_trusted_only")
        self.message_color = self.game.palette.muted
        self.host: LanHost | None = None
        self.client: LanClient | None = None
        self.lobby: HostLobbyController | None = None
        self.remote_lobby: dict | None = None
        self.deck_options = DBUtil().get_all_deck_options()
        self.deck_ids = [deck_id for deck_id, _name in self.deck_options]
        self.deck_index = 0
        self.guest_ready = False
        self.join_host = self.game.settings.last_join_host
        self.local_ip = discover_local_ip()
        self._match_started = False
        self._outlook_key = None
        self._outlook = []

    def _valid_deck(self, deck_id: str) -> bool:
        try:
            deck = DBUtil().load_deck(deck_id)
            return bool(deck and deck.validate())
        except (ValueError, RuntimeError):
            return False

    def _local_deck_descriptor(self, deck_id: str) -> dict:
        deck = DBUtil().load_deck(deck_id)
        return serialize_deck_selection(deck)

    @staticmethod
    def _reconstruct_guest_deck(descriptor: dict):
        return reconstruct_remote_deck(descriptor, DBUtil().load_card)

    def _deck_label(self, deck_id: str | None) -> str:
        if not deck_id:
            return self.tr("lobby_no_valid_decks")
        return next(
            (
                name
                for current_id, name in getattr(self, "deck_options", ())
                if current_id == deck_id
            ),
            deck_id,
        )

    def _rows(self):
        if self.mode == "root":
            return [self.tr("lan_host_game"), self.tr("lan_join_game"), self.tr("back")]
        if self.mode == "join_setup":
            return [
                self.tr("lan_host_address", host=self.join_host),
                self.tr("lan_port_row", port=self.game.settings.lan_port),
                self.tr("lan_connect"),
                self.tr("back"),
            ]
        if self.mode == "host_lobby":
            state = self.lobby.state
            deck = self._deck_label(self.deck_ids[self.deck_index] if self.deck_ids else None)
            ready = state.host.ready
            guest = (
                self.tr("lobby_guest_is_ready" if state.guest.ready else "lobby_guest_not_ready", name=state.guest.name)
                if state.guest
                else self.tr("lobby_waiting_player")
            )
            address = f"{self.local_ip}:{self.host.port if self.host else self.game.settings.lan_port}"
            return [
                self.tr("lobby_host_deck", deck=deck),
                self.tr("lobby_host_ready", answer=self.tr("yes" if ready else "no")),
                self.tr("lan_address_row", address=address),
                self.tr("lobby_guest", guest=guest),
                self.tr("lobby_start_match" if state.can_start else "lobby_waiting_both"),
                self.tr("lan_cancel_lobby"),
            ]
        if self.mode == "guest_lobby":
            deck = self._deck_label(self.deck_ids[self.deck_index] if self.deck_ids else None)
            host = (self.remote_lobby or {}).get("host") or {}
            host_name = host.get("name", self.tr("lobby_default_host"))
            return [
                self.tr("lobby_guest_deck", deck=deck),
                self.tr("lobby_guest_ready", answer=self.tr("yes" if self.guest_ready else "no")),
                self.tr("lobby_host_name", name=host_name),
                self.tr("lobby_host_ready", answer=self.tr("yes" if host.get("ready") else "no")),
                self.tr("lobby_waiting_host"),
                self.tr("lobby_leave"),
            ]
        return [self.tr("lobby_connecting"), self.tr("cancel")]

    def _host_outlook(self):
        """Win chance of host against guest; only the host has both decks' cards."""
        guest_deck = self.lobby.guest_deck if self.lobby else None
        host_id = self.lobby.state.host.deck_id if self.lobby else None
        key = (host_id, id(guest_deck))
        if key != self._outlook_key:
            self._outlook_key = key
            host_deck = DBUtil().load_deck(host_id) if host_id else None
            names = (self.tr("outlook_host"), self.tr("outlook_guest"))
            self._outlook = outlook_lines(self.game, host_deck, guest_deck, names)
        return self._outlook

    def _enabled(self):
        rows = self._rows()
        enabled = [True] * len(rows)
        if self.mode == "host_lobby":
            enabled[3] = False
            enabled[4] = self.lobby.state.can_start
            enabled[0] = bool(self.deck_ids)
            enabled[1] = bool(self.deck_ids)
        elif self.mode == "guest_lobby":
            enabled[2] = False
            enabled[3] = False
            enabled[4] = False
            enabled[0] = bool(self.deck_ids)
            enabled[1] = bool(self.deck_ids)
        elif self.mode == "connecting":
            enabled[0] = False
        return enabled

    def _set_error(self, value: str):
        self.message = self.translate(value)
        self.message_color = self.game.palette.danger

    def _send_host(self, message_type, payload, **metadata) -> bool:
        peer = self.host.peer if self.host else None
        if peer is None:
            return False
        try:
            peer.send(message_type, payload, **metadata)
            return True
        except ConnectionError:
            self._set_error(self.tr("lan_guest_connection_lost"))
            return False

    def _send_client(self, message_type, payload, **metadata) -> bool:
        peer = self.client.peer if self.client else None
        if peer is None:
            self._set_error(self.tr("lan_not_connected"))
            return False
        try:
            peer.send(message_type, payload, **metadata)
            return True
        except ConnectionError:
            self._set_error(self.tr("lan_host_connection_lost"))
            return False

    def _start_host(self):
        self._close_sessions()
        self.host = LanHost(port=self.game.settings.lan_port)
        self.lobby = HostLobbyController(
            self.game.settings.player_name,
            self._valid_deck,
            self._reconstruct_guest_deck,
        )
        try:
            self.host.start()
        except OSError as error:
            self.host = None
            self._set_error(explain_connection_error(str(error)))
            return
        self.mode = "host_lobby"
        self.selected = 0
        self.message = self.tr("lan_share_address", address=f"{self.local_ip}:{self.host.port}")
        self.message_color = self.game.palette.success

    def _connect(self):
        self._close_sessions()
        self.client = LanClient()
        try:
            host, port = parse_join_target(
                self.join_host,
                self.game.settings.lan_port,
            )
            self.join_host = host
            self.game.settings.lan_port = port
            self.client.connect(host, port)
        except (OSError, RuntimeError, ValueError) as error:
            if isinstance(error, ValueError):
                self._set_error(str(error))
            else:
                self._set_error(explain_connection_error(str(error)))
            self.client = None
            return
        self.mode = "connecting"
        self.selected = 1
        self.message = self.tr("lan_connecting_to", address=f"{self.join_host}:{self.game.settings.lan_port}")
        self.message_color = self.game.palette.muted

    def _broadcast_lobby(self):
        if self.lobby:
            self._send_host(MessageType.LOBBY_STATE, self.lobby.state.public_payload())

    def _poll_network(self):
        if self.host:
            for event in self.host.poll():
                if event.kind == "connected":
                    self.message = self.tr("lan_player_connected")
                    self.message_color = self.game.palette.success
                elif event.kind == "message" and event.message:
                    try:
                        response, payload = self.lobby.handle(event.message)
                        self._send_host(
                            response,
                            payload,
                            request_id=event.message.request_id,
                        )
                    except (ValueError, ConnectionError) as error:
                        self._set_error(str(error))
                        self._send_host(
                            MessageType.ERROR,
                            {"message": str(error)},
                            request_id=event.message.request_id,
                        )
                elif event.kind == "error":
                    self._set_error(explain_connection_error(event.detail))
                elif event.kind == "protocol_error":
                    self._set_error(self.tr("protocol_error", detail=self.translate(event.detail)))
                elif event.kind == "disconnected" and self.lobby:
                    self.lobby.state.guest = None
                    self.lobby.state.status = LobbyStatus.WAITING_FOR_PLAYER
                    self.message = self.tr("lan_guest_disconnected")
                    self.message_color = self.game.palette.muted
        if self.client:
            client_events = self.client.poll()
            for event_index, event in enumerate(client_events):
                if event.kind == "connected" and self.client.peer:
                    self._send_client(
                        MessageType.HELLO,
                        hello_payload(self.game.settings.player_name),
                        request_id=uuid4().hex,
                    )
                    self.message = self.tr("lan_handshake")
                elif event.kind == "message" and event.message:
                    if event.message.type == MessageType.START_MATCH.value:
                        # The poll may already contain the first snapshots or
                        # choice request. Put them back before entering the
                        # blocking match UI so no valid action is lost.
                        for pending in client_events[event_index + 1 :]:
                            self.client.events.put(pending)
                        self._handle_client_message(event.message)
                        break
                    self._handle_client_message(event.message)
                elif event.kind == "error":
                    self._set_error(explain_connection_error(event.detail))
                    self.mode = "join_setup"
                    self.selected = 2
                    self.client.close()
                    self.client = None
                    break
                elif event.kind == "protocol_error":
                    self._set_error(self.tr("protocol_error", detail=self.translate(event.detail)))
                    self.mode = "join_setup"
                    self.selected = 2
                    self.client.close()
                    self.client = None
                    break
                elif event.kind == "disconnected" and self.mode != "root":
                    self._set_error(self.tr("lan_host_closed"))
                    self.mode = "join_setup"
                    self.selected = 2
                    self.client.close()
                    self.client = None
                    break

    def _handle_client_message(self, message):
        payload = message.payload or {}
        message_type = MessageType(message.type)
        if message_type in (MessageType.HELLO_ACCEPTED, MessageType.LOBBY_STATE):
            self.remote_lobby = payload
            self.guest_ready = bool((payload.get("guest") or {}).get("ready"))
            self.mode = "guest_lobby"
            self.selected = 0
            self.game.settings.last_join_host = self.join_host
            self.game.settings_store.save(self.game.settings)
            self.message = self.tr("lan_lobby_connected")
            self.message_color = self.game.palette.success
        elif message_type == MessageType.ERROR:
            self._set_error(str(payload.get("message", self.tr("lan_host_rejected"))))
        elif message_type == MessageType.START_MATCH:
            self._match_started = True
            self.game.lan_client_game_loop(self.client, payload)
            self._match_started = False
        elif message_type == MessageType.DISCONNECT:
            self._set_error(str(payload.get("reason", self.tr("lan_host_disconnected"))))
            self.mode = "join_setup"

    def _cycle_deck(self, direction=1):
        if not self.deck_ids:
            self._set_error(self.tr("lan_need_deck_to_join"))
            return
        self.deck_index = (self.deck_index + direction) % len(self.deck_ids)
        deck_id = self.deck_ids[self.deck_index]
        if self.mode == "host_lobby":
            try:
                self.lobby.select_host_deck(deck_id)
                self._broadcast_lobby()
            except ValueError as error:
                self._set_error(str(error))
        elif self.client and self.client.peer:
            try:
                descriptor = self._local_deck_descriptor(deck_id)
            except (ValueError, RuntimeError) as error:
                self._set_error(str(error))
                return
            self.guest_ready = False
            self._send_client(MessageType.SELECT_DECK, {"deck": descriptor})

    def _copy_host_address(self):
        address = f"{self.local_ip}:{self.host.port if self.host else self.game.settings.lan_port}"
        try:
            if not pg.scrap.get_init():
                pg.scrap.init()
            pg.scrap.put(pg.SCRAP_TEXT, address.encode("utf-8") + b"\0")
            self.message = self.tr("lan_copied", address=address)
            self.message_color = self.game.palette.success
        except pg.error:
            self.message = self.tr("lan_address_message", address=address)
            self.message_color = self.game.palette.muted

    def _activate(self, direction=1):
        if self.mode == "root":
            if self.selected == 0:
                self._start_host()
            elif self.selected == 1:
                self.mode = "join_setup"
                self.selected = 0
            else:
                self._leave()
        elif self.mode == "join_setup":
            if self.selected == 0:
                value = self._text_dialog(self.tr("lan_host_prompt"), self.join_host, 253)
                if value and value.strip():
                    self.join_host = value.strip()
            elif self.selected == 1:
                value = self._text_dialog(
                    self.tr("settings_lan_port"),
                    str(self.game.settings.lan_port),
                    5,
                    str.isdigit,
                )
                if value:
                    port = int(value)
                    if 1024 <= port <= 65535:
                        self.game.settings.lan_port = port
                        self.game.settings_store.save(self.game.settings)
                    else:
                        self._set_error(self.tr("lan_port_error"))
            elif self.selected == 2:
                self._connect()
            else:
                self.mode = "root"
                self.selected = 0
        elif self.mode == "connecting":
            if self.selected == 1:
                self._close_sessions()
                self.mode = "join_setup"
                self.selected = 2
        elif self.mode == "host_lobby":
            if self.selected == 0:
                self._cycle_deck(direction)
            elif self.selected == 1:
                try:
                    if not self.lobby.state.host.deck_id and self.deck_ids:
                        self.lobby.select_host_deck(self.deck_ids[self.deck_index])
                    self.lobby.set_host_ready(not self.lobby.state.host.ready)
                    self._broadcast_lobby()
                except ValueError as error:
                    self._set_error(str(error))
            elif self.selected == 2:
                self._copy_host_address()
            elif self.selected == 4 and self.lobby.state.can_start:
                self._start_host_match()
            elif self.selected == 5:
                self._close_sessions()
                self.mode = "root"
                self.selected = 0
        elif self.mode == "guest_lobby":
            if self.selected == 0:
                self._cycle_deck(direction)
            elif self.selected == 1 and self.client and self.client.peer:
                if not ((self.remote_lobby or {}).get("guest") or {}).get("deck_id"):
                    self._set_error(self.tr("lobby_select_deck_first"))
                    return
                self.guest_ready = not self.guest_ready
                self._send_client(MessageType.READY, {"ready": self.guest_ready})
            elif self.selected == 5:
                self._close_sessions()
                self.mode = "root"
                self.selected = 0

    def _start_host_match(self):
        if not self.host or not self.host.peer or not self.lobby.state.can_start:
            return
        if self.lobby.guest_deck is None:
            self.lobby.state.guest.ready = False
            self.lobby._update_status()
            self._set_error(self.tr("lobby_guest_deck_unavailable"))
            self._broadcast_lobby()
            return
        seed = pg.time.get_ticks()
        payload = {
            "match_id": uuid4().hex,
            "seed": seed,
            "starting_player_id": 1 + seed % 2,
            "host_deck_id": self.lobby.state.host.deck_id,
            "guest_deck_id": self.lobby.state.guest.deck_id,
        }
        if not self._send_host(
            MessageType.START_MATCH,
            payload,
            match_id=payload["match_id"],
        ):
            return
        self._match_started = True
        self.game.lan_host_game_loop(self.host, self.lobby, payload)
        self._match_started = False
        self.lobby.state.host.ready = False
        if self.lobby.state.guest:
            self.lobby.state.guest.ready = False
        self._broadcast_lobby()

    def check_input(self):
        rows = self._rows()
        if self.game.BACK_KEY:
            if self.mode == "root":
                self._leave()
            else:
                self._close_sessions()
                self.mode = "root"
                self.selected = 0
            return
        if self.game.UP_KEY:
            self.selected = (self.selected - 1) % len(rows)
        if self.game.DOWN_KEY:
            self.selected = (self.selected + 1) % len(rows)
        if self.game.LEFT_KEY:
            self._activate(-1)
        elif self.game.RIGHT_KEY:
            self._activate(1)
        clicked = self.clicked_button()
        if clicked is not None:
            self.selected = clicked
            self._activate(1)
        elif self.game.START_KEY:
            self._activate(1)

    def _leave(self):
        self._close_sessions()
        self.return_to_previous()

    def _close_sessions(self):
        if self.client:
            self.client.close()
            self.client = None
        if self.host:
            self.host.close()
            self.host = None

    def _subtitle(self):
        subtitles = {
            "root": self.tr("lan_subtitle_root"),
            "join_setup": self.tr("lan_subtitle_join"),
            "connecting": self.tr("lan_subtitle_connecting"),
            "host_lobby": self.tr("lan_subtitle_hosting", address=f"{self.local_ip}:{self.host.port if self.host else self.game.settings.lan_port}"),
            "guest_lobby": self.tr("lan_subtitle_connected", address=f"{self.join_host}:{self.game.settings.lan_port}"),
        }
        return subtitles.get(self.mode, "")

    def display_menu(self):
        self.run_display = True
        while self.run_display and self.game.running:
            self.begin_frame()
            self._poll_network()
            rows = self._rows()
            self.selected = min(self.selected, len(rows) - 1)
            self.build_menu_buttons(
                rows,
                self.selected,
                top_ratio=0.27,
                bottom_ratio=0.82,
                width_ratio=0.68,
                enabled=self._enabled(),
            )
            self.check_input()
            if not self.run_display:
                break
            self.draw_background()
            self.draw_title(self.tr("lan_title"), self._subtitle())
            self.draw_buttons()
            if self.mode == "host_lobby":
                draw_outlook(self.game, self._host_outlook(), self.mid_w, int(self.game.DISPLAY_H * 0.845))
            self.draw_message(self.message, self.message_color)
            self.blit_screen()
        if not self._match_started:
            self._close_sessions()

    def _text_dialog(self, title, initial, max_length, validator=None):
        return self.prompt_text(
            title,
            initial,
            max_length=max_length,
            validator=validator,
        )
