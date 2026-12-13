from __future__ import annotations

import re


class Language:
    """Base interface for user-facing text.

    Translation keys are ordinary class attributes on purpose: adding a new
    language is as small as inheriting EnglishLanguage and overriding fields.
    """

    code = "en"
    name = "English"
    # English messages that modules outside the UI (network, services) write
    # themselves, mapped to this language. Their code stays language-free.
    # A message with {name} parts is a template: "Run {id} is stopped".
    messages: dict[str, str] = {}

    def text(self, key: str, **values) -> str:
        value = getattr(self, key, key.replace("_", " ").title())
        return value.format(**values) if values else value

    def translate(self, message: str) -> str:
        """Translate one of those messages; any other text is returned as it is."""
        if message in self.messages:
            return self.messages[message]
        for pattern, target in self._templates():
            match = pattern.fullmatch(message)
            if match:
                return target.format(**match.groupdict())
        return message

    @classmethod
    def _templates(cls):
        if "_compiled" not in cls.__dict__:
            cls._compiled = [
                (re.compile(re.sub(r"\\\{(\w+)\\\}", r"(?P<\1>.+)", re.escape(source))), target)
                for source, target in cls.messages.items()
                if "{" in source
            ]
        return cls._compiled


class EnglishLanguage(Language):
    code = "en"
    name = "English"

    on = "On"
    off = "Off"
    back = "Back"
    cancel = "Cancel"
    confirm = "Confirm"
    select = "Select"

    main_title = "Dračí zvěsti"
    main_subtitle = (
        "Rumor has it the dragons are coming back. "
        "Time to claim the fame of being a dragon slayer."
    )
    main_play = "Play"
    main_manage_decks = "Manage Decks"
    main_ai_training = "AI Training"
    main_settings = "Settings"
    main_credits = "Credits"
    main_quit = "Quit"
    navigation_hint = "Arrow keys / mouse to navigate  •  Enter to select  •  Esc to go back"

    play_title = "Play"
    play_subtitle = "Choose how you want to play"
    play_local = "Local Match"
    play_lan = "LAN"
    play_online = "Online"
    play_campaign = "Campaign (Not implemented)"
    play_available = "Local, LAN, and relay-backed online play are available"
    campaign_unavailable = "Campaign is not implemented yet"

    counter_results_title = "Counter results"
    matchup_results_title = "Matchup results"
    results_small_sample = "Small sample · a rough guide only"
    review_start_note = "Starting opens the run in the run library."
    training_review_title = "Review training request"
    help_button = "How to read"
    help_title = "How to read these results"
    help_counter = (
        "The win-rate bar compares the selected counter deck with your deck over the games shown, not the whole population.\n"
        "Fewer than 1,000 games is only a rough guide.\n"
        "Picking the best of many candidates flatters it: the top candidate may not stay on top in new games.\n"
        "Run depth shows how much training and testing this run actually did."
    )
    help_matchup = (
        "Each bar is one checkpoint: all games played at that point, with seats swapped so neither deck always moves first.\n"
        "The decks shown are as they are in your database now, not as they were when training started.\n"
        "Learning totals are estimated from the settings. Checkpoint games are fresh test games, not learning games.\n"
        "Fewer than 1,000 games per checkpoint is only a rough guide."
    )
    help_evolution = (
        "Scores are relative: they compare decks inside the same generation. They are not win rates and not absolute quality.\n"
        "A finished run shows the work done, not that the decks improved: the opponents change every generation.\n"
        "A pairing is one deck-against-deck matchup, not a single game.\n"
        "The Cards page counts the decks that contain a card, not how often it was drawn or played."
    )
    local_title = "Local Match"
    local_subtitle = "Choose decks and controllers for both players"
    local_player = "Player {number}"
    local_controller = "Controller"
    local_deck = "Deck"
    local_model = "AI model"
    choose_player_deck = "Choose Player {number} Deck"
    select_deck = "Select deck"
    select_deck_first = "Select a deck first"
    no_trained_model = "No trained model for this composition"
    model_not_used = "Not used"
    start_match = "Start match"
    create_deck_first = "Create a valid deck before starting a match"
    controller_human = "Human"
    controller_random_ai = "Random AI"
    controller_trained_ai = "Trained AI"

    decks_title = "My decks"
    decks_new = "+ New deck"
    decks_search = "Search decks…"
    decks_sort_ascending = "Name A–Z"
    decks_sort_descending = "Name Z–A"
    decks_count = "{count} decks"
    decks_cards = "Cards"
    decks_none = "No decks yet"
    decks_none_found = "No decks found"
    decks_edit = "Edit"
    decks_close = "Close"
    decks_rename = "Rename"
    decks_duplicate = "Duplicate"
    decks_delete = "Delete"
    decks_rename_title = "Rename deck"
    decks_blank_name = "Deck name cannot be blank"
    decks_renamed = "Deck renamed"
    decks_deleted = "Deck deleted"
    decks_load_failed = "Could not load this deck"
    decks_delete_title = "Delete {name}?"
    decks_delete_detail = "This permanently removes the saved deck."

    editor_name_deck = "Name deck"
    editor_advisor = "Advisor"
    editor_save_deck = "Save deck"
    editor_retry = "Retry"
    editor_collection = "Collection"
    editor_deck = "Deck {count}/{max}"
    editor_search_cards = "Search cards…"
    editor_all_colors = "All colors"
    editor_all_powers = "All powers"
    editor_in_deck = "In deck"
    editor_clear = "Clear"
    editor_no_cards = "No cards found"
    editor_add = "Add"
    editor_your_deck = "Your deck"
    editor_inspect = "Inspect selected card"
    editor_deck_advisor = "Deck advisor"
    editor_advisor_label = "Advisor: {name}"
    editor_off = "Off"
    editor_unsaved = "Unsaved changes"
    editor_discard = "Discard"
    editor_save = "Save"
    editor_deck_name = "Deck name"
    editor_saved = "Saved"
    editor_select_card = "Select a card"
    editor_full = "Deck already has {max} cards"
    editor_legendary_limit = "Legendary cards are limited to one"
    editor_copy_limit = "Cards are limited to four copies"
    editor_add_cards = "Add {count} card(s)"
    editor_remove_cards = "Remove {count} card(s)"
    editor_ready = "Ready to play"

    mission_counter_v1 = "Counter evolution (NEAT)"
    mission_counter_v2 = "Counter evolution (SDE)"
    mission_matchup = "Evaluate a matchup"
    mission_deck_v1 = "Deck evolution (NEAT)"
    mission_deck_v2 = "Deck evolution (SDE)"
    training_title = "AI training"
    training_choose_mission = "Choose a mission"
    training_mission = "Mission"
    training_neat_config = "NEAT config"
    training_guide = "Training guide"
    training_run_library = "Open run library"
    training_back_menu = "Back to menu"
    training_custom = "Custom"
    training_quick = "Quick exploratory"
    training_balanced = "Balanced"
    training_deep = "Deep study"
    training_run_summary = "Run summary"
    training_ready_review_upper = "READY TO REVIEW"
    training_review_launch = "Review & launch"
    training_starting = "Starting training…"
    training_persistent = "Persistent learning & validation"
    training_matchup_checkpoints = "Matchup checkpoints"
    training_workload = "Workload & preflight"
    training_controller_memory = "Controller memory"
    training_counter_population = "Counter population"
    training_persists = "Persists across all counters"
    training_direct_compositions = "20 direct compositions"
    training_neat_decks = "20 NEAT-built decks"
    training_simulated_games = "About {count} simulated games"
    training_configure = "Configure {mission}"
    training_run_label = "Run label"
    training_deck = "Deck"
    training_counter_generations = "Counter generations"
    training_controller_generations = "Controller generations"
    training_workers = "Workers"
    training_games_counter = "Games / counter deck"
    training_preset = "Preset"
    training_deck_under_test = "Deck under test"
    training_counter_evolution = "Counter evolution"
    training_controller_learning = "Controller learning"
    training_validation = "Validation"
    training_generations_value = "{count} generations"
    training_persistent_generations = "{count} persistent generations"
    training_games_counter_value = "{count} games/counter"
    training_evaluator_workers = "Evaluator workers"
    training_outer_generations = "Outer generations"
    training_inner_generations = "Inner generations"
    training_rivals_per_generation = "Rival decks per gen"
    training_validation_seed_pairs = "Validation seed pairs"
    training_max_card_level = "Maximum card level"
    training_banned_cards = "Banned cards"
    training_no_banned_cards = "No banned cards"
    training_banned_count = "{count} banned cards"
    training_select_banned = "Select banned cards"
    training_clear_bans = "Clear bans"
    training_done = "Done"
    card_level_starter = "Starter"
    card_level_normal = "Normal"
    card_level_legendary = "Legendary"
    training_seeds = "Seeds"
    training_evolution = "Evolution"
    training_validation_pairs = "Validation pairs"
    training_checkpoint = "Checkpoint"
    training_available = "Pending"
    training_no_runs = "No runs match this name and filters"
    training_status_failed = "failed"
    training_status_paused = "paused"
    training_status_completed = "completed"
    training_status_running = "running"
    training_status_cancelled = "cancelled"
    training_runs_title = "Training Runs"
    training_runs_subtitle = "Active and completed experiments · {count} matches · 10 per page"
    training_view_details = "View details"
    training_open_run = "Open run"
    training_search_name = "Search by name…"
    training_sort_date = "Sort by: Date"
    training_order_desc = "Order: Desc"
    training_order_asc = "Order: Asc"
    training_filter = "Filter"
    training_delete_selected = "Delete selected"
    training_page = "Page {current}/{total}"
    training_run_details = "Run details"
    training_about_title = "About AI Training"
    training_previous = "Previous"
    training_next = "Next"
    training_defaults = "Defaults"
    training_load_named = "Load named"
    training_save_named = "Save named"
    training_apply = "Apply"
    training_deck_builder = "Deck builder"
    training_controller_evaluator = "Controller / evaluator"
    training_overrides_note = "{count} override(s) · Enter edits · Left/Right changes page · encoding dimensions stay locked"
    training_locked = "LOCKED"
    training_in_progress = "Training in progress"
    training_paused = "Training paused"
    training_stopping = "Stopping training"
    training_complete = "Training complete"
    training_failed = "Training did not complete"
    training_partial_available = "Usable partial results are available"
    training_no_partial = "No usable result snapshot is available"
    training_back_runs = "Back to runs"
    training_view_log = "View log"
    training_view_partial = "View partial results"
    training_reported_progress = "REPORTED PROGRESS"
    training_latest_events = "LATEST RUN EVENTS"
    training_time_compute = "TIME AND COMPUTE"
    training_elapsed = "Elapsed"
    training_estimated_remaining = "Estimated remaining"
    training_stopped_generation = "Stopped at generation {done} of {total}"
    training_partial_verified = "Partial evolution evidence verified"
    training_stored_decks = "stored decks"
    training_scored_pairings = "scored pairings"
    training_outer_generations_label = "Outer generations"
    training_pairing_queue = "Current deck-pairing queue"
    training_waiting_events = "Waiting for timestamped trainer events…"
    training_not_reported = "Not reported"
    training_eta_note = "The estimate appears once the trainer reports progress."
    evolution_title = "Deck evolution"
    evolution_run_pulse = "Overview"
    evolution_completed_evidence = "COMPLETED RUN EVIDENCE"
    evolution_generation_work = "WORK PER GENERATION"
    evolution_col_generation = "Generation"
    evolution_col_decks = "Decks"
    evolution_col_distinct = "Distinct"
    evolution_col_pairings = "Pairings"
    evolution_evidence_readiness = "EVIDENCE READINESS"
    evolution_outer_generations = "{done} / {total} outer generations"
    evolution_pairings = "{count} deck pairings played"
    evolution_genome_rows = "Genome rows"
    evolution_matchup_rows = "Outer matchup rows"
    evolution_compositions = "Card compositions"
    evolution_fixed_benchmark = "Fixed benchmark"
    evolution_live_detail = "Live inner-loop detail"
    evolution_recorded = "{count} recorded"
    evolution_scored = "{count} scored"
    evolution_stored_lists = "{count} stored deck lists"
    evolution_not_recorded = "Not recorded"
    evolution_not_streamed = "Not streamed per pairing"
    evolution_completed_run = "Completed run DB {id}"
    evolution_partial_run = "Partial run DB {id} · {status}"
    evolution_navigation = "DECK EVOLUTION"
    evolution_population = "Decks"
    evolution_matchups = "Matchups"
    evolution_composition = "Cards"
    evolution_research = "Notes"
    training_about_pages = (
        (
            "Evolve counter v1",
            "The original NEAT deck builder searches for counters",
            (
                ("Training type", "Choose Evolve deck v1 for the historical NEAT builder or Evolve counter v2 for direct composition evolution."),
                ("Outer optimizer", "A NEAT deck-builder network constructs every counter candidate card by card."),
                ("Run label", "Defaults to mission_preset_YYMMDD-HH_deck_run-ID and remains editable."),
                ("Deck", "Your selected deck stays fixed while a population evolves decks designed to counter it."),
                ("Counter generations", "How many generations of counter-deck candidates survive, mutate, and improve."),
                ("Controller generations", "Both sides keep the same evolving controller populations across every counter generation; progress is not reset between opponents."),
                ("Games per counter", "Use at least 1,000 seat-balanced games for a comparison run. Smaller diagnostics remain exploratory."),
                ("Card pool", "Maximum card level excludes every stronger card; banned cards are removed from all generated counter decks."),
                ("Results", "Overall deck win rate aggregates the final counter population; Top counter is the opponent deck with the highest win rate against your deck."),
            ),
        ),
        (
            "Evolve counter v2",
            "Evolve legal counter-deck compositions directly",
            (
                ("Outer optimizer", "Direct card mutation, crossover, elitism, tournament selection, and random injection replace the NEAT deck builder."),
                ("Deck", "Your selected deck remains fixed; only the opposing deck population evolves."),
                ("Persistent players", "The same subject and counter controller populations continue learning across every counter generation."),
                ("Composition safety", "Every candidate is a unique legal 10-12 card multiset that respects normal and legendary copy limits."),
                ("Card pool", "Maximum card level and the paginated banned-card selector constrain initialization, crossover, and mutation."),
                ("Games per counter", "Use at least 1,000 seat-balanced games for comparison; smaller samples remain exploratory."),
                ("Advanced configuration", "V2 uses NEAT only for controller/evaluator learning, so no deck-builder NEAT tab is shown."),
            ),
        ),
        (
            "Matchup evaluation",
            "Coevolve players for two fixed decks",
            (
                ("Deck A and Deck B", "The two fixed decks whose controllers learn directly against each other."),
                ("Controller generations", "Both player populations evolve together; checkpoint results show how the matchup changes as play improves."),
                ("Games per checkpoint", "Use at least 1,000 seat-balanced holdout games for comparison; smaller checkpoints remain exploratory."),
                ("What it answers", "Use this when you want a direct deck-vs-deck win-rate curve rather than new deck construction."),
                ("Workers", "Parallel match processes; 4 is gentle, 8 balanced, and 12 suits a capable machine."),
            ),
        ),
        (
            "Deck evolution v1",
            "The original NEAT network learns how to construct candidate decks",
            (
                ("Outer optimizer", "A NEAT deck-builder network chooses cards sequentially. Its network genome is selected through the fitness of the deck it constructs."),
                ("Best use", "Keep v1 for historical comparison and experiments about reusable deck-building policies."),
                ("Tradeoff", "Network mutations affect deck construction indirectly and equivalent compositions may be represented by different builder genomes."),
                ("Advanced groups", "V1 exposes separate Deck builder and Controller / evaluator NEAT configurations."),
                ("Card pool", "Maximum card level and banned cards constrain every deck emitted by the NEAT builder."),
            ),
        ),
        (
            "Deck evolution v2",
            "Evolve a broad population of deck compositions without one fixed target",
            (
                ("Seeds", "One seed iterates quickly; four seeds give stronger, more reproducible evidence."),
                ("Outer generations", "Direct composition-evolution cycles; use 1 while tuning and 10 for an initial study."),
                ("Inner generations", "Controller training per candidate deck; 50 is the recommended balance."),
                ("Rival decks per generation", "How many distinct evolved decks each composition faces. More rivals reduce schedule luck but cost more; the value must be even so seats stay balanced."),
                ("Evaluator workers", "Parallel inner matches; choose 8 normally or 12 with ample CPU and RAM."),
                ("Validation seed pairs", "Unseen seat-balanced checks against overfitting; keep 20 for reported results."),
                ("Evolution v2", "Decks are now evolved directly with legal card mutation, crossover, elitism, and strict composition uniqueness. NEAT is used only to train players."),
                ("Card pool", "Maximum card level and banned cards constrain the initial population and every later mutation or crossover."),
                ("Pause and resume", "After the first outer generation, pause rolls back unfinished work to the latest checkpoint. Resume works after closing the game or restarting the OS."),
            ),
        ),
        (
            "Recommended missions",
            "Choose the cost and confidence level you actually need",
            (
                ("Quick smoke test", "10 player generations, 4 workers, 100 evaluation games; exploratory pipeline check."),
                ("Balanced counter lab", "5 counter generations, 40 persistent controller generations, and 1,000 games per candidate."),
                ("Balanced matchup", "40 generations, 8 workers, and 1,000 seat-balanced games per checkpoint."),
                ("Deck-builder rehearsal", "1 outer generation, 50 inner, 12 matches, one seed; catch setup issues."),
                ("Final deck study", "10 outer, 65 inner, 12 matches, four seeds, 20 holdouts; expect a long run."),
                ("Arena sections", "Overview shows live operation; Learning, Evaluation, and Conclusions explain results."),
            ),
        ),
        (
            "NEAT config",
            "Tune evolution only when the mission-level controls are not enough",
            (
                ("Configuration groups", "Deck evolution v1 exposes deck-builder and controller/evaluator networks. Evolve counter v2, Deck evolution v2, and matchup evaluation use NEAT only for controller/evaluator training."),
                ("Pagination", "Each page contains eight parameters. Switch network groups with the tabs and pages with Left/Right or the page buttons."),
                ("Named configurations", "Save a complete mission-specific setup under a name and load it into future runs. Applying a named setup does not alter the project defaults."),
                ("Private job copies", "Every run receives its own validated config files in the run artifact directory, so later edits cannot change an active or historical run."),
                ("Locked dimensions", "Input and output counts are visible but locked because the game-state encoder and legal-action decoder require exact dimensions."),
                ("Safe experimentation", "Change one family of parameters at a time, save a baseline, and compare multiple seeded runs before drawing conclusions."),
            ),
        ),
    )

    match_you = "You"
    match_rival = "Rival"
    match_round = "Round"
    match_mana = "Mana"
    mana_red = "RED"
    mana_blue = "BLUE"
    mana_black = "BLACK"
    match_effects_blocked = "effects blocked"
    match_waiting = "Waiting for the other player"
    match_choose = "Choose"
    match_dragon_battle = "Dragon battle"
    choice_pass = "Play a card or pass for this round"
    choice_play_or_pass = "Choose a card to play, or pass the round"
    choice_card = "Choose a card from your hand"
    choice_position = "Choose a legal board position"
    choice_use_ability = "Use this card's active ability?"
    choice_target = "Choose a legal ability target"
    choice_ability_card = "Choose a card to place beside the commander"
    action_play_card = "Play card · Enter"
    action_play_selected = "Play selected · Enter"
    action_pass_round = "Pass round · P"
    action_place_beside = "Place selected beside · Enter"
    action_skip = "Skip · S"
    action_use_ability = "Use ability · Enter / A"
    battle_continue = "Enter / Space to continue"
    battle_wait_host = "Waiting for the host to continue"
    result_victory = "Victory"
    result_defeat = "Defeat"
    result_draw = "Draw"
    result_return = "Press Enter or click to return to the {destination}"

    settings_title = "Settings"
    settings_subtitle = ""
    settings_auto_save = "Settings are saved automatically"
    settings_saved = "Settings saved"
    settings_language = "Language"
    settings_fullscreen = "Fullscreen"
    settings_resolution = "Resolution"
    settings_volume = "Master volume"
    settings_ai_delay = "AI action delay"
    settings_tooltips = "Tooltips"
    settings_player_name = "Player name"
    settings_lan_port = "LAN port"
    settings_reset = "Reset defaults"
    settings_reset_title = "Reset all settings?"
    settings_reset_detail = "Display, audio, interaction, language, and LAN settings will be reset."
    settings_reset_action = "Reset"
    lan_port_error = "LAN port must be between 1024 and 65535"

    prompt_confirm_cancel = "Enter to confirm  •  Escape to cancel"
    credits_description = "Card game and AI training environment"
    credits_project = "University project developed at UPOL"
    credits_return = "Press Enter, Escape, or click to return"

    yes = "Yes"
    no = "No"
    protocol_error = "Protocol error: {detail}"

    # Lobby rows shared by the LAN and Online menus
    lobby_connecting = "Connecting…"
    lobby_no_valid_decks = "No valid decks"
    lobby_default_host = "Host"
    lobby_host_deck = "Host deck: {deck}"
    lobby_host_ready = "Host ready: {answer}"
    lobby_host_name = "Host: {name}"
    lobby_guest_deck = "Guest deck: {deck}"
    lobby_guest_ready = "Guest ready: {answer}"
    lobby_guest = "Guest: {guest}"
    lobby_guest_is_ready = "{name} — Ready"
    lobby_guest_not_ready = "{name} — Not ready"
    lobby_waiting_player = "Waiting for player…"
    lobby_start_match = "Start match"
    lobby_waiting_both = "Waiting for both players"
    lobby_waiting_host = "Waiting for host to start"
    lobby_leave = "Leave lobby"
    lobby_select_deck_first = "Select a valid deck before becoming ready"
    lobby_guest_deck_unavailable = "The guest deck composition is unavailable; select the deck again"

    lan_title = "LAN Match"
    lan_trusted_only = "LAN play is intended for trusted local networks only"
    lan_subtitle_root = "Host a match or join by IP address"
    lan_subtitle_join = "Enter the host's LAN address and port"
    lan_subtitle_connecting = "This can take a few seconds"
    lan_subtitle_hosting = "Hosting at {address}"
    lan_subtitle_connected = "Connected to {address}"
    lan_host_game = "Host LAN Game"
    lan_join_game = "Join LAN Game"
    lan_host_address = "Host address: {host}"
    lan_port_row = "Port: {port}"
    lan_connect = "Connect"
    lan_address_row = "Address: {address} (copy)"
    lan_cancel_lobby = "Cancel lobby"
    lan_guest_connection_lost = "Guest connection was lost; the host lobby remains open"
    lan_not_connected = "Not connected to a host"
    lan_host_connection_lost = "The host connection was lost; reconnect from the Join screen"
    lan_share_address = "Share {address} with the other player"
    lan_connecting_to = "Connecting to {address}…"
    lan_player_connected = "Player connected; waiting for handshake"
    lan_guest_disconnected = "Guest disconnected; lobby remains open"
    lan_handshake = "Connected; completing handshake…"
    lan_host_closed = "The host closed the LAN session"
    lan_lobby_connected = "Lobby connected"
    lan_host_rejected = "The host rejected the request"
    lan_host_disconnected = "Host disconnected"
    lan_need_deck_to_join = "Create a valid deck before joining a LAN match"
    lan_copied = "Copied {address}"
    lan_address_message = "Address: {address}"
    lan_host_prompt = "Host IP address or name"

    online_title = "Online Match"
    online_connecting_server = "Connecting to the online lobby server…"
    online_subtitle_connecting = "Connecting to {url}"
    online_subtitle_error = "The server could not be reached"
    online_subtitle_browser = "Create a lobby or join an open match"
    online_default_lobby = "Online lobby"
    online_not_connected = "The online server is not connected"
    online_connection_lost = "The online server connection was lost"
    online_retry = "Retry connection"
    online_create_lobby = "Create lobby"
    online_refresh = "Refresh lobby list"
    online_unnamed_lobby = "Lobby"
    online_locked = "[Locked]"
    online_open = "[Open]"
    online_previous_page = "Previous page ({page}/{pages})"
    online_next_page = "Next page ({page}/{pages})"
    online_close_lobby = "Close lobby"
    online_connected = "Connected to the lobby server"
    online_refreshed = "Lobby refreshed"
    online_lobby_created = "Lobby created; waiting for another player"
    online_joined = "Joined lobby; completing player handshake…"
    online_lobby_closed = "The lobby was closed"
    online_request_failed = "Online request failed"
    online_sharing_deck = "Lobby connected; sharing selected deck…"
    online_lobby_ready = "Online lobby ready"
    online_host_disconnected = "The host disconnected"
    online_server_disconnected = "The online server disconnected"
    online_lobby_name_default = "{player}'s lobby"
    online_lobby_name_prompt = "Lobby name"
    online_password_prompt = "Password (empty creates a public lobby)"
    online_creating = "Creating lobby…"
    online_lobby_password = "Lobby password"
    online_joining = "Joining lobby…"
    online_need_deck = "Create a valid deck before playing online"
    online_load_low = "low"
    online_load_medium = "medium"
    online_load_high = "high"
    online_server_status_compact = "Server: {load}"
    online_server_status = "Server {load} • {connected}/{maximum} players • {matches} matches"

    leave = "Leave"
    leave_match_title = "Leave the active match?"
    leave_network_match_title = "Leave the active {label} match?"
    network_match_interrupted = "{label} match interrupted"
    network_connection = "{label} connection"
    match_could_not_continue = "Match could not continue"
    notice_return = "Enter or click to return"
    match_waiting_host = "Waiting for the host"
    quit_training_title = "Training is still running"
    quit_training_stops = "Quitting will stop the UI-owned training process."
    quit_training_kept = "Saved generations and artifacts will remain available."
    quit_training_confirm = "Stop and quit"
    quit_training_more = "{labels} and {count} more"

    card_default_name = "Card"
    card_stats = "ATK {attack}  •  HP {health}"
    card_close_hint = "Click elsewhere to close"
    hint_position = "Left / Right choose a legal slot  •  Enter places the card"
    hint_target = "Left / Right choose a target  •  Enter confirms"
    hint_ability_card = "Left / Right choose a card  •  Enter confirms"
    hint_battle = "Battle resolving step by step • watch the board values"
    hint_leave_escape = "Escape opens leave confirmation"
    interaction_card_placed = "Card placed"
    interaction_slot_unavailable = "That board slot is no longer available"
    interaction_card_committed = "Card committed — placing it on the board"
    interaction_drop_on_slot = "Drop on a highlighted empty board slot"

    handoff_title = "Pass the device"
    handoff_turn = "Player {number}'s turn"
    handoff_hidden = "The board and both hands are hidden during the handoff."
    handoff_ready = "I have the device · Enter"
    handoff_leave_hint = "Escape opens the leave-match confirmation"

    battle_dragon_marker = "DRG"
    battle_hp = "HP {hp} / {maximum}"
    battle_waiting = "Waiting"
    battle_point_you = "POINT FOR YOU"
    battle_point_rival = "POINT FOR RIVAL"
    battle_unfolding = "The battle is unfolding"
    battle_title_default = "DRAGON BATTLE"
    battle_title_reveal = "DRAGON AWAKENS"
    battle_title_dragon_ability = "DRAGON POWER"
    battle_title_versus = "CHALLENGER ENTERS"
    battle_title_impact = "CLASH"
    battle_title_stalemate = "DRAGON ADVANCES"
    battle_title_card_defeated = "CARD ELIMINATED"
    battle_title_dragon_defeated = "DRAGON DEFEATED"
    battle_title_dragon_survived = "DRAGON SURVIVES"
    battle_title_fanatic_tiebreak = "DRAGON FANATIC WINS"
    battle_message_reveal = "{dragon} enters the battle"
    battle_message_versus = "{card} challenges {dragon}"
    battle_message_impact = "{card} and {dragon} exchange blows"
    battle_message_stalemate = "Neither fighter can deal damage; the dragon survives"
    battle_message_card_defeated = "{card} was defeated; board effects recalculate"
    battle_message_dragon_survived = "{dragon} survived the round"

    # Training setup screen
    preset_summary_counter = "{counter} counter · {generations} controller gen"
    preset_summary_matchup = "{generations} gen · {games}/checkpoint"
    preset_summary_evolution = "{outer} outer · {inner} inner gen"
    training_request_incomplete = "Training request is incomplete"
    training_no_decks = "No decks available"
    training_create_deck_first = "Create a deck before configuring player training"
    training_deck_a = "Deck A"
    training_deck_b = "Deck B"
    training_player_deck = "Player deck"
    training_opponent_deck = "Opponent deck"
    training_seed_set = "Seed set"
    training_games_checkpoint = "Games per checkpoint"
    training_games_checkpoint_short = "Games / checkpoint"
    training_seat_balanced_games = "{count} seat-balanced games"
    training_independent_runs = "{count} independent runs"
    training_outer_inner = "{outer} outer / {inner} inner"
    training_outer_inner_dots = "{outer} outer · {inner} inner"
    training_neat_builder_note = "NEAT evolves a deck builder that constructs each candidate."
    training_winrate_checkpoints = "Win-rate checkpoints"
    training_decks_selected = "2 fixed decks selected"
    training_decks_incomplete = "Deck selection incomplete"
    training_matchup = "Matchup"
    training_workload_invalid = "Correct the highlighted settings to calculate workload"
    training_finish_editing = "FINISH EDITING"
    training_fix_settings = "FIX {count} SETTINGS"
    training_advanced_short = "Advanced"
    training_guide_short = "Guide"
    training_runs_short = "Runs"
    training_select_deck_a = "Select Deck A"
    training_select_deck_b = "Select Deck B"
    training_picker_decks = "{count} decks"
    training_card_pool = "Card pool"
    training_persistent_controller_generations = "Persistent controller generations"
    training_counter_optimizer = "Counter optimizer"
    training_optimizer_direct_v2 = "SDE (simple deck evolution)"
    training_optimizer_neat_v1 = "NEAT deck builder"
    training_checkpoints = "Checkpoints"
    training_generations = "Generations"
    training_engine = "Engine"
    training_engine_direct = "20 unique compositions · direct genetic evolution"
    training_engine_neat = "20 NEAT deck-builder genomes · indirect construction"
    training_overrides_count = "{count} override(s)"
    training_project_defaults = "Project defaults"
    training_level_banned = "{level} · {count} banned"
    training_back_settings = "Back to settings"
    training_starting_short = "Starting…"
    training_start = "Start training"
    training_planned_workload = "Planned workload"

    # Training setup validation
    cockpit_must_be_integer = "{label} must be an integer"
    cockpit_range = "Use {minimum}–{maximum}"
    cockpit_even = "Use an even number"
    cockpit_seeds_empty = "Enter one or more comma-separated integers"
    cockpit_seed_integer = "Every seed must be an integer"
    cockpit_label_empty = "Run label cannot be empty"
    cockpit_label_long = "Use at most 64 characters"
    cockpit_create_deck = "Create a deck before training"
    cockpit_select_deck = "Select an existing deck"
    cockpit_select_opponent = "Select an existing opponent deck"
    cockpit_unknown_banned = "Unknown banned card: {card}"
    cockpit_no_capacity = "Card level and bans leave fewer than {count} legal deck slots"

    # Planned workload text
    workload_exploratory = "Exploratory · "
    workload_counter_generations = "{count} persistent counter-deck generations · {candidates}"
    workload_candidates_direct = "20 direct composition candidates each"
    workload_candidates_neat = "up to 20 NEAT-built legal candidates each"
    workload_controller_generations = "{count} persistent controller generations · about {games} learning games"
    workload_validation_games = "{each} validation games per candidate · {total} counter tests"
    workload_counter_note = "Planned validation assumes all 20 generated decks are legal; 1,000 games per candidate is the comparison target."
    workload_matchup_populations = "Two controller populations coevolve for {generations} generations · about {games} paired-seat learning games"
    workload_matchup_checkpoints = "{count} win-rate checkpoints · {games} seat-balanced evaluation games"
    workload_matchup_workers = "{workers} workers · checkpoints at generations {generations}"
    workload_matchup_note = "1,000 games per checkpoint is the comparison target; workload is not an ETA or certainty guarantee."
    workload_evolution_headline = "{count} outer matchups plus nested controller training"
    workload_evolution_seeds = "{seeds} seed run(s) · {outer} outer generations"
    workload_v2_compositions = "20 unique legal compositions per generation · direct crossover and mutation"
    workload_v2_controller = "{count} controller generations per distinct deck matchup"
    workload_v2_rivals = "Each composition faces up to {matches} rivals · {pairs} holdout pairs"
    workload_v1_genomes = "20 NEAT deck-builder genomes construct candidate decks per generation"
    workload_v1_controller = "{count} controller generations per generated-deck matchup"
    workload_v1_rivals = "Each builder faces up to {matches} rivals · {pairs} holdout pairs"
    workload_evolution_note = "Deck evolution is substantially more expensive than player-controller training."

    # Result screens (counter, matchup) shared
    training_gen_progress = "GEN {done}/{total}"
    training_run_default = "Training run"
    training_run_depth = "RUN DEPTH"
    training_controller_populations = "Controller populations"
    training_stop = "Stop training"
    training_adopt_selected = "Adopt selected deck"
    unavailable = "Unavailable"

    # Matchup results screen
    matchup_deck_heading = "DECK {side}"
    matchup_deck_default = "Deck {side}"
    matchup_id_unavailable = "unavailable"
    matchup_composition_unavailable = "Composition unavailable"
    matchup_no_cards = "No cards in the current saved deck"
    matchup_fixed_decks = "THE TWO FIXED DECKS"
    matchup_gen_games = "Gen {generation} · {games} games"
    matchup_cell_draw = "Draw {count} · {rate}%"
    matchup_checkpoints_title = "SEAT-BALANCED CHECKPOINT OUTCOMES"
    matchup_evaluation_pending = "Evaluation pending · no checkpoint summary yet"
    matchup_no_readable = "No readable checkpoint evidence"
    matchup_next_checkpoint = "Next planned checkpoint: generation {generation} · pending"
    matchup_final_reading = "FINAL READING"
    matchup_final_pending = "Final checkpoint pending"
    matchup_final_note = "Only a valid checkpoint at the requested final generation is treated as final."
    matchup_generation_games = "Generation {generation} · {games} games"
    matchup_rate_a = "Deck A · {rate}% ({wins}/{games})"
    matchup_rate_b = "Deck B · {rate}% ({wins}/{games})"
    matchup_rate_draws = "Draws · {rate}% ({wins}/{games})"
    matchup_change = "Deck A: {change} points from gen 1"
    matchup_fact_populations_value = "2 evolving"
    matchup_fact_genomes = "Genomes / pop / gen"
    matchup_fact_games_genome = "Learning games / genome / gen"
    matchup_fact_distinct = "Distinct learning games / gen"
    matchup_fact_complete = "Learning gens complete"
    matchup_fact_plan = "Checkpoint plan (games)"
    matchup_fact_evidence = "Checkpoint evidence"
    matchup_value_evidence = "{count} · {games} games"
    matchup_fact_learning_workload = "Learning workload"
    matchup_fact_evaluation_workload = "Evaluation workload"
    matchup_fact_overall_workload = "Overall workload"
    matchup_fact_completed = "Completed estimate"
    matchup_value_planned_approx = "~{count} planned"
    matchup_value_planned = "{count} planned"
    matchup_value_games_approx = "~{count} games"
    matchup_loading = "Loading matchup evidence…"

    # Counter results screen
    counter_run_source = "Counter run · {name}"
    counter_cards_distinct = "{total} cards · {distinct} distinct"
    counter_composition_missing = "Saved composition is unavailable. No current database deck has been substituted."
    counter_composition_comparison = "COMPOSITION COMPARISON"
    counter_label_counter = "Counter"
    counter_label_subject = "Selected deck"
    counter_head_to_head = "HEAD-TO-HEAD RESULT"
    counter_run = "Run · {identity}"
    counter_none_evaluated = "No counter decks evaluated yet"
    counter_first_set = "The first genuine candidate set appears after a counter generation completes."
    counter_result_unavailable_issue = "Result unavailable: {issue}"
    counter_win_rate = "Counter win rate {rate}% · vs {deck}"
    counter_games_line = "{deck} · {games} seat-balanced games"
    counter_tally = "Counter {counter}  ·  Draws {draws}  ·  {subject} {subject_wins}"
    counter_value_populations = "2 × {size} · ~{games} learning games/gen"
    counter_fact_candidates = "Final legal candidates"
    counter_value_candidates = "{actual} actual · {configured} configured pop"
    counter_fact_validation = "Validation work"
    counter_value_validation = "{recorded} recorded / {planned} planned"
    counter_fact_simulations = "Overall simulations"
    counter_pooled = "Pooled final population: counters {counter}, draws {draws}, subject {subject}"
    counter_candidates_title = "FINAL-GENERATION COUNTER CANDIDATES"
    counter_no_candidates = "No legal candidates recorded yet"
    counter_candidate_rate = "{rate}% · {games} games"
    counter_result_unavailable = "Result unavailable"
    counter_shares = "Shares {count} card copies"
    counter_absent = "{count} selected-deck copies absent"
    counter_no_comparison = "No evaluated counter is available for comparison"
    counter_none_selected = "No counter selected"
    counter_your_deck = "YOUR SELECTED DECK"
    counter_saved_snapshot = "saved training snapshot"
    counter_selected_counter = "SELECTED COUNTER"
    counter_generated_snapshot = "generated snapshot"
    counter_loading = "Loading counter evidence…"

    # Deck evolution results and adoption
    evolution_run_source = "Evolution run DB {id} · {name}"
    evolution_adopt_only_completed = "Decks can be adopted only from completed results"
    adopt_receipt_title = "DECK ADDED TO MY DECKS"
    adopt_receipt_id = "Fresh user deck ID: {id}"
    adopt_receipt_composition = "Exact composition preserved: {count} cards"
    adopt_receipt_source = "Original source remains unchanged: {source}"
    adopt_receipt_classification = "Classification verified: My deck · not AI-generated"
    adopt_receipt_ai = "Trained AI adopted for this exact composition"
    adopt_receipt_no_ai = "No compatible trained AI was available for this source"
    adopt_back_results = "Back to results"
    adopt_open_editor = "Open in deck editor"
    adopt_save_title = "SAVE A COPY TO MY DECKS"
    adopt_source_unchanged = "The generated training source stays unchanged."
    adopt_new_name = "New deck name"
    adopt_source = "Source: {source}"
    adopt_composition = "Composition: {count} cards · exact IDs and copy counts"
    adopt_save_with_ai = "Save deck + trained AI"
    adopt_save = "Save as my deck"
    adopt_open_existing = "Open existing deck"
    evolution_all_generations = "All generations"
    evolution_generation_n = "Generation {number}"
    evolution_filter_value = "Filter: {name}"
    training_adopt = "Adopt"
    evolution_run_db = "RUN DB {id}"
    evolution_no_generation_rows = "No generation rows"
    evolution_limitations = "HISTORICAL DATA LIMITATIONS"
    evolution_score_range = "SCORE RANGE BY GENERATION"
    evolution_insufficient_history = "Insufficient generation history"
    evolution_generated_decks = "GENERATED DECKS"
    evolution_filter_all = "all generations"
    evolution_filter_generation = "generation {number}"
    evolution_decks_stored = "{count} stored · {filter} · F changes filter"
    evolution_unscored = "unscored"
    evolution_relative = "{score} relative"
    evolution_selected_composition = "SELECTED DECK COMPOSITION"
    evolution_no_deck_selected = "No generated deck selected"
    evolution_selected_detail = "{name} · generation {generation} · exact stored card IDs"
    evolution_no_composition = "No recoverable card composition was stored for this historical deck. Adoption is disabled."
    evolution_local_matchups = "LOCAL MATCHUPS"
    evolution_selected = "Selected: {name}"
    evolution_none = "none"
    evolution_no_pairings = "No scheduled pairing rows for this deck"
    evolution_matchup_note = "Observed match_dbt scores have no W/D/L denominator. Run a separate 1,000-game Duel evaluation for a stable head-to-head comparison."
    evolution_relative_fitness = "{score} relative fitness"
    evolution_card_adoption = "CARD ADOPTION · FIRST VS FINAL GENERATION"
    evolution_no_compositions = "No recoverable deck compositions are available for first-versus-final card analysis."
    evolution_signal_decks = "{first}/{first_total} → {final}/{final_total} decks"
    evolution_signal_copies = "mean copies when present {first} → {final}"
    research_arena_title = "ARENA · AVAILABLE NOW"
    research_arena_1 = "Run completion and integrity"
    research_arena_2 = "Population score spread"
    research_arena_3 = "Stored composition shifts"
    research_arena_4 = "Relative local matchup scores"
    research_arena_5 = "Source and denominators"
    research_notebook_title = "NOTEBOOK / PRECOMPUTE"
    research_notebook_1 = "Controller learning curves"
    research_notebook_2 = "Held-out W/D/L aggregation"
    research_notebook_3 = "Composition-aware archetypes"
    research_notebook_4 = "Multi-seed replication tests"
    research_notebook_5 = "Uncertainty and sensitivity"
    research_missing_title = "NOT LOGGED FOR THIS RUN"
    research_missing_1 = "Drawn-card win rate"
    research_missing_2 = "Played-card win rate"
    research_missing_3 = "Ability-use causal effects"
    research_missing_4 = "Turn-level timing effects"
    research_missing_5 = "Dragon-specific outcome paths"

    # Training progress screen
    training_historical_run = "Historical run"
    training_no_log_linked = "No local process log is linked."
    training_no_trainer_messages = "No trainer messages recorded yet"
    phase_controller_training = "Training controller"
    phase_checkpoint_evaluation = "Evaluating controller maturity"
    phase_counter_controller_training = "Training persistent controllers"
    phase_counter_evolution = "Evolving counter decks"
    phase_matchup_evaluation = "Evaluating deck matchup"
    phase_deck_evolution = "Evolving candidate decks"
    phase_training = "Training"
    phase_completed = "Run complete"
    phase_failed = "Run failed"
    phase_cancelled = "Run stopped"
    phase_interrupted = "Run interrupted"
    phase_preparing = "Preparing"
    training_resume = "Resume training"
    training_pause = "Pause training"
    training_open = "Open {what}"
    progress_checkpoint = "Checkpoint: outer generation {generation}"
    progress_generation = "Generation {generation} / {total}"
    progress_waiting_counters = "Waiting for measured work counters"
    progress_current_phase = "Current phase: {phase}"
    progress_results_unlock = "Results unlock when the run finishes."
    progress_job_completed = "Authoritative job status: completed"
    progress_artifact_ready = "The run finished and its result artifact is ready"
    progress_results_unavailable = "Results are unavailable"
    progress_preparing_results = "Preparing results…"
    progress_verifying = "Verifying the mission result artifact in the background"
    progress_checking_evidence = "Checking stored evidence from the unfinished run."
    progress_no_counter = "The trainer has not emitted a trustworthy completed/total counter yet."
    progress_persistent_training = "Persistent controller training"
    progress_candidate_validation = "Current candidate validation"
    progress_checkpoint_evaluation = "Current checkpoint evaluation"
    progress_reported_work = "Current reported work"
    progress_nested_learning = "Nested controller learning"
    progress_count_unavailable = "Running · exact count unavailable"
    progress_value = "{done} / {total} {unit}"
    progress_unit_pairings = "pairings"
    progress_unit_generations = "generations"
    progress_unit_games = "games"
    progress_unit_units = "units"
    training_eta_estimating = "Estimating…"
    training_eta_about = "About {duration}"
    training_arena = "Training Arena"
    training_mission_default = "Training mission"
    training_detail_coming = "Detailed view coming next"


    # Run details dialog
    mission_name_matchup = "Matchup evaluation"
    detail_run_id = "Run ID: {value}"
    detail_training_id = "Training ID: {value}"
    detail_label = "Label: {value}"
    detail_mission = "Mission: {value}"
    # Win chance before a match
    outlook_regression = "Card strengths: {first_name} {first}% · {second_name} {second}%"
    outlook_neat = "NEAT estimate: {first_name} {first}% · {second_name} {second}%"
    outlook_label_regression = "Cards"
    outlook_label_neat = "NEAT"
    outlook_chance = "{label} {percent}%"
    outlook_host = "Host"
    outlook_guest = "Guest"

    detail_status = "Status: {status} · started {started}"
    detail_depth = "Depth: {value}"
    detail_progress = "Progress: generation {generation}/{total}"
    detail_seeds = "Seeds: {value}"
    detail_workers = "Workers: {workers} · evaluation games: {games}"
    detail_decks = "Decks: {first} vs {second}"
    detail_selected_deck = "Selected deck: {value}"
    detail_rivals = "Rival decks per generation: {value}"
    detail_checkpoint = "Checkpoint: generation {generation}, seed {seed}"
    detail_checkpoint_none = "Checkpoint: none yet"
    detail_process = "Process: {pid} · return code: {code} · files: {path}"
    detail_seeds_workers = "Seeds: {seeds} · workers: {workers}"
    detail_genomes = "Stored genomes: {count}"
    detail_best_fitness = "Best fitness: {value}"
    detail_best_fitness_none = "Best fitness: not recorded"
    detail_best_deck = "Best deck ID: {value}"
    detail_finished = "Finished: {end} · description: {description}"
    detail_not_applicable = "Not applicable"
    detail_not_assigned = "Not assigned yet"
    detail_not_running = "not running"
    detail_unknown = "Unknown"
    detail_no = "No"
    detail_depth_evolution = "{outer} outer × {inner} controller generations"
    detail_depth_counter = "{outer} counter × {inner} persistent controller generations"
    detail_depth_matchup = "{inner} controller generations"
    detail_depth_other = "{count} generations"

    # Training menu messages and dialogs
    training_launch_in_progress = "Training launch is already in progress"
    training_fix_highlighted = "Fix the highlighted settings"
    training_started = "Started {job}"
    training_refresh_failed = "Could not refresh runs: {error}"
    training_launch = "Launch"
    training_stop_title = "Stop this training run?"
    training_stop_detail_process = "The UI-owned trainer process will be stopped."
    training_stop_detail_kept = "Completed artifacts and logs will remain on disk."
    training_stopping_safely = "Stopping training safely…"
    training_stop_failed = "Could not stop training: {error}"
    training_already_finished = "Training had already finished"
    training_stopped_kept = "Training stopped; artifacts and logs were kept"
    training_delete_stop_first = "Stop this training run before deleting it"
    training_delete_title = "Delete this training run?"
    training_delete_detail_data = "Stored training evidence, logs, and UI artifacts will be deleted."
    training_delete_detail_decks = "Decks already adopted into My decks will be preserved."
    training_delete_confirm = "Delete run"
    training_deleting = "Deleting training run…"
    training_delete_failed = "Could not delete training run: {error}"
    training_deleted = "Training run deleted"
    training_resumed = "Deck Evolution resumed from outer generation {generation}"
    training_resume_failed = "Could not resume training: {error}"
    training_pause_title = "Pause Deck Evolution?"
    training_pause_detail_resume = "Resume will start from outer generation {generation} (seed {seed})."
    training_pause_detail_discard = "All unfinished work after that checkpoint will be discarded."
    training_pause_detail_restart = "The checkpoint remains resumable after an OS restart."
    training_pause_confirm = "Pause at checkpoint"
    training_pausing = "Pausing at the latest outer-generation checkpoint…"
    training_pause_failed = "Could not pause training: {error}"
    training_paused_at = "Training paused at outer generation {generation}; later work was discarded"

    # Run library filter dialog
    filter_title = "Filter training runs"
    filter_hint = "Use Left/Right to change an option, then apply"
    filter_row_status = "Status: {value}"
    filter_row_mission = "Mission: {value}"
    filter_row_origin = "Origin: {value}"
    filter_row_started = "Started: {value}"
    filter_row_generations = "Generations: {value}"
    filter_clear = "Clear filters"
    filter_apply = "Apply filters"
    training_sort_by = "Sort by: {field}"

    # Presets
    training_quick_check = "Quick check"

    # Deck editor, deck list and NEAT config messages
    editor_save_failed = "Save failed: {error}"
    editor_advisor_unavailable = "Advisor unavailable: {error}"
    editor_load_failed = "Load failed: {error}"
    editor_loaded = "Deck loaded"
    decks_load_all_failed = "Could not load decks: {error}"
    decks_rename_failed = "Rename failed: {error}"
    decks_delete_failed = "Delete failed: {error}"
    advanced_restored = "{name} restored to defaults"
    advanced_applied = "NEAT config applied · {count} override(s)"
    advanced_defaults = "NEAT config uses defaults"
    advanced_saved = "Saved named configuration: {name}"
    advanced_loaded = "Loaded: {name}"
    advanced_save_title = "Save named configuration"
    advanced_name_placeholder = "Configuration name"
    advanced_load_title = "Load named configuration"
    advanced_page_hint = "Page {page}/{pages} · Left/Right"


class CzechLanguage(EnglishLanguage):
    """Czech overrides; omitted fields intentionally fall back to English."""

    code = "cs"
    name = "Čeština"

    on = "Zapnuto"
    off = "Vypnuto"
    back = "Zpět"
    cancel = "Zrušit"
    confirm = "Potvrdit"
    select = "Vybrat"

    main_subtitle = (
        "Povídá se, že draci se vracejí. "
        "Je čas získat slávu drakobijce."
    )
    main_play = "Hrát"
    main_manage_decks = "Správa balíčků"
    main_ai_training = "Trénování AI"
    main_settings = "Nastavení"
    main_credits = "Autoři"
    main_quit = "Ukončit"
    navigation_hint = "Šipky / myš pro pohyb  •  Enter pro výběr  •  Esc pro návrat"

    play_title = "Hrát"
    play_subtitle = "Vyberte způsob hry"
    play_local = "Místní hra"
    play_lan = "LAN"
    play_online = "Online"
    play_campaign = "Kampaň (není implementována)"
    play_available = "K dispozici je místní, LAN a online hra přes server"
    campaign_unavailable = "Kampaň zatím není implementována"

    counter_results_title = "Výsledky protibalíčků"
    matchup_results_title = "Výsledky souboje"
    results_small_sample = "Malý vzorek · jen orientační"
    review_start_note = "Spuštění otevře běh v knihovně běhů."
    training_review_title = "Zkontrolujte požadavek na trénink"
    help_button = "Jak číst"
    help_title = "Jak číst výsledky"
    help_counter = (
        "Pruh úspěšnosti porovnává vybraný protibalíček s vaším balíčkem v zobrazených hrách, ne s celou populací.\n"
        "Méně než 1 000 her je jen orientační.\n"
        "Výběr nejlepšího z mnoha kandidátů mu lichotí: nejlepší kandidát nemusí vyhrávat i v nových hrách.\n"
        "Hloubka běhu ukazuje, kolik tréninku a testování běh skutečně provedl."
    )
    help_matchup = (
        "Každý pruh je jeden kontrolní bod: všechny hry odehrané v tu chvíli, se střídáním stran, aby žádný balíček nezačínal vždy první.\n"
        "Zobrazené balíčky odpovídají aktuálnímu stavu v databázi, ne stavu při zahájení tréninku.\n"
        "Souhrny učení jsou odhadnuty z nastavení. Hry v kontrolních bodech jsou nové testovací hry, ne učící.\n"
        "Méně než 1 000 her na kontrolní bod je jen orientační."
    )
    help_evolution = (
        "Skóre jsou relativní: porovnávají balíčky v rámci stejné generace. Nejsou to míry výher ani absolutní kvalita.\n"
        "Dokončený běh ukazuje provedenou práci, ne že se balíčky zlepšily: soupeři se v každé generaci mění.\n"
        "Dvojice je jedno utkání balíčku proti balíčku, ne jedna hra.\n"
        "Stránka Karty počítá balíčky, které kartu obsahují, ne jak často byla vytažena nebo zahrána."
    )
    local_title = "Místní hra"
    local_subtitle = "Vyberte balíčky a ovládání obou hráčů"
    local_player = "Hráč {number}"
    local_controller = "Ovládání"
    local_deck = "Balíček"
    local_model = "Model AI"
    choose_player_deck = "Vyberte balíček hráče {number}"
    select_deck = "Vyberte balíček"
    select_deck_first = "Nejprve vyberte balíček"
    no_trained_model = "Pro toto složení není natrénovaný model"
    model_not_used = "Nepoužívá se"
    start_match = "Spustit hru"
    create_deck_first = "Před spuštěním hry vytvořte platný balíček"
    controller_human = "Člověk"
    controller_random_ai = "Náhodná AI"
    controller_trained_ai = "Trénovaná AI"

    decks_title = "Moje balíčky"
    decks_new = "+ Nový balíček"
    decks_search = "Hledat balíčky…"
    decks_sort_ascending = "Název A–Z"
    decks_sort_descending = "Název Z–A"
    decks_count = "Počet balíčků: {count}"
    decks_cards = "Karty"
    decks_none = "Zatím žádné balíčky"
    decks_none_found = "Žádné balíčky nenalezeny"
    decks_edit = "Upravit"
    decks_close = "Zavřít"
    decks_rename = "Přejmenovat"
    decks_duplicate = "Duplikovat"
    decks_delete = "Smazat"
    decks_rename_title = "Přejmenovat balíček"
    decks_blank_name = "Název balíčku nesmí být prázdný"
    decks_renamed = "Balíček přejmenován"
    decks_deleted = "Balíček smazán"
    decks_load_failed = "Balíček se nepodařilo načíst"
    decks_delete_title = "Smazat {name}?"
    decks_delete_detail = "Uložený balíček bude trvale odstraněn."

    editor_name_deck = "Pojmenovat balíček"
    editor_advisor = "Poradce"
    editor_save_deck = "Uložit balíček"
    editor_retry = "Zkusit znovu"
    editor_collection = "Sbírka"
    editor_deck = "Balíček {count}/{max}"
    editor_search_cards = "Hledat karty…"
    editor_all_colors = "Všechny barvy"
    editor_all_powers = "Všechny úrovně"
    editor_in_deck = "V balíčku"
    editor_clear = "Vymazat"
    editor_no_cards = "Žádné karty nenalezeny"
    editor_add = "Přidat"
    editor_your_deck = "Váš balíček"
    editor_inspect = "Prohlédnout vybranou kartu"
    editor_deck_advisor = "Poradce balíčku"
    editor_advisor_label = "Poradce: {name}"
    editor_off = "Vypnuto"
    editor_unsaved = "Neuložené změny"
    editor_discard = "Zahodit"
    editor_save = "Uložit"
    editor_deck_name = "Název balíčku"
    editor_saved = "Uloženo"
    editor_select_card = "Vyberte kartu"
    editor_full = "Balíček již obsahuje {max} karet"
    editor_legendary_limit = "Legendární karta smí být v balíčku jen jednou"
    editor_copy_limit = "Karta smí být v balíčku nejvýše čtyřikrát"
    editor_add_cards = "Přidejte karty: {count}"
    editor_remove_cards = "Odeberte karty: {count}"
    editor_ready = "Připraveno ke hře"

    mission_counter_v1 = "Vývoj protibalíčku (NEAT)"
    mission_counter_v2 = "Vývoj protibalíčku (SDE)"
    mission_matchup = "Vyhodnotit souboj balíčků"
    mission_deck_v1 = "Vývoj balíčků (NEAT)"
    mission_deck_v2 = "Vývoj balíčků (SDE)"
    training_title = "Trénování AI"
    training_choose_mission = "Vyberte úlohu"
    training_mission = "Úloha"
    training_neat_config = "Nastavení NEAT"
    training_guide = "Průvodce trénováním"
    training_run_library = "Knihovna běhů"
    training_back_menu = "Zpět do nabídky"
    training_custom = "Vlastní"
    training_quick = "Rychlý průzkum"
    training_balanced = "Vyvážené"
    training_deep = "Hloubková studie"
    training_run_summary = "Souhrn běhu"
    training_ready_review_upper = "PŘIPRAVENO KE KONTROLE"
    training_review_launch = "Zkontrolovat a spustit"
    training_starting = "Spouštění trénování…"
    training_persistent = "Trvalé učení a ověření"
    training_matchup_checkpoints = "Kontrolní body souboje"
    training_workload = "Zátěž a kontrola nastavení"
    training_controller_memory = "Paměť ovladače"
    training_counter_population = "Populace protibalíčků"
    training_persists = "Přetrvává napříč všemi protibalíčky"
    training_direct_compositions = "20 přímých složení"
    training_neat_decks = "20 balíčků sestavených NEAT"
    training_simulated_games = "Přibližně {count} simulovaných her"
    training_configure = "Nastavit: {mission}"
    training_run_label = "Název běhu"
    training_deck = "Balíček"
    training_counter_generations = "Generace protibalíčků"
    training_controller_generations = "Generace ovladačů"
    training_workers = "Pracovní procesy"
    training_games_counter = "Hry na protibalíček"
    training_preset = "Předvolba"
    training_deck_under_test = "Testovaný balíček"
    training_counter_evolution = "Vývoj protibalíčku"
    training_controller_learning = "Učení ovladače"
    training_validation = "Ověření"
    training_generations_value = "Počet generací: {count}"
    training_persistent_generations = "Trvalé generace: {count}"
    training_games_counter_value = "{count} her na protibalíček"
    training_evaluator_workers = "Vyhodnocovací procesy"
    training_outer_generations = "Vnější generace"
    training_inner_generations = "Vnitřní generace"
    training_rivals_per_generation = "Soupeřící balíčky na generaci"
    training_validation_seed_pairs = "Ověřovací dvojice seedů"
    training_max_card_level = "Nejvyšší úroveň karty"
    training_banned_cards = "Zakázané karty"
    training_no_banned_cards = "Žádné zakázané karty"
    training_banned_count = "Zakázané karty: {count}"
    training_select_banned = "Vyberte zakázané karty"
    training_clear_bans = "Zrušit zákazy"
    training_done = "Hotovo"
    card_level_starter = "Základní"
    card_level_normal = "Normální"
    card_level_legendary = "Legendární"
    training_seeds = "Seedy"
    training_evolution = "Vývoj"
    training_validation_pairs = "Ověřovací dvojice"
    training_checkpoint = "Kontrolní bod"
    training_available = "Čeká se"
    training_no_runs = "Zadanému názvu a filtrům neodpovídá žádný běh"
    training_status_failed = "selhalo"
    training_status_paused = "pozastaveno"
    training_status_completed = "dokončeno"
    training_status_running = "probíhá"
    training_status_cancelled = "zrušeno"
    training_runs_title = "Trénovací běhy"
    training_runs_subtitle = "Aktivní a dokončené experimenty · {count} záznamů · 10 na stránku"
    training_view_details = "Zobrazit podrobnosti"
    training_open_run = "Otevřít běh"
    training_search_name = "Hledat podle názvu…"
    training_sort_date = "Řadit podle: datum"
    training_order_desc = "Pořadí: sestupně"
    training_order_asc = "Pořadí: vzestupně"
    training_filter = "Filtr"
    training_delete_selected = "Smazat vybraný"
    training_page = "Strana {current}/{total}"
    training_run_details = "Podrobnosti běhu"
    training_about_title = "O trénování AI"
    training_previous = "Předchozí"
    training_next = "Další"
    training_defaults = "Výchozí"
    training_load_named = "Načíst uložené"
    training_save_named = "Uložit nastavení"
    training_apply = "Použít"
    training_deck_builder = "Sestavovač balíčků"
    training_controller_evaluator = "Ovladač / vyhodnocovač"
    training_overrides_note = "Počet změn: {count} · Enter upravuje · doleva/doprava mění stranu · rozměry kódování jsou uzamčeny"
    training_locked = "UZAMČENO"
    training_in_progress = "Probíhá trénování"
    training_paused = "Trénování pozastaveno"
    training_stopping = "Trénování se zastavuje"
    training_complete = "Trénování dokončeno"
    training_failed = "Trénování nebylo dokončeno"
    training_partial_available = "Jsou dostupné použitelné částečné výsledky"
    training_no_partial = "Není dostupný použitelný snímek výsledků"
    training_back_runs = "Zpět na běhy"
    training_view_log = "Zobrazit protokol"
    training_view_partial = "Zobrazit částečné výsledky"
    training_reported_progress = "HLÁŠENÝ POSTUP"
    training_latest_events = "POSLEDNÍ UDÁLOSTI BĚHU"
    training_time_compute = "ČAS A VÝPOČET"
    training_elapsed = "Uplynulý čas"
    training_estimated_remaining = "Odhad zbývajícího času"
    training_stopped_generation = "Zastaveno v generaci {done} z {total}"
    training_partial_verified = "Částečná data vývoje byla ověřena"
    training_stored_decks = "uložených balíčků"
    training_scored_pairings = "ohodnocených dvojic"
    training_outer_generations_label = "Vnější generace"
    training_pairing_queue = "Aktuální fronta dvojic balíčků"
    training_waiting_events = "Čekání na události trénování s časem…"
    training_not_reported = "Neuvedeno"
    training_eta_note = "Odhad se zobrazí, jakmile trénování ohlásí průběh."
    evolution_title = "Vývoj balíčků"
    evolution_run_pulse = "Přehled"
    evolution_completed_evidence = "DOSTUPNÁ DATA BĚHU"
    evolution_generation_work = "PRÁCE NA GENERACI"
    evolution_col_generation = "Generace"
    evolution_col_decks = "Balíčky"
    evolution_col_distinct = "Různé"
    evolution_col_pairings = "Dvojice"
    evolution_evidence_readiness = "PŘIPRAVENOST DAT"
    evolution_outer_generations = "{done} / {total} vnějších generací"
    evolution_pairings = "Odehráno dvojic balíčků: {count}"
    evolution_genome_rows = "Řádky genomů"
    evolution_matchup_rows = "Řádky vnějších soubojů"
    evolution_compositions = "Složení balíčků"
    evolution_fixed_benchmark = "Pevný benchmark"
    evolution_live_detail = "Podrobnosti vnitřní smyčky"
    evolution_recorded = "Zaznamenáno: {count}"
    evolution_scored = "Ohodnoceno: {count}"
    evolution_stored_lists = "Uložené seznamy: {count}"
    evolution_not_recorded = "Nezaznamenáno"
    evolution_not_streamed = "Není přenášeno pro každou dvojici"
    evolution_completed_run = "Dokončený běh DB {id}"
    evolution_partial_run = "Částečný běh DB {id} · {status}"
    evolution_navigation = "VÝVOJ BALÍČKŮ"
    evolution_population = "Balíčky"
    evolution_matchups = "Souboje"
    evolution_composition = "Karty"
    evolution_research = "Poznámky"
    training_about_pages = (
        (
            "Vývoj protibalíčku v1",
            "Původní sestavovač balíčků NEAT hledá protibalíčky",
            (
                ("Typ trénování", "Zvolte Vývoj balíčků v1 pro historický sestavovač NEAT nebo Vývoj protibalíčku v2 pro přímý vývoj složení balíčku."),
                ("Vnější optimalizátor", "Neuronová síť NEAT sestavuje každého kandidáta na protibalíček kartu po kartě."),
                ("Název běhu", "Výchozí tvar je mission_preset_YYMMDD-HH_deck_run-ID a lze jej upravit."),
                ("Balíček", "Vybraný balíček zůstává pevný a populace vyvíjí balíčky určené proti němu."),
                ("Generace protibalíčků", "Kolik generací kandidátů na protibalíček přežívá, mutuje a zlepšuje se."),
                ("Generace ovladačů", "Obě strany si ponechávají tytéž vyvíjené populace ovladačů přes všechny generace protibalíčků; postup se mezi soupeři neresetuje."),
                ("Hry na protibalíček", "Pro srovnávací běh použijte alespoň 1 000 her s vyváženými stranami. Menší diagnostické běhy zůstávají jen orientační."),
                ("Sada karet", "Nejvyšší úroveň karty vyloučí všechny silnější karty; zakázané karty se odstraní ze všech vygenerovaných protibalíčků."),
                ("Výsledky", "Celková úspěšnost balíčku shrnuje konečnou populaci protibalíčků; nejlepší protibalíček je soupeřův balíček s nejvyšší úspěšností proti vašemu."),
            ),
        ),
        (
            "Vývoj protibalíčku v2",
            "Přímý vývoj platných složení protibalíčků",
            (
                ("Vnější optimalizátor", "Přímá mutace karet, křížení, elitismus, turnajový výběr a náhodné doplňování nahrazují sestavovač balíčků NEAT."),
                ("Balíček", "Vybraný balíček zůstává pevný; vyvíjí se jen populace soupeřových balíčků."),
                ("Trvalí hráči", "Stejné populace ovladačů testovaného balíčku i protibalíčků se dál učí přes všechny generace protibalíčků."),
                ("Bezpečnost složení", "Každý kandidát je jedinečné platné složení o 10–12 kartách, které dodržuje limity kopií pro běžné i legendární karty."),
                ("Sada karet", "Nejvyšší úroveň karty a stránkovaný výběr zakázaných karet omezují počáteční populaci, křížení i mutaci."),
                ("Hry na protibalíček", "Pro srovnání použijte alespoň 1 000 her s vyváženými stranami; menší vzorky zůstávají orientační."),
                ("Pokročilé nastavení", "Verze v2 používá NEAT jen k učení ovladačů a vyhodnocovače, proto se nezobrazuje karta NEAT sestavovače balíčků."),
            ),
        ),
        (
            "Vyhodnocení souboje balíčků",
            "Společný vývoj hráčů pro dva pevné balíčky",
            (
                ("Balíček A a balíček B", "Dva pevné balíčky, jejichž ovladače se učí přímo proti sobě."),
                ("Generace ovladačů", "Obě populace hráčů se vyvíjejí společně; výsledky kontrolních bodů ukazují, jak se souboj mění s tím, jak se hra zlepšuje."),
                ("Hry na kontrolní bod", "Pro srovnání použijte alespoň 1 000 kontrolních her s vyváženými stranami; menší kontrolní body zůstávají orientační."),
                ("Na co odpovídá", "Použijte, když chcete přímou křivku úspěšnosti balíček proti balíčku, ne sestavování nových balíčků."),
                ("Pracovní procesy", "Souběžné zápasové procesy; 4 je šetrné, 8 vyvážené a 12 se hodí pro výkonný počítač."),
            ),
        ),
        (
            "Vývoj balíčků v1",
            "Původní síť NEAT se učí sestavovat kandidátské balíčky",
            (
                ("Vnější optimalizátor", "Síť NEAT sestavovače vybírá karty postupně. Její genom se vybírá podle úspěšnosti balíčku, který sestaví."),
                ("Nejlepší využití", "Verzi v1 ponechte pro historické srovnání a pokusy s opakovaně použitelnými strategiemi sestavování balíčků."),
                ("Kompromis", "Mutace sítě ovlivňují sestavení balíčku nepřímo a stejné složení mohou představovat různé genomy sestavovače."),
                ("Pokročilé skupiny", "Verze v1 nabízí samostatné konfigurace NEAT pro sestavovač balíčků a pro ovladač / vyhodnocovač."),
                ("Sada karet", "Nejvyšší úroveň karty a zakázané karty omezují každý balíček, který sestavovač NEAT vytvoří."),
            ),
        ),
        (
            "Vývoj balíčků v2",
            "Vývoj široké populace složení balíčků bez jednoho pevného cíle",
            (
                ("Seedy", "Jeden seed se iteruje rychle; čtyři seedy dávají silnější a lépe opakovatelné důkazy."),
                ("Vnější generace", "Cykly přímého vývoje složení; při ladění použijte 1, pro úvodní studii 10."),
                ("Vnitřní generace", "Trénink ovladačů pro každý kandidátní balíček; 50 je doporučená rovnováha."),
                ("Soupeřící balíčky na generaci", "Kolika různým vyvinutým balíčkům čelí každé složení. Více soupeřů snižuje vliv štěstí v rozlosování, ale stojí víc; hodnota musí být sudá, aby zůstaly strany vyvážené."),
                ("Vyhodnocovací procesy", "Souběžné vnitřní zápasy; normálně zvolte 8, při dostatku procesoru a paměti 12."),
                ("Ověřovací dvojice seedů", "Neviděné kontroly s vyváženými stranami proti přeučení; pro uváděné výsledky ponechte 20."),
                ("Vývoj v2", "Balíčky se nyní vyvíjejí přímo pomocí platné mutace karet, křížení, elitismu a přísné jedinečnosti složení. NEAT se používá jen k trénování hráčů."),
                ("Sada karet", "Nejvyšší úroveň karty a zakázané karty omezují počáteční populaci i každou pozdější mutaci či křížení."),
                ("Pozastavení a pokračování", "Po první vnější generaci pozastavení vrátí nedokončenou práci k poslednímu kontrolnímu bodu. Pokračovat lze i po zavření hry nebo restartu systému."),
            ),
        ),
        (
            "Doporučené úlohy",
            "Vyberte náklady a míru jistoty, kterou skutečně potřebujete",
            (
                ("Rychlý kouřový test", "10 generací hráčů, 4 procesy, 100 hodnoticích her; orientační kontrola celého řetězce."),
                ("Vyvážená laboratoř protibalíčků", "5 generací protibalíčků, 40 trvalých generací ovladačů a 1 000 her na kandidáta."),
                ("Vyvážený souboj", "40 generací, 8 procesů a 1 000 her s vyváženými stranami na kontrolní bod."),
                ("Zkouška sestavovače balíčků", "1 vnější generace, 50 vnitřních, 12 zápasů, jeden seed; odhalí potíže s nastavením."),
                ("Závěrečná studie balíčků", "10 vnějších, 65 vnitřních, 12 zápasů, čtyři seedy, 20 kontrolních dvojic; počítejte s dlouhým během."),
                ("Sekce arény", "Přehled ukazuje živý provoz; sekce Učení, Vyhodnocení a Závěry vysvětlují výsledky."),
            ),
        ),
        (
            "Nastavení NEAT",
            "Vývoj ladíte jen tehdy, když ovládací prvky na úrovni úlohy nestačí",
            (
                ("Skupiny nastavení", "Vývoj balíčků v1 nabízí sítě sestavovače balíčků a ovladače / vyhodnocovače. Vývoj protibalíčku v2, Vývoj balíčků v2 a vyhodnocení souboje používají NEAT jen k trénování ovladače / vyhodnocovače."),
                ("Stránkování", "Každá stránka obsahuje osm parametrů. Skupiny sítí přepínáte záložkami a stránky šipkami vlevo / vpravo nebo tlačítky stránek."),
                ("Pojmenovaná nastavení", "Uložte kompletní nastavení pro konkrétní úlohu pod názvem a načtěte je do dalších běhů. Použití pojmenovaného nastavení nemění výchozí hodnoty projektu."),
                ("Soukromé kopie běhů", "Každý běh dostane vlastní ověřené konfigurační soubory v adresáři výstupů běhu, takže pozdější úpravy nemohou změnit aktivní ani historický běh."),
                ("Zamčené rozměry", "Počty vstupů a výstupů jsou vidět, ale zamčené, protože kodér stavu hry a dekodér legálních akcí vyžadují přesné rozměry."),
                ("Bezpečné experimentování", "Měňte vždy jednu skupinu parametrů, uložte základní nastavení a před vyvozováním závěrů porovnejte více běhů s různými seedy."),
            ),
        ),
    )

    match_you = "Vy"
    match_rival = "Soupeř"
    match_round = "Kolo"
    match_mana = "Mana"
    mana_red = "ČERVENÁ"
    mana_blue = "MODRÁ"
    mana_black = "ČERNÁ"
    match_effects_blocked = "účinky blokovány"
    match_waiting = "Čekání na druhého hráče"
    match_choose = "Vyberte"
    match_dragon_battle = "Souboj s drakem"
    choice_pass = "Zahrajte kartu, nebo toto kolo pasujte"
    choice_play_or_pass = "Vyberte kartu, nebo pasujte kolo"
    choice_card = "Vyberte kartu z ruky"
    choice_position = "Vyberte platnou pozici na bojišti"
    choice_use_ability = "Použít aktivní schopnost této karty?"
    choice_target = "Vyberte platný cíl schopnosti"
    choice_ability_card = "Vyberte kartu k umístění vedle velitele"
    action_play_card = "Zahrát kartu · Enter"
    action_play_selected = "Zahrát vybranou · Enter"
    action_pass_round = "Pasovat kolo · P"
    action_place_beside = "Umístit vybranou vedle · Enter"
    action_skip = "Přeskočit · S"
    action_use_ability = "Použít schopnost · Enter / A"
    battle_continue = "Pokračujte Enterem / mezerníkem"
    battle_wait_host = "Čekání na pokračování hostitele"
    result_victory = "Vítězství"
    result_defeat = "Porážka"
    result_draw = "Remíza"
    result_return = "Vraťte se kliknutím nebo Enterem do: {destination}"

    settings_title = "Nastavení"
    settings_subtitle = ""
    settings_auto_save = "Nastavení se ukládá automaticky"
    settings_saved = "Nastavení uloženo"
    settings_language = "Jazyk"
    settings_fullscreen = "Celá obrazovka"
    settings_resolution = "Rozlišení"
    settings_volume = "Hlavní hlasitost"
    settings_ai_delay = "Prodleva akcí AI"
    settings_tooltips = "Nápovědy"
    settings_player_name = "Jméno hráče"
    settings_lan_port = "LAN port"
    settings_reset = "Obnovit výchozí"
    settings_reset_title = "Obnovit všechna nastavení?"
    settings_reset_detail = "Obnoví se obraz, zvuk, ovládání, jazyk a nastavení LAN."
    settings_reset_action = "Obnovit"
    lan_port_error = "LAN port musí být mezi 1024 a 65535"

    prompt_confirm_cancel = "Enter pro potvrzení  •  Escape pro zrušení"
    credits_description = "Karetní hra a prostředí pro trénování AI"
    credits_project = "Univerzitní projekt vytvořený na UPOL"
    credits_return = "Vraťte se Enterem, Escapem nebo kliknutím"

    yes = "Ano"
    no = "Ne"
    protocol_error = "Chyba protokolu: {detail}"

    lobby_connecting = "Připojování…"
    lobby_no_valid_decks = "Žádný platný balíček"
    lobby_default_host = "Hostitel"
    lobby_host_deck = "Balíček hostitele: {deck}"
    lobby_host_ready = "Hostitel připraven: {answer}"
    lobby_host_name = "Hostitel: {name}"
    lobby_guest_deck = "Balíček hosta: {deck}"
    lobby_guest_ready = "Host připraven: {answer}"
    lobby_guest = "Host: {guest}"
    lobby_guest_is_ready = "{name} — připraven"
    lobby_guest_not_ready = "{name} — nepřipraven"
    lobby_waiting_player = "Čekání na hráče…"
    lobby_start_match = "Zahájit zápas"
    lobby_waiting_both = "Čekání na oba hráče"
    lobby_waiting_host = "Čekání na zahájení hostitelem"
    lobby_leave = "Opustit místnost"
    lobby_select_deck_first = "Před potvrzením připravenosti vyberte platný balíček"
    lobby_guest_deck_unavailable = "Složení balíčku hosta není k dispozici; vyberte balíček znovu"

    lan_title = "LAN zápas"
    lan_trusted_only = "LAN hra je určena jen pro důvěryhodné místní sítě"
    lan_subtitle_root = "Založte zápas nebo se připojte přes IP adresu"
    lan_subtitle_join = "Zadejte LAN adresu a port hostitele"
    lan_subtitle_connecting = "Může to trvat několik sekund"
    lan_subtitle_hosting = "Hostujete na {address}"
    lan_subtitle_connected = "Připojeno k {address}"
    lan_host_game = "Založit LAN hru"
    lan_join_game = "Připojit se k LAN hře"
    lan_host_address = "Adresa hostitele: {host}"
    lan_port_row = "Port: {port}"
    lan_connect = "Připojit"
    lan_address_row = "Adresa: {address} (kopírovat)"
    lan_cancel_lobby = "Zrušit místnost"
    lan_guest_connection_lost = "Spojení s hostem bylo ztraceno; místnost zůstává otevřená"
    lan_not_connected = "Nejste připojeni k hostiteli"
    lan_host_connection_lost = "Spojení s hostitelem bylo ztraceno; připojte se znovu z obrazovky připojení"
    lan_share_address = "Sdělte adresu {address} druhému hráči"
    lan_connecting_to = "Připojování k {address}…"
    lan_player_connected = "Hráč se připojil; čeká se na navázání spojení"
    lan_guest_disconnected = "Host se odpojil; místnost zůstává otevřená"
    lan_handshake = "Připojeno; dokončuje se navázání spojení…"
    lan_host_closed = "Hostitel ukončil LAN relaci"
    lan_lobby_connected = "Připojeno k místnosti"
    lan_host_rejected = "Hostitel požadavek odmítl"
    lan_host_disconnected = "Hostitel se odpojil"
    lan_need_deck_to_join = "Před připojením k LAN zápasu vytvořte platný balíček"
    lan_copied = "Zkopírováno: {address}"
    lan_address_message = "Adresa: {address}"
    lan_host_prompt = "IP adresa nebo název hostitele"

    online_title = "Online zápas"
    online_connecting_server = "Připojování k online serveru…"
    online_subtitle_connecting = "Připojování k {url}"
    online_subtitle_error = "K serveru se nepodařilo připojit"
    online_subtitle_browser = "Vytvořte místnost nebo se připojte k otevřenému zápasu"
    online_default_lobby = "Online místnost"
    online_not_connected = "Online server není připojen"
    online_connection_lost = "Spojení s online serverem bylo ztraceno"
    online_retry = "Zkusit připojení znovu"
    online_create_lobby = "Vytvořit místnost"
    online_refresh = "Obnovit seznam místností"
    online_unnamed_lobby = "Místnost"
    online_locked = "[Zamčeno]"
    online_open = "[Otevřeno]"
    online_previous_page = "Předchozí strana ({page}/{pages})"
    online_next_page = "Další strana ({page}/{pages})"
    online_close_lobby = "Zavřít místnost"
    online_connected = "Připojeno k serveru místností"
    online_refreshed = "Seznam místností obnoven"
    online_lobby_created = "Místnost vytvořena; čeká se na dalšího hráče"
    online_joined = "Připojeno k místnosti; dokončuje se navázání spojení…"
    online_lobby_closed = "Místnost byla zavřena"
    online_request_failed = "Online požadavek selhal"
    online_sharing_deck = "Připojeno k místnosti; sdílí se vybraný balíček…"
    online_lobby_ready = "Online místnost je připravena"
    online_host_disconnected = "Hostitel se odpojil"
    online_server_disconnected = "Online server se odpojil"
    online_lobby_name_default = "Místnost hráče {player}"
    online_lobby_name_prompt = "Název místnosti"
    online_password_prompt = "Heslo (prázdné vytvoří veřejnou místnost)"
    online_creating = "Vytváření místnosti…"
    online_lobby_password = "Heslo místnosti"
    online_joining = "Připojování k místnosti…"
    online_need_deck = "Před online hrou vytvořte platný balíček"
    online_load_low = "nízká zátěž"
    online_load_medium = "střední zátěž"
    online_load_high = "vysoká zátěž"
    online_server_status_compact = "Server: {load}"
    online_server_status = "Server: {load} • hráči {connected}/{maximum} • zápasy {matches}"

    leave = "Odejít"
    leave_match_title = "Opustit probíhající zápas?"
    leave_network_match_title = "Opustit probíhající zápas ({label})?"
    network_match_interrupted = "Zápas ({label}) byl přerušen"
    network_connection = "Spojení ({label})"
    match_could_not_continue = "Zápas nemohl pokračovat"
    notice_return = "Návrat Enterem nebo kliknutím"
    match_waiting_host = "Čekání na hostitele"
    quit_training_title = "Trénování stále běží"
    quit_training_stops = "Ukončením se zastaví trénovací proces spuštěný z aplikace."
    quit_training_kept = "Uložené generace a výstupy zůstanou zachovány."
    quit_training_confirm = "Zastavit a ukončit"
    quit_training_more = "{labels} (+{count})"

    card_default_name = "Karta"
    card_stats = "Útok {attack}  •  Životy {health}"
    card_close_hint = "Zavřete kliknutím mimo okno"
    hint_position = "Šipky vlevo / vpravo vyberou platné místo  •  Enter vloží kartu"
    hint_target = "Šipky vlevo / vpravo vyberou cíl  •  Enter potvrdí"
    hint_ability_card = "Šipky vlevo / vpravo vyberou kartu  •  Enter potvrdí"
    hint_battle = "Souboj probíhá po krocích • sledujte hodnoty na desce"
    hint_leave_escape = "Escape otevře potvrzení odchodu"
    interaction_card_placed = "Karta vložena"
    interaction_slot_unavailable = "Toto místo na desce už není dostupné"
    interaction_card_committed = "Karta potvrzena — vkládá se na desku"
    interaction_drop_on_slot = "Pusťte kartu na zvýrazněné prázdné místo na desce"

    handoff_title = "Předejte zařízení"
    handoff_turn = "Na tahu je hráč {number}"
    handoff_hidden = "Během předání jsou deska i obě ruce skryté."
    handoff_ready = "Mám zařízení · Enter"
    handoff_leave_hint = "Escape otevře potvrzení odchodu ze zápasu"

    battle_dragon_marker = "DRK"
    battle_hp = "Životy {hp} / {maximum}"
    battle_waiting = "Čekání"
    battle_point_you = "BOD PRO VÁS"
    battle_point_rival = "BOD PRO SOUPEŘE"
    battle_unfolding = "Souboj probíhá"
    battle_title_default = "SOUBOJ S DRAKEM"
    battle_title_reveal = "DRAK SE PROBOUZÍ"
    battle_title_dragon_ability = "SÍLA DRAKA"
    battle_title_versus = "VSTUPUJE VYZYVATEL"
    battle_title_impact = "STŘET"
    battle_title_stalemate = "DRAK POSTUPUJE"
    battle_title_card_defeated = "KARTA VYŘAZENA"
    battle_title_dragon_defeated = "DRAK PORAŽEN"
    battle_title_dragon_survived = "DRAK PŘEŽIL"
    battle_title_fanatic_tiebreak = "DRAČÍ FANATIK VYHRÁVÁ"
    battle_message_reveal = "{dragon} vstupuje do boje"
    battle_message_versus = "{card} vyzývá: {dragon}"
    battle_message_impact = "{card} a {dragon} si vyměňují rány"
    battle_message_stalemate = "Nikdo nemůže způsobit zranění; drak přežívá"
    battle_message_card_defeated = "Poražena: {card}; účinky na desce se přepočítají"
    battle_message_dragon_survived = "{dragon} přežil kolo"

    # Training setup screen
    preset_summary_counter = "{counter} protibalíčků · {generations} gen. ovladačů"
    preset_summary_matchup = "{generations} gen. · {games}/kontrolní bod"
    preset_summary_evolution = "{outer} vnějších · {inner} vnitřních gen."
    training_request_incomplete = "Požadavek na trénování není úplný"
    training_no_decks = "Žádný balíček k dispozici"
    training_create_deck_first = "Před nastavením trénování hráče vytvořte balíček"
    training_deck_a = "Balíček A"
    training_deck_b = "Balíček B"
    training_player_deck = "Balíček hráče"
    training_opponent_deck = "Soupeřův balíček"
    training_seed_set = "Sada seedů"
    training_games_checkpoint = "Hry na kontrolní bod"
    training_games_checkpoint_short = "Her / kontrolní bod"
    training_seat_balanced_games = "{count} her s vyváženými stranami"
    training_independent_runs = "Nezávislých běhů: {count}"
    training_outer_inner = "{outer} vnějších / {inner} vnitřních"
    training_outer_inner_dots = "{outer} vnějších · {inner} vnitřních"
    training_neat_builder_note = "NEAT vyvíjí sestavovač, který vytváří každého kandidáta."
    training_winrate_checkpoints = "Kontrolní body úspěšnosti"
    training_decks_selected = "Vybrány 2 pevné balíčky"
    training_decks_incomplete = "Výběr balíčků není úplný"
    training_matchup = "Souboj"
    training_workload_invalid = "Opravte zvýrazněná nastavení, aby šlo zátěž spočítat"
    training_finish_editing = "DOKONČETE ÚPRAVY"
    training_fix_settings = "OPRAVTE NASTAVENÍ: {count}"
    training_advanced_short = "Pokročilé"
    training_guide_short = "Průvodce"
    training_runs_short = "Běhy"
    training_select_deck_a = "Vyberte balíček A"
    training_select_deck_b = "Vyberte balíček B"
    training_picker_decks = "Balíčků: {count}"
    training_card_pool = "Sada karet"
    training_persistent_controller_generations = "Trvalé generace ovladačů"
    training_counter_optimizer = "Optimalizátor protibalíčků"
    training_optimizer_direct_v2 = "SDE (jednoduchý vývoj balíčků)"
    training_optimizer_neat_v1 = "Sestavovač balíčků NEAT"
    training_checkpoints = "Kontrolní body"
    training_generations = "Generace"
    training_engine = "Mechanismus"
    training_engine_direct = "20 jedinečných složení · přímý genetický vývoj"
    training_engine_neat = "20 genomů sestavovače NEAT · nepřímé sestavování"
    training_overrides_count = "Přepsaných hodnot: {count}"
    training_project_defaults = "Výchozí hodnoty projektu"
    training_level_banned = "{level} · zakázáno: {count}"
    training_back_settings = "Zpět do nastavení"
    training_starting_short = "Spouštění…"
    training_start = "Spustit trénování"
    training_planned_workload = "Plánovaná zátěž"

    # Training setup validation
    cockpit_must_be_integer = "{label}: zadejte celé číslo"
    cockpit_range = "Použijte {minimum}–{maximum}"
    cockpit_even = "Použijte sudé číslo"
    cockpit_seeds_empty = "Zadejte jedno nebo více celých čísel oddělených čárkami"
    cockpit_seed_integer = "Každý seed musí být celé číslo"
    cockpit_label_empty = "Název běhu nesmí být prázdný"
    cockpit_label_long = "Použijte nejvýše 64 znaků"
    cockpit_create_deck = "Před trénováním vytvořte balíček"
    cockpit_select_deck = "Vyberte existující balíček"
    cockpit_select_opponent = "Vyberte existující soupeřův balíček"
    cockpit_unknown_banned = "Neznámá zakázaná karta: {card}"
    cockpit_no_capacity = "Úroveň karet a zákazy ponechávají méně než {count} platných míst v balíčku"

    # Planned workload text
    workload_exploratory = "Orientační · "
    workload_counter_generations = "Trvalé generace protibalíčků: {count} · {candidates}"
    workload_candidates_direct = "20 přímých kandidátů na složení v každé"
    workload_candidates_neat = "až 20 platných kandidátů sestavených NEATem v každé"
    workload_controller_generations = "Trvalé generace ovladačů: {count} · přibližně {games} učebních her"
    workload_validation_games = "Ověřovacích her na kandidáta: {each} · protitestů celkem: {total}"
    workload_counter_note = "Plánované ověření předpokládá, že všech 20 vygenerovaných balíčků je platných; srovnávacím cílem je 1 000 her na kandidáta."
    workload_matchup_populations = "Dvě populace ovladačů se společně vyvíjejí {generations} generací · přibližně {games} učebních her s párovými stranami"
    workload_matchup_checkpoints = "Kontrolních bodů úspěšnosti: {count} · hodnoticích her s vyváženými stranami: {games}"
    workload_matchup_workers = "Pracovní procesy: {workers} · kontrolní body v generacích {generations}"
    workload_matchup_note = "Srovnávacím cílem je 1 000 her na kontrolní bod; zátěž není odhad doby běhu ani záruka jistoty."
    workload_evolution_headline = "{count} vnějších soubojů plus vnořené trénování ovladačů"
    workload_evolution_seeds = "Běhů se seedy: {seeds} · vnějších generací: {outer}"
    workload_v2_compositions = "20 jedinečných platných složení na generaci · přímé křížení a mutace"
    workload_v2_controller = "Generací ovladačů na každý odlišný souboj balíčků: {count}"
    workload_v2_rivals = "Každé složení čelí až {matches} soupeřům · kontrolních dvojic: {pairs}"
    workload_v1_genomes = "20 genomů sestavovače NEAT sestaví v každé generaci kandidátské balíčky"
    workload_v1_controller = "Generací ovladačů na každý souboj vygenerovaných balíčků: {count}"
    workload_v1_rivals = "Každý sestavovač čelí až {matches} soupeřům · kontrolních dvojic: {pairs}"
    workload_evolution_note = "Vývoj balíčků je výrazně náročnější než trénování ovladačů hráčů."

    # Result screens (counter, matchup) shared
    training_gen_progress = "GEN. {done}/{total}"
    training_run_default = "Trénovací běh"
    training_run_depth = "HLOUBKA BĚHU"
    training_controller_populations = "Populace ovladačů"
    training_stop = "Zastavit trénování"
    training_adopt_selected = "Převzít balíček"
    unavailable = "Nedostupné"

    # Matchup results screen
    matchup_deck_heading = "BALÍČEK {side}"
    matchup_deck_default = "Balíček {side}"
    matchup_id_unavailable = "nedostupné"
    matchup_composition_unavailable = "Složení není k dispozici"
    matchup_no_cards = "V aktuálně uloženém balíčku nejsou žádné karty"
    matchup_fixed_decks = "OBA PEVNÉ BALÍČKY"
    matchup_gen_games = "Gen. {generation} · her: {games}"
    matchup_cell_draw = "Remíza {count} · {rate}%"
    matchup_checkpoints_title = "KONTROLNÍ BODY · VYVÁŽENÉ STRANY"
    matchup_evaluation_pending = "Vyhodnocení čeká · zatím žádné shrnutí kontrolních bodů"
    matchup_no_readable = "Žádná čitelná data kontrolních bodů"
    matchup_next_checkpoint = "Další plánovaný kontrolní bod: generace {generation} · čeká"
    matchup_final_reading = "KONEČNÝ VÝSLEDEK"
    matchup_final_pending = "Konečný kontrolní bod čeká"
    matchup_final_note = "Za konečný se považuje jen platný kontrolní bod v požadované poslední generaci."
    matchup_generation_games = "Generace {generation} · her: {games}"
    matchup_rate_a = "Balíček A · {rate}% ({wins}/{games})"
    matchup_rate_b = "Balíček B · {rate}% ({wins}/{games})"
    matchup_rate_draws = "Remízy · {rate}% ({wins}/{games})"
    matchup_change = "Balíček A: {change} bodů od gen. 1"
    matchup_fact_populations_value = "2 se vyvíjejí"
    matchup_fact_genomes = "Genomů / populace / gen."
    matchup_fact_games_genome = "Učebních her / genom / gen."
    matchup_fact_distinct = "Odlišných učebních her / gen."
    matchup_fact_complete = "Dokončené učební generace"
    matchup_fact_plan = "Plán kontrolních bodů (hry)"
    matchup_fact_evidence = "Zaznamenané kontrolní body"
    matchup_value_evidence = "{count} · her: {games}"
    matchup_fact_learning_workload = "Zátěž učení"
    matchup_fact_evaluation_workload = "Zátěž vyhodnocení"
    matchup_fact_overall_workload = "Celková zátěž"
    matchup_fact_completed = "Odhad dokončeného"
    matchup_value_planned_approx = "~{count} plánováno"
    matchup_value_planned = "{count} plánováno"
    matchup_value_games_approx = "~{count} her"
    matchup_loading = "Načítání výsledků souboje…"

    # Counter results screen
    counter_run_source = "Běh protibalíčků · {name}"
    counter_cards_distinct = "Karet: {total} · různých: {distinct}"
    counter_composition_missing = "Uložené složení není k dispozici. Nebyl nahrazen žádný aktuální balíček z databáze."
    counter_composition_comparison = "POROVNÁNÍ SLOŽENÍ"
    counter_label_counter = "Protibalíček"
    counter_label_subject = "Vybraný balíček"
    counter_head_to_head = "VÝSLEDEK PŘÍMÉHO SOUBOJE"
    counter_run = "Běh · {identity}"
    counter_none_evaluated = "Zatím nebyl vyhodnocen žádný protibalíček"
    counter_first_set = "První skutečná sada kandidátů se objeví po dokončení generace protibalíčků."
    counter_result_unavailable_issue = "Výsledek není k dispozici: {issue}"
    counter_win_rate = "Úspěšnost protibalíčku {rate}% · proti {deck}"
    counter_games_line = "{deck} · her s vyváženými stranami: {games}"
    counter_tally = "Protibalíček {counter}  ·  Remízy {draws}  ·  {subject} {subject_wins}"
    counter_value_populations = "2 × {size} · ~{games} učebních her/gen."
    counter_fact_candidates = "Konečné platné kandidáty"
    counter_value_candidates = "{actual} skutečných · {configured} nastavená populace"
    counter_fact_validation = "Ověřovací práce"
    counter_value_validation = "{recorded} zaznamenáno / {planned} plánováno"
    counter_fact_simulations = "Simulace celkem"
    counter_pooled = "Sloučená konečná populace: protibalíčky {counter}, remízy {draws}, testovaný balíček {subject}"
    counter_candidates_title = "KANDIDÁTI NA PROTIBALÍČEK Z POSLEDNÍ GENERACE"
    counter_no_candidates = "Zatím nejsou zaznamenáni žádní platní kandidáti"
    counter_candidate_rate = "{rate}% · her: {games}"
    counter_result_unavailable = "Výsledek není k dispozici"
    counter_shares = "Společné kopie karet: {count}"
    counter_absent = "Chybějící kopie vybraného balíčku: {count}"
    counter_no_comparison = "Pro porovnání není k dispozici žádný vyhodnocený protibalíček"
    counter_none_selected = "Není vybrán žádný protibalíček"
    counter_your_deck = "VÁŠ VYBRANÝ BALÍČEK"
    counter_saved_snapshot = "uložený snímek trénování"
    counter_selected_counter = "VYBRANÝ PROTIBALÍČEK"
    counter_generated_snapshot = "vygenerovaný snímek"
    counter_loading = "Načítání výsledků protibalíčků…"

    # Deck evolution results and adoption
    evolution_run_source = "Běh vývoje DB {id} · {name}"
    evolution_adopt_only_completed = "Balíčky lze převzít jen z dokončených výsledků"
    adopt_receipt_title = "BALÍČEK PŘIDÁN DO MÝCH BALÍČKŮ"
    adopt_receipt_id = "Nové ID uživatelského balíčku: {id}"
    adopt_receipt_composition = "Přesné složení zachováno: karet {count}"
    adopt_receipt_source = "Původní zdroj zůstává beze změny: {source}"
    adopt_receipt_classification = "Ověřené zařazení: Můj balíček · nevygenerovaný AI"
    adopt_receipt_ai = "Natrénovaná AI převzata pro toto přesné složení"
    adopt_receipt_no_ai = "Pro tento zdroj nebyla k dispozici žádná kompatibilní natrénovaná AI"
    adopt_back_results = "Zpět na výsledky"
    adopt_open_editor = "Otevřít v editoru balíčků"
    adopt_save_title = "ULOŽIT KOPII DO MÝCH BALÍČKŮ"
    adopt_source_unchanged = "Vygenerovaný trénovací zdroj zůstane beze změny."
    adopt_new_name = "Název nového balíčku"
    adopt_source = "Zdroj: {source}"
    adopt_composition = "Složení: karet {count} · přesná ID a počty kopií"
    adopt_save_with_ai = "Uložit balíček + natrénovanou AI"
    adopt_save = "Uložit jako můj balíček"
    adopt_open_existing = "Otevřít existující balíček"
    evolution_all_generations = "Všechny generace"
    evolution_generation_n = "Generace {number}"
    evolution_filter_value = "Filtr: {name}"
    training_adopt = "Převzít"
    evolution_run_db = "DB BĚHU {id}"
    evolution_no_generation_rows = "Žádné řádky generací"
    evolution_limitations = "OMEZENÍ HISTORICKÝCH DAT"
    evolution_score_range = "ROZSAH SKÓRE PODLE GENERACE"
    evolution_insufficient_history = "Nedostatečná historie generací"
    evolution_generated_decks = "VYGENEROVANÉ BALÍČKY"
    evolution_filter_all = "všechny generace"
    # Win chance before a match
    outlook_regression = "Podle síly karet: {first_name} {first} % · {second_name} {second} %"
    outlook_neat = "Odhad NEAT: {first_name} {first} % · {second_name} {second} %"
    outlook_label_regression = "Karty"
    outlook_label_neat = "NEAT"
    outlook_chance = "{label} {percent} %"
    outlook_host = "Hostitel"
    outlook_guest = "Host"

    evolution_filter_generation = "generace {number}"
    evolution_decks_stored = "Uloženo: {count} · {filter} · F mění filtr"
    evolution_unscored = "bez skóre"
    evolution_relative = "{score} relativně"
    evolution_selected_composition = "SLOŽENÍ VYBRANÉHO BALÍČKU"
    evolution_no_deck_selected = "Není vybrán žádný vygenerovaný balíček"
    evolution_selected_detail = "{name} · generace {generation} · přesná uložená ID karet"
    evolution_no_composition = "Pro tento historický balíček se nezachovalo žádné obnovitelné složení karet. Převzetí je vypnuto."
    evolution_local_matchups = "MÍSTNÍ SOUBOJE"
    evolution_selected = "Vybráno: {name}"
    evolution_none = "žádný"
    evolution_no_pairings = "Pro tento balíček nejsou naplánované žádné dvojice"
    evolution_matchup_note = "Pozorovaná skóre match_dbt nemají jmenovatele V/R/P. Pro stabilní přímé srovnání spusťte samostatné vyhodnocení souboje s 1 000 hrami."
    evolution_relative_fitness = "{score} relativní fitness"
    evolution_card_adoption = "PŘEBÍRÁNÍ KARET · PRVNÍ VS. POSLEDNÍ GENERACE"
    evolution_no_compositions = "Pro analýzu karet první versus poslední generace nejsou k dispozici žádná obnovitelná složení balíčků."
    evolution_signal_decks = "{first}/{first_total} → {final}/{final_total} balíčků"
    evolution_signal_copies = "průměr kopií, je-li karta přítomna {first} → {final}"
    research_arena_title = "ARÉNA · DOSTUPNÉ HNED"
    research_arena_1 = "Dokončení a integrita běhu"
    research_arena_2 = "Rozptyl skóre populace"
    research_arena_3 = "Posuny uložených složení"
    research_arena_4 = "Relativní skóre místních soubojů"
    research_arena_5 = "Zdroj a jmenovatelé"
    research_notebook_title = "NOTEBOOK / PŘEDVÝPOČET"
    research_notebook_1 = "Křivky učení ovladačů"
    research_notebook_2 = "Agregace V/R/P na kontrolních hrách"
    research_notebook_3 = "Archetypy podle složení"
    research_notebook_4 = "Testy replikace s více seedy"
    research_notebook_5 = "Nejistota a citlivost"
    research_missing_title = "PRO TENTO BĚH NEZAZNAMENÁNO"
    research_missing_1 = "Úspěšnost podle potažených karet"
    research_missing_2 = "Úspěšnost podle zahraných karet"
    research_missing_3 = "Příčinné účinky použití schopností"
    research_missing_4 = "Vliv časování po tazích"
    research_missing_5 = "Cesty výsledků podle draka"

    # Training progress screen
    training_historical_run = "Historický běh"
    training_no_log_linked = "K běhu není připojen žádný místní protokol procesu."
    training_no_trainer_messages = "Zatím nejsou zaznamenány žádné zprávy trenéra"
    phase_controller_training = "Trénování ovladače"
    phase_checkpoint_evaluation = "Vyhodnocování vyspělosti ovladače"
    phase_counter_controller_training = "Trénování trvalých ovladačů"
    phase_counter_evolution = "Vývoj protibalíčků"
    phase_matchup_evaluation = "Vyhodnocování souboje balíčků"
    phase_deck_evolution = "Vývoj kandidátských balíčků"
    phase_training = "Trénování"
    phase_completed = "Běh dokončen"
    phase_failed = "Běh selhal"
    phase_cancelled = "Běh zastaven"
    phase_interrupted = "Běh přerušen"
    phase_preparing = "Příprava"
    training_resume = "Pokračovat v trénování"
    training_pause = "Pozastavit trénování"
    training_open = "Otevřít: {what}"
    progress_checkpoint = "Kontrolní bod: vnější generace {generation}"
    progress_generation = "Generace {generation} / {total}"
    progress_waiting_counters = "Čeká se na měřené počítadlo práce"
    progress_current_phase = "Aktuální fáze: {phase}"
    progress_results_unlock = "Výsledky se odemknou po dokončení běhu."
    progress_job_completed = "Závazný stav úlohy: dokončeno"
    progress_artifact_ready = "Běh skončil a jeho výsledky jsou připraveny"
    progress_results_unavailable = "Výsledky nejsou k dispozici"
    progress_preparing_results = "Příprava výsledků…"
    progress_verifying = "Výsledky úlohy se ověřují na pozadí"
    progress_checking_evidence = "Kontrolují se uložená data nedokončeného běhu."
    progress_no_counter = "Trenér zatím nevydal důvěryhodné počítadlo dokončeno/celkem."
    progress_persistent_training = "Trénování trvalých ovladačů"
    progress_candidate_validation = "Aktuální ověřování kandidátů"
    progress_checkpoint_evaluation = "Aktuální vyhodnocení kontrolního bodu"
    progress_reported_work = "Aktuálně hlášená práce"
    progress_nested_learning = "Vnořené učení ovladačů"
    progress_count_unavailable = "Běží · přesný počet není k dispozici"
    progress_value = "{done} / {total} {unit}"
    progress_unit_pairings = "dvojic"
    progress_unit_generations = "generací"
    progress_unit_games = "her"
    progress_unit_units = "jednotek"
    training_eta_estimating = "Odhadování…"
    training_eta_about = "Přibližně {duration}"
    training_arena = "Trénovací aréna"
    training_mission_default = "Trénovací úloha"
    training_detail_coming = "Podrobný pohled bude následovat"


    # Run details dialog
    mission_name_matchup = "Vyhodnocení souboje balíčků"
    detail_run_id = "ID běhu: {value}"
    detail_training_id = "ID trénování: {value}"
    detail_label = "Název: {value}"
    detail_mission = "Úloha: {value}"
    detail_status = "Stav: {status} · zahájeno {started}"
    detail_depth = "Hloubka: {value}"
    detail_progress = "Postup: generace {generation}/{total}"
    detail_seeds = "Seedy: {value}"
    detail_workers = "Pracovní procesy: {workers} · hodnoticích her: {games}"
    detail_decks = "Balíčky: {first} proti {second}"
    detail_selected_deck = "Vybraný balíček: {value}"
    detail_rivals = "Soupeřící balíčky na generaci: {value}"
    detail_checkpoint = "Kontrolní bod: generace {generation}, seed {seed}"
    detail_checkpoint_none = "Kontrolní bod: zatím žádný"
    detail_process = "Proces: {pid} · návratový kód: {code} · soubory: {path}"
    detail_seeds_workers = "Seedy: {seeds} · pracovní procesy: {workers}"
    detail_genomes = "Uložených genomů: {count}"
    detail_best_fitness = "Nejlepší fitness: {value}"
    detail_best_fitness_none = "Nejlepší fitness: nezaznamenáno"
    detail_best_deck = "ID nejlepšího balíčku: {value}"
    detail_finished = "Dokončeno: {end} · popis: {description}"
    detail_not_applicable = "Netýká se"
    detail_not_assigned = "Zatím nepřiděleno"
    detail_not_running = "neběží"
    detail_unknown = "Neznámé"
    detail_no = "Ne"
    detail_depth_evolution = "{outer} vnějších × {inner} generací ovladačů"
    detail_depth_counter = "{outer} protibalíčků × {inner} trvalých generací ovladačů"
    detail_depth_matchup = "{inner} generací ovladačů"
    detail_depth_other = "{count} generací"

    # Training menu messages and dialogs
    training_launch_in_progress = "Spuštění trénování již probíhá"
    training_fix_highlighted = "Opravte zvýrazněná nastavení"
    training_started = "Spuštěno: {job}"
    training_refresh_failed = "Běhy se nepodařilo obnovit: {error}"
    training_launch = "Spustit"
    training_stop_title = "Zastavit tento trénovací běh?"
    training_stop_detail_process = "Trénovací proces spuštěný z aplikace bude zastaven."
    training_stop_detail_kept = "Dokončené výstupy a protokoly zůstanou na disku."
    training_stopping_safely = "Bezpečné zastavování trénování…"
    training_stop_failed = "Trénování se nepodařilo zastavit: {error}"
    training_already_finished = "Trénování již skončilo"
    training_stopped_kept = "Trénování zastaveno; výstupy a protokoly byly zachovány"
    training_delete_stop_first = "Před smazáním tento běh zastavte"
    training_delete_title = "Smazat tento trénovací běh?"
    training_delete_detail_data = "Uložená data trénování, protokoly a výstupy aplikace budou smazány."
    training_delete_detail_decks = "Balíčky již převzaté do Mých balíčků zůstanou zachovány."
    training_delete_confirm = "Smazat běh"
    training_deleting = "Mazání trénovacího běhu…"
    training_delete_failed = "Trénovací běh se nepodařilo smazat: {error}"
    training_deleted = "Trénovací běh smazán"
    training_resumed = "Vývoj balíčků pokračuje od vnější generace {generation}"
    training_resume_failed = "V trénování se nepodařilo pokračovat: {error}"
    training_pause_title = "Pozastavit vývoj balíčků?"
    training_pause_detail_resume = "Pokračování začne od vnější generace {generation} (seed {seed})."
    training_pause_detail_discard = "Veškerá nedokončená práce po tomto kontrolním bodu bude zahozena."
    training_pause_detail_restart = "Z kontrolního bodu půjde pokračovat i po restartu systému."
    training_pause_confirm = "Pozastavit u kontrolního bodu"
    training_pausing = "Pozastavování u posledního kontrolního bodu vnější generace…"
    training_pause_failed = "Trénování se nepodařilo pozastavit: {error}"
    training_paused_at = "Trénování pozastaveno u vnější generace {generation}; pozdější práce byla zahozena"

    # Run library filter dialog
    filter_title = "Filtrovat trénovací běhy"
    filter_hint = "Možnost změníte šipkami vlevo/vpravo, poté filtr použijte"
    filter_row_status = "Stav: {value}"
    filter_row_mission = "Úloha: {value}"
    filter_row_origin = "Zdroj: {value}"
    filter_row_started = "Zahájeno: {value}"
    filter_row_generations = "Generace: {value}"
    filter_clear = "Zrušit filtry"
    filter_apply = "Použít filtry"
    training_sort_by = "Řadit podle: {field}"

    # Presets
    training_quick_check = "Rychlá kontrola"

    # Deck editor, deck list and NEAT config messages
    editor_save_failed = "Uložení selhalo: {error}"
    editor_advisor_unavailable = "Poradce není k dispozici: {error}"
    editor_load_failed = "Načtení selhalo: {error}"
    editor_loaded = "Balíček načten"
    decks_load_all_failed = "Balíčky se nepodařilo načíst: {error}"
    decks_rename_failed = "Přejmenování selhalo: {error}"
    decks_delete_failed = "Smazání selhalo: {error}"
    advanced_restored = "{name}: obnoveny výchozí hodnoty"
    advanced_applied = "Nastavení NEAT použito · přepsaných hodnot: {count}"
    advanced_defaults = "Nastavení NEAT používá výchozí hodnoty"
    advanced_saved = "Uloženo pojmenované nastavení: {name}"
    advanced_loaded = "Načteno: {name}"
    advanced_save_title = "Uložit pojmenované nastavení"
    advanced_name_placeholder = "Název nastavení"
    advanced_load_title = "Načíst pojmenované nastavení"
    advanced_page_hint = "Strana {page}/{pages} · vlevo/vpravo"

    # Messages the network layer writes in English (see Language.translate)
    messages = {
        # connection and address errors
        "Connection timed out; verify the address, port, and firewall": "Časový limit spojení vypršel; zkontrolujte adresu, port a firewall",
        "Connection refused; verify that the host lobby is open and the port matches": "Spojení bylo odmítnuto; ověřte, že je místnost hostitele otevřená a port souhlasí",
        "Host name could not be resolved; check the address spelling": "Název hostitele nelze přeložit; zkontrolujte pravopis adresy",
        "Host is unreachable; confirm that both players are on the same LAN": "Hostitel není dostupný; ověřte, že jsou oba hráči ve stejné síti LAN",
        "LAN port is already in use; choose another port in Settings": "LAN port je již používán; zvolte jiný port v Nastavení",
        "The operating system blocked the LAN socket; check firewall permissions": "Operační systém zablokoval LAN soket; zkontrolujte oprávnění firewallu",
        "Connection failed; verify the LAN address, port, and firewall settings": "Připojení selhalo; zkontrolujte LAN adresu, port a nastavení firewallu",
        "Host address cannot be empty": "Adresa hostitele nesmí být prázdná",
        "IPv6 addresses with a port must use [address]:port": "IPv6 adresa s portem musí mít tvar [adresa]:port",
        "Unexpected text after IPv6 address": "Za IPv6 adresou je nečekaný text",
        "LAN port must be a number": "LAN port musí být číslo",
        "Host address must contain 1-253 characters": "Adresa hostitele musí mít 1–253 znaků",
        "LAN port must be between 1024 and 65535": "LAN port musí být mezi 1024 a 65535",
        # lobby and deck sharing
        "The selected host deck is invalid": "Vybraný balíček hostitele není platný",
        "Select a valid deck before becoming ready": "Před potvrzením připravenosti vyberte platný balíček",
        "Application version mismatch": "Verze aplikace se neshoduje",
        "Guest name must contain 1-24 characters": "Jméno hosta musí mít 1–24 znaků",
        "Guest must complete the handshake first": "Host musí nejdříve dokončit navázání spojení",
        "The selected guest deck is invalid": "Vybraný balíček hosta není platný",
        "Guest must select a valid deck before becoming ready": "Host musí před potvrzením připravenosti vybrat platný balíček",
        "The selected deck does not exist": "Vybraný balíček neexistuje",
        "Guest deck composition is missing or malformed": "Složení balíčku hosta chybí nebo je poškozené",
        # connection events
        "Peer disconnected": "Protistrana se odpojila",
        "LAN peer timed out": "Časový limit protistrany vypršel",
        "Connection closed": "Spojení bylo uzavřeno",
        "Host closed the LAN session": "Hostitel ukončil LAN relaci",
        "Client left the LAN session": "Host opustil LAN relaci",
        "Online server is not connected": "Online server není připojen",
        "Online server disconnected": "Online server se odpojil",
        "Online server timed out": "Časový limit online serveru vypršel",
        # relay server
        "Join a complete lobby before sending match traffic": "Před odesláním herních dat se připojte do úplné místnosti",
        "The other player is no longer connected": "Druhý hráč již není připojen",
        "Only the lobby host can start a match": "Zápas může zahájit jen hostitel místnosti",
        "The other player left the lobby": "Druhý hráč opustil místnost",
        "The other player disconnected": "Druhý hráč se odpojil",
        "Server is full": "Server je plný",
        "The server could not process that request": "Server nemohl požadavek zpracovat",
        "Player left the match": "Hráč opustil zápas",
        # match
        "Match cancelled": "Zápas byl zrušen",
        "Match interrupted": "Zápas byl přerušen",
        "Player action timed out": "Časový limit tahu hráče vypršel",
        "Guest is not connected": "Host není připojen",
        "Guest disconnected": "Host se odpojil",
        "Host disconnected": "Hostitel se odpojil",
        "Guest did not respond before the action timeout": "Host nereagoval před vypršením časového limitu tahu",
        "Guest left the match": "Host opustil zápas",
        "Host ended the match": "Hostitel ukončil zápas",
        "The host ended the match": "Hostitel ukončil zápas",
        "Match closed": "Zápas byl uzavřen",
        "Host rejected the action": "Hostitel akci odmítl",
        "Disconnected from host": "Spojení s hostitelem bylo ukončeno",
        # training results, run lifecycle and presentation
        "Preparing results…": "Příprava výsledků…",
        "Result artifact verified": "Výstup výsledků ověřen",
        "Usable partial evidence verified": "Použitelná částečná data ověřena",
        "Results are unavailable for this run state": "Výsledky nejsou pro tento stav běhu k dispozici",
        "Preparing results… waiting for the training database run ID": "Příprava výsledků… čeká se na ID běhu v trénovací databázi",
        "Training database is unavailable": "Trénovací databáze není dostupná",
        "No stored Evolution evidence was found for this run": "Pro tento běh nebyla nalezena žádná uložená data vývoje",
        "Preparing results… the training database is not finalized": "Příprava výsledků… trénovací databáze ještě není dokončena",
        "Evolution finished without stored genomes or deck compositions": "Vývoj skončil bez uložených genomů nebo složení balíčků",
        "The unfinished Evolution run has no completed deck pairings": "Nedokončený běh vývoje nemá žádné dokončené dvojice balíčků",
        "Evolution evidence verified": "Data vývoje ověřena",
        "Preparing results… waiting for the completed summary": "Příprava výsledků… čeká se na dokončené shrnutí",
        "This unfinished run has no usable result summary": "Tento nedokončený běh nemá použitelné shrnutí výsledků",
        "Preparing results… the summary is still unreadable": "Příprava výsledků… shrnutí je stále nečitelné",
        "This unfinished run has an unreadable result summary": "Tento nedokončený běh má nečitelné shrnutí výsledků",
        "The result summary has an invalid format": "Shrnutí výsledků má neplatný formát",
        "The completed counter run contains no candidate results": "Dokončený běh protibalíčků neobsahuje žádné výsledky kandidátů",
        "Counter candidates are missing a valid composition or W/D/L sample": "Kandidátům na protibalíček chybí platné složení nebo vzorek V/R/P",
        "Partial counter candidate evidence verified": "Částečná data kandidátů na protibalíček ověřena",
        "Counter candidate results verified": "Výsledky kandidátů na protibalíček ověřeny",
        "Final Duel checkpoint verified": "Konečný kontrolní bod souboje ověřen",
        "The completed Duel summary has no valid final checkpoint": "Dokončené shrnutí souboje nemá platný konečný kontrolní bod",
        "The unfinished Duel run has no valid evaluation checkpoint": "Nedokončený běh souboje nemá platný vyhodnocovací kontrolní bod",
        "Unknown training mission": "Neznámá trénovací úloha",
        "Matchup values are generation-local relative fitness scores, not win rates.": "Hodnoty soubojů jsou relativní skóre fitness v rámci generace, ne úspěšnosti.",
        "A fixed benchmark was not recorded; deeper controller analysis belongs in the run notebook or raw SQL.": "Pevný srovnávací test nebyl zaznamenán; hlubší analýza ovladačů patří do notebooku běhu nebo do surového SQL.",
        "Counter NEAT results": "Výsledky protibalíčků (NEAT)",
        "Counter SDE results": "Výsledky protibalíčků (SDE)",
        "Duel results": "Výsledky souboje",
        "Evolution NEAT results": "Výsledky vývoje (NEAT)",
        "Evolution SDE results": "Výsledky vývoje (SDE)",
        "results": "výsledky",
        "Missing or invalid W / D / L data": "Chybí nebo jsou neplatná data V / R / P",
        "No evaluation games were recorded": "Nebyly zaznamenány žádné hodnoticí hry",
        "W + D + L does not match the recorded game count": "V + R + P neodpovídá zaznamenanému počtu her",
        "The summary contains no readable checkpoint rows.": "Shrnutí neobsahuje žádné čitelné řádky kontrolních bodů.",
        "The requested final checkpoint is incomplete or malformed.": "Požadovaný konečný kontrolní bod je neúplný nebo poškozený.",
        "Missing, invalid, or zero-game candidate result": "Výsledek kandidáta chybí, je neplatný nebo má nula her",
        "W + D + L does not match the candidate game count": "V + R + P neodpovídá počtu her kandidáta",
        "saved shared-card count disagrees with card snapshots": "uložený počet sdílených karet nesouhlasí se snímky karet",
        "Training database row is not marked complete": "Řádek trénovací databáze není označen jako dokončený",
        # messages with placeholders
        "UI training job {job} is running": "Trénovací úloha {job} spuštěná z aplikace právě běží",
        "Training run {id} no longer exists": "Trénovací běh {id} již neexistuje",
        "Results could not be loaded: {error}": "Výsledky se nepodařilo načíst: {error}",
        "Analytics could not be loaded: {error}": "Analytiku se nepodařilo načíst: {error}",
        "Could not verify Evolution results: {error}": "Výsledky vývoje se nepodařilo ověřit: {error}",
        "Partial Evolution evidence verified · {decks} stored decks · {pairings} scored pairings": "Částečná data vývoje ověřena · uložených balíčků: {decks} · ohodnocených dvojic: {pairings}",
        "Partial Duel evidence verified through generation {generation}": "Částečná data souboje ověřena do generace {generation}",
        "Deck compositions are unavailable: {error}": "Složení balíčků nejsou k dispozici: {error}",
        "Run matchup evidence is unavailable: {error}": "Data soubojů běhu nejsou k dispozici: {error}",
        "{count} stored decks have no composition rows": "Uložené balíčky bez řádků složení: {count}",
        "Generation {generation}: {issue}": "Generace {generation}: {issue}",
        "Unknown message type: {type}": "Neznámý typ zprávy: {type}",
        "Duplicate or out-of-order sequence {number}": "Duplicitní nebo neuspořádané pořadí zprávy {number}",
        # training service errors
        "No completed outer-generation checkpoint exists": "Neexistuje žádný dokončený kontrolní bod vnější generace",
        "This Deck Evolution checkpoint cannot be resumed": "Z tohoto kontrolního bodu vývoje balíčků nelze pokračovat",
        "The paused checkpoint is missing resume metadata": "Pozastavenému kontrolnímu bodu chybějí údaje pro pokračování",
        "Stop the training run before deleting it": "Před smazáním trénovací běh zastavte",
        "Refusing to delete an invalid training job path": "Odmítnuto smazání neplatné cesty trénovací úlohy",
        # run library filter and sort options
        "Date": "Datum",
        "Name": "Název",
        "Status": "Stav",
        "Mission": "Úloha",
        "All statuses": "Všechny stavy",
        "Running": "Běží",
        "Completed": "Dokončené",
        "Needs attention": "Vyžaduje pozornost",
        "All missions": "Všechny úlohy",
        "Evolve counter NEAT": "Vývoj protibalíčku (NEAT)",
        "Evolve counter SDE": "Vývoj protibalíčku (SDE)",
        "Matchup evaluation": "Vyhodnocení souboje balíčků",
        "Deck evolution NEAT": "Vývoj balíčků (NEAT)",
        "Deck evolution SDE": "Vývoj balíčků (SDE)",
        "All origins": "Všechny zdroje",
        "UI-launched runs": "Běhy spuštěné z aplikace",
        "Database history": "Historie z databáze",
        "Any time": "Kdykoli",
        "Last 24 hours": "Posledních 24 hodin",
        "Last 7 days": "Posledních 7 dní",
        "Last 30 days": "Posledních 30 dní",
        "Any generation count": "Libovolný počet generací",
        "10+ generations": "10+ generací",
        "25+ generations": "25+ generací",
        "40+ generations": "40+ generací",
        "65+ generations": "65+ generací",
        # deck rules (cards/deck.py)
        "Card not found in deck.": "Karta v balíčku nenalezena.",
        "Deck may contain at most {count} cards.": "Balíček smí obsahovat nejvýše {count} karet.",
        "Deck must contain at least {count} cards.": "Balíček musí obsahovat alespoň {count} karet.",
        "Legendary card '{name}' may appear only once.": "Legendární karta „{name}“ se smí vyskytnout jen jednou.",
        "Card '{name}' may appear at most 4 times.": "Karta „{name}“ se smí vyskytnout nejvýše čtyřikrát.",
        # adopting a trained deck
        "Enter a name for the new deck": "Zadejte název nového balíčku",
        "Deck names may contain at most 32 characters": "Název balíčku smí mít nejvýše 32 znaků",
        "Deck names cannot contain control characters": "Název balíčku nesmí obsahovat řídicí znaky",
        "The saved source composition is missing card IDs": "V uloženém zdrojovém složení chybí ID karet",
        "A user deck with this name already exists": "Uživatelský balíček s tímto názvem již existuje",
        "This exact composition already exists in My decks": "Přesně toto složení už v Mých balíčcích existuje",
        "Cannot copy this historical deck; missing cards: {cards}": "Tento historický balíček nelze zkopírovat; chybějící karty: {cards}",
        "The exact historical composition is not a valid user deck: {error}": "Přesné historické složení není platný uživatelský balíček: {error}",
        "Stored composition signature does not match the historical deck": "Podpis uloženého složení neodpovídá historickému balíčku",
        "The saved copy could not be verified as a user deck": "Uloženou kopii se nepodařilo ověřit jako uživatelský balíček",
        "The persisted card composition failed verification": "Uložené složení karet neprošlo ověřením",
        "Could not adopt the trained AI: {error}": "Natrénovanou AI se nepodařilo převzít: {error}",
        "Could not save the deck copy: {error}": "Kopii balíčku se nepodařilo uložit: {error}",
        # NEAT configuration editor
        "Enter a configuration name": "Zadejte název nastavení",
        "Configuration name must contain at most 48 characters": "Název nastavení smí mít nejvýše 48 znaků",
        "That configuration name already exists": "Toto jméno nastavení již existuje",
        "Named configuration is unavailable for this mission": "Pojmenované nastavení není pro tuto úlohu k dispozici",
        "Deck builder": "Sestavovač balíčků",
        "Controller / evaluator": "Ovladač / vyhodnocovač",
        # card colours and the colour choice of ChooseManaOn
        "Red": "Červená",
        "Blue": "Modrá",
        "Black": "Černá",
        "Green": "Zelená",
        # card abilities: name and rules text shown when a card is inspected
        "Attack Next": "Útok vpřed",
        "Atacks card directly in front of him": "Zaútočí na kartu přímo před sebou.",
        "Attack forward when the dragon appears": "Útok vpřed při příchodu draka",
        "When a dragon appears, attack the character in front. If it dies, move forward and continue attacking.": "Když se objeví drak, zaútočí na postavu před sebou. Pokud zemře, posune se dopředu a útočí dál.",
        "Black mana is also active": "Černá mana je také aktivní",
        "While this card is in play, all cards behave as though black mana were also active.": "Dokud je tato karta ve hře, všechny karty se chovají, jako by byla aktivní i černá mana.",
        "Block mana effects": "Blokuje účinky many",
        "While this card is in play, real and additionally activated mana colors have no effect.": "Dokud je tato karta ve hře, skutečné i dodatečně aktivované barvy many nemají žádný účinek.",
        "Blue mana is also active": "Modrá mana je také aktivní",
        "While this card is in play, all cards behave as though blue mana were also active.": "Dokud je tato karta ve hře, všechny karty se chovají, jako by byla aktivní i modrá mana.",
        "Get buff from goblins": "Posila od goblinů",
        "Get +1/1 for each goblin on board.": "Získá +1/+1 za každého goblina na desce.",
        "Choose an additional mana": "Zvolí další manu",
        "Choose red, black, or blue mana when this enters play.": "Při vstupu do hry vyberte červenou, černou nebo modrou manu.",
        "First dragon-eaten fanatic wins a draw": "První drakem pozřený fanatik vyhrává remízu",
        "If the round would be a draw, the owner of the first Dragon Fanatic defeated directly in dragon combat wins the round.": "Pokud by kolo skončilo remízou, vyhrává ho majitel prvního Dračího fanatika přímo poraženého v souboji s drakem.",
        "Eat First": "Pozře první",
        "Removes the first card from the board.": "Odstraní první kartu z desky.",
        "Eat the character in front": "Pozře postavu před sebou",
        "When this enters play, eat the character directly in front.": "Při vstupu do hry pozře postavu přímo před sebou.",
        "Eat the healthiest characters": "Pozře nejzdravější postavy",
        "When this enters play, eat every other character tied for the highest health in the row.": "Při vstupu do hry pozře všechny ostatní postavy se stejně nejvyšším zdravím v řadě.",
        "Front +1 Attack": "Přední +1 útok",
        "Gives +1 attack to all friendly cards in front.": "Dává +1 útok všem spojeneckým kartám před sebou.",
        "Go Before 1": "Předběhne o jednu",
        "Moves this card before the previous card.": "Přesune tuto kartu před předchozí kartu.",
        "Go First": "Jde první",
        "Moves this card to the first position.": "Přesune tuto kartu na první pozici.",
        "Heal dragon by 1": "Vyléčí draka o 1",
        "Heal dragon 1 hp after each round of combat": "Po každém kole boje vyléčí draka o 1 život.",
        "Heal the dragon that eats this": "Vyléčí draka, který ji pozře",
        "A dragon that defeats this card heals to full health.": "Drak, který tuto kartu porazí, se uzdraví na plné zdraví.",
        "Burn All": "Spálí vše",
        "Removes all cards with 1 or less HP.": "Odstraní všechny karty s 1 nebo méně životy.",
        "Hit entering dragon for 2 dmg": "Zraní přicházejícího draka o 2",
        "When dragon is revealed, he immediately suffers 2 dmg": "Když je drak odhalen, okamžitě utrpí 2 zranění.",
        "Blue cards in front hit dragon": "Modré karty vpředu zraní draka",
        "When a dragon enters play, it loses 1 hp for each blue card positioned before this card.": "Když drak vstoupí do hry, ztratí 1 život za každou modrou kartu umístěnou před touto kartou.",
        "Invert board": "Otočí desku",
        "First card becomes last, last becomes first, etc..": "První karta se stane poslední, poslední první atd.",
        "Reverse the row": "Otočí řadu",
        "When this enters play, reverse the entire row.": "Při vstupu do hry otočí celou řadu.",
        "Invert reductions": "Obrátí snížení",
        "Attack and health reductions increase those stats instead.": "Snížení útoku a zdraví tyto hodnoty místo toho zvyšují.",
        "-1/-1 to all black cards": "-1/-1 všem černým kartám",
        "All black cards get -1 attack and -1 health.": "Všechny černé karty dostanou -1 útok a -1 zdraví.",
        "no Ability": "Bez schopnosti",
        "Occupies two spaces": "Zabírá dvě místa",
        "This card occupies two adjacent board spaces.": "Tato karta zabírá dvě sousední místa na desce.",
        "Place a black character beside": "Umístí vedle černou postavu",
        "When this enters play, you may place another black-border character from your hand beside it.": "Při vstupu do hry smíte vedle ní umístit další postavu s černým rámem z ruky.",
        "Place second beside": "Umístí druhou vedle",
        "When this enters play, you may place a second card beside it. You may have only one commander on the board.": "Při vstupu do hry smíte vedle ní umístit druhou kartu. Na desce smíte mít jen jednoho velitele.",
        "+1/+1 from red cards": "+1/+1 od červených karet",
        "Gets +1 attack and +1 hp for every other red card in play.": "Získá +1 útok a +1 život za každou další červenou kartu ve hře.",
        "Red mana is also active": "Červená mana je také aktivní",
        "While this card is in play, all cards behave as though red mana were also active.": "Dokud je tato karta ve hře, všechny karty se chovají, jako by byla aktivní i červená mana.",
        "Replace allied card": "Nahradí spojeneckou kartu",
        "When this enters play, you may replace another allied card and return that card to your hand.": "Při vstupu do hry smíte nahradit jinou spojeneckou kartu a vrátit ji do ruky.",
        "Return as a stronger vampire": "Vrátí se jako silnější upír",
        "The first time this dies outside dragon combat, return it to the same board position with +1/+1.": "Když tato karta poprvé zemře mimo souboj s drakem, vrátí se na stejnou pozici na desce s +1/+1.",
        "Return surviving allies": "Vrátí přeživší spojence",
        "If this survives the round, return every surviving allied character from the board to its owner's hand.": "Pokud tato karta přežije kolo, vrátí každou přeživší spojeneckou postavu z desky majiteli do ruky.",
        "Return on death": "Vrátí se po smrti",
        "When this card dies, it returns to owners hand": "Když tato karta zemře, vrátí se majiteli do ruky.",
        "Shoot a one-health character": "Zastřelí postavu s jedním zdravím",
        "When this enters play, it may destroy any character with 1 health.": "Při vstupu do hry smí zničit libovolnou postavu s 1 zdravím.",
        "Shuffle one side of the row": "Zamíchá jednu stranu řady",
        "When this enters play, choose either player's characters and randomly redistribute them among their occupied positions.": "Při vstupu do hry vyberte postavy jednoho z hráčů a náhodně je přerozdělte mezi jejich obsazené pozice.",
        "Explode on death": "Exploduje po smrti",
        "When hp goes bellow 0, direct neighbors take 2 dmg": "Když životy klesnou pod 0, přímí sousedé utrpí 2 zranění.",
        "Sideways -1": "Do stran -1",
        "Gives -1 attack and -1 hp to adjacent cards. -2 on black mana": "Dává -1 útok a -1 život sousedním kartám. -2 při černé maně.",
        "Weaken neighbors and return stronger": "Oslabí sousedy a vrátí se silnější",
        "Adjacent characters get -1/-1. The first time this dies outside dragon combat, it returns with +1/+1.": "Sousední postavy dostanou -1/-1. Když tato karta poprvé zemře mimo souboj s drakem, vrátí se s +1/+1.",
        "Sideways +1": "Do stran +1",
        "Gives +1 attack and +1 hp to adjacent friendly cards.": "Dává +1 útok a +1 život sousedním spojeneckým kartám.",
        "Stay on board": "Zůstane na desce",
        "If this survives, it remains on the board next round.": "Pokud tato karta přežije, zůstane na desce i v dalším kole.",
        "Fill board with goblins": "Zaplní desku goblíny",
        "Take all goblins from your deck and hand. Place as many as possible on game board left to right. Remaining goblins are discarded.": "Vezměte všechny gobliny z balíčku a ruky. Umístěte jich na desku zleva doprava, kolik se vejde. Zbývající gobliny se zahodí.",
        "Swap and attack": "Prohodí a zaútočí",
        "When this enters play, it may swap with an adjacent character, then attack the character in front.": "Při vstupu do hry se smí prohodit se sousední postavou a poté zaútočit na postavu před sebou.",
        "Swap and support adjacent allies": "Prohodí a podpoří sousední spojence",
        "When this enters play, it may swap with an adjacent character. Adjacent allies get +1/+1.": "Při vstupu do hry se smí prohodit se sousední postavou. Sousední spojenci dostanou +1/+1.",
        "Decrease dragon attack": "Sníží útok draka",
        "Decrease dragon damage by 1, or by 2 on blue mana, while this card is alive": "Dokud je tato karta naživu, sníží zranění draka o 1, při modré maně o 2.",
        # malformed network messages
        "Message exceeds the maximum allowed size": "Zpráva překračuje povolenou velikost",
        "Message is not valid UTF-8 JSON": "Zpráva není platný JSON v UTF-8",
        "Message is missing required fields": "Zprávě chybí povinná pole",
        "Message contains unknown fields": "Zpráva obsahuje neznámá pole",
        "Message fields are invalid": "Pole zprávy jsou neplatná",
        "Invalid frame size": "Neplatná velikost rámce",
    }


LANGUAGE_TYPES = {
    EnglishLanguage.code: EnglishLanguage,
    CzechLanguage.code: CzechLanguage,
}
LANGUAGE_CODES = tuple(LANGUAGE_TYPES)


def get_language(code: str) -> EnglishLanguage:
    return LANGUAGE_TYPES.get(code, EnglishLanguage)()


def next_language_code(code: str, direction: int = 1) -> str:
    try:
        index = LANGUAGE_CODES.index(code)
    except ValueError:
        index = 0
    return LANGUAGE_CODES[(index + direction) % len(LANGUAGE_CODES)]
