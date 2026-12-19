"""AMR GLORY — old next-level matchmaking port.

Only the match-getting logic from the supplied old next-level br_engine.py is
installed here at runtime. Branding, account generation, web/API, UDP play loop
and all other engine behaviour stay in the current encrypted br_engine.py.
"""

# Matchmaking function ported verbatim from the supplied old engine, with
# minimal bridges for the current engine's UDP shard pool and task registry.
_OLD_MATCHMAKING_SOURCE = r'''async def functional_battle_royale(addrs, starter_packet, account_region, client_version,
                                    key, iv, account_id="", account_data=None,
                                    account_level=2, max_reconnects=10, group_id=None):
    ts = _get_team_state(group_id)
    reconnects = 0
    if not addrs or ":" not in str(addrs):
        addrs = "202.81.106.94:39699"
    ip, port = addrs.split(":")
    play_matches: List[asyncio.Task] = []
    no_response_count = 0
    search_attempts = 0
    last_start_time = 0.0
    uid_str = str(account_id)
    current_level = int(account_level or 2)
    consecutive_parse_failures = 0
    current_token = starter_packet
    current_key = key; current_iv = iv
    current_account_data = account_data
    reconnect_count_total = 0
    region_index = 0
    current_search_region = str(account_region or "BD").upper()
    _writer_ref = {"w": None}
    _team_active = {"flag": True}
    _search_started_at = {"t": None}
    session_loaded_at = time.time()

    _last_pm_refresh = {"t": 0.0}

    async def trigger_post_match_refresh():
        try:
            now_pm = time.time()
            if now_pm - _last_pm_refresh["t"] < 15.0:
                return
            _last_pm_refresh["t"] = now_pm
            await asyncio.sleep(4.0)
            cd = bot_state.account_credentials.get(uid_str)
            if cd:
                await refresh_account_profile(cd)
            cb = getattr(bot_state, "on_match_complete_cb", None)
            if cb:
                try:
                    await cb(uid_str)
                except Exception:
                    pass
        except Exception:
            pass

    # =========== LEADER: create  invite-loop  ready  start (with auto-recovery, 4/4 full squad) ===========
    async def _team_coordinator(my_epoch: int):
        try:
            # Wait strictly until ALL 4 bots (TEAM_BOTS) are connected in ts["peers"] before forming a team!
            wait_log_at = time.time()
            while _team_active["flag"]:
                if bot_state.is_paused(uid_str) or ts.get("epoch") != my_epoch:
                    return
                async with ts["lock"]:
                    n = len(ts["peers"])
                    is_leader = (ts["leader_uid"] == uid_str)
                if is_leader and n >= TEAM_BOTS:
                    # Short settle delay to ensure no late lower-UID leader takeover race
                    await asyncio.sleep(0.25)
                    async with ts["lock"]:
                        n = len(ts["peers"])
                        is_leader = (ts["leader_uid"] == uid_str)
                    if is_leader and n >= TEAM_BOTS:
                        break
                elif is_leader and (time.time() - wait_log_at) >= 15.0:
                    print_info(f"⏳ [SQUAD] Waiting for full squad ({n}/{TEAM_BOTS} online) before creating team...")
                    wait_log_at = time.time()
                await asyncio.sleep(0.2 if is_leader else 0.6)

            if not _team_active["flag"] or ts.get("epoch") != my_epoch:
                return

            # Unlimited continuous loop gate (if MAX_CONCURRENT_MATCHES > 0, enforce cap; 0 = unlimited)
            hold_logged = False
            while MAX_CONCURRENT_MATCHES > 0 and _team_active["flag"] and ts.get("epoch") == my_epoch:
                if bot_state.is_paused(uid_str):
                    return
                async with ts["lock"]:
                    is_leader = (ts["leader_uid"] == uid_str)
                if not is_leader:
                    await asyncio.sleep(1.5)
                    continue
                _am = await _get_match_count(uid_str)
                if _am < MAX_CONCURRENT_MATCHES:
                    # Wait briefly (up to 4s) so squad peers finishing the same match also drop < MAX
                    sync_wait_end = time.time() + 4.0
                    while _team_active["flag"] and ts.get("epoch") == my_epoch and time.time() < sync_wait_end:
                        async with ts["lock"]:
                            peer_ids = [p for p in ts["peers"].keys() if p != uid_str]
                        if not peer_ids:
                            break
                        all_peers_ready = True
                        for _p in peer_ids:
                            if (await _get_match_count(_p)) >= MAX_CONCURRENT_MATCHES:
                                all_peers_ready = False
                                break
                        if all_peers_ready:
                            break
                        await asyncio.sleep(0.4)
                    break
                if not hold_logged:
                    print_info(f"⏸️ [SQUAD] {uid_str} holding at {_am}/{MAX_CONCURRENT_MATCHES} live matches")
                    hold_logged = True
                await asyncio.sleep(2.0)

            if not _team_active["flag"] or ts.get("epoch") != my_epoch:
                return
            async with ts["lock"]:
                n = len(ts["peers"])
                if ts["leader_uid"] != uid_str or n < TEAM_BOTS:
                    return

            await asyncio.sleep(TEAM_READY_DELAY)
            print_info(f"👑 [SQUAD] Forming team ({n}/{TEAM_BOTS} online) · Leader: {uid_str}")

            async with ts["lock"]:
                ts["team_code"] = None
                ts["pk_code"] = None
                ts["searching"] = False
                ts["search_started_at"] = None
                ts["last_accept"] = {}

            own_id_num = None
            if current_account_data: own_id_num = current_account_data.get('account_id')
            if not own_id_num:
                try: own_id_num = int(uid_str)
                except Exception: own_id_num = 0

            try:
                pkt = create_team(current_key, current_iv, region=account_region, game_version=client_version)
                if _writer_ref["w"] and not _writer_ref["w"].is_closing():
                    _writer_ref["w"].write(pkt); await _writer_ref["w"].drain()
                    await _team_member_reset(keep_leader=False, ts=ts)
                    await _team_member_join(uid_str, ts=ts, confirmed=True)
            except Exception as e:
                print_error(f"[SQUAD] create_team error: {e}")

            await asyncio.sleep(max(0.4, TEAM_CREATE_WAIT))

            heartbeat_stop = asyncio.Event()
            async def heartbeat_loop():
                while not heartbeat_stop.is_set():
                    try:
                        if _writer_ref["w"] and not _writer_ref["w"].is_closing():
                            pkt = team_fresh(int(own_id_num), current_key, current_iv, region=account_region)
                            _writer_ref["w"].write(pkt); await _writer_ref["w"].drain()
                    except Exception: pass
                    try: await asyncio.wait_for(heartbeat_stop.wait(), timeout=TEAM_HEARTBEAT_INTERVAL)
                    except asyncio.TimeoutError: pass
            hb_task = asyncio.create_task(heartbeat_loop())

            invite_start = time.time()
            cycle = 0
            # STRICT: keep inviting until all 4 are confirmed in team — never start match early
            while time.time() - invite_start < TEAM_INVITE_MAX_TIME:
                if not _team_active["flag"] or ts.get("epoch") != my_epoch or bot_state.is_paused(uid_str):
                    break
                cnt = await _team_member_count(ts=ts)
                conf = await _team_confirmed_count(ts=ts)
                if await _team_is_full(ts=ts):
                    print_success(f"✅ [SQUAD] Full team ready ({conf}/{TEAM_SIZE} confirmed) — all 4 joined!")
                    break
                # Dynamically snapshot peers every cycle so all bots are invited until confirmed in roster
                async with ts["lock"]:
                    live_peers = dict(ts["peers"])
                invite_targets = []
                for peer_uid, info in live_peers.items():
                    if peer_uid == uid_str: continue
                    pa = None
                    try: pa = info["data"].get("account_id")
                    except Exception: pass
                    invite_targets.append(int(pa or peer_uid))
                if USER_GAME_UID:
                    invite_targets.append(int(USER_GAME_UID))

                cycle += 1
                sent_any = False
                for tuid in invite_targets:
                    async with ts["members_lock"]:
                        joined = str(tuid) in ts.get("confirmed_members", set())
                    if joined: continue
                    try:
                        inv = invite_player_in_team(tuid, current_key, current_iv, region=account_region)
                        if _writer_ref["w"] and not _writer_ref["w"].is_closing():
                            _writer_ref["w"].write(inv); await _writer_ref["w"].drain()
                            sent_any = True
                    except Exception as e:
                        if DEBUG_TEAM_PACKETS: print_warning(f"[SQUAD] invite err: {e}")
                    await asyncio.sleep(0.2)
                if cycle == 1 or cycle % 3 == 0 or sent_any:
                    print_info(f"📨 [SQUAD] Waiting 4/4 · joined={cnt} confirmed={conf}/{TEAM_SIZE} (cycle #{cycle})")
                try: await asyncio.wait_for(heartbeat_stop.wait(), timeout=TEAM_INVITE_CYCLE_WAIT)
                except asyncio.TimeoutError: pass

            final_cnt = await _team_member_count(ts=ts)
            final_conf = await _team_confirmed_count(ts=ts)
            heartbeat_stop.set()
            try: hb_task.cancel(); await asyncio.gather(hb_task, return_exceptions=True)
            except Exception: pass

            # HARD GATE: do not proceed to match start unless all 4 confirmed
            if not await _team_is_full(ts=ts):
                if _team_active["flag"] and ts.get("epoch") == my_epoch:
                    await _trigger_squad_restart(
                        ts,
                        f"Incomplete squad (joined={final_cnt}, confirmed={final_conf}/{TEAM_SIZE}) -> wait & rebuild"
                    )
                return

            await asyncio.sleep(TEAM_FINAL_WAIT)
            search_logged = False
            incomplete_since = None
            while _team_active["flag"] and ts.get("epoch") == my_epoch:
                try:
                    if bot_state.is_paused(uid_str): break
                    if MAX_CONCURRENT_MATCHES > 0 and await _get_match_count(uid_str) >= MAX_CONCURRENT_MATCHES:
                        _search_started_at["t"] = None
                        search_logged = False
                        await asyncio.sleep(1.0)
                        continue
                    async with ts["lock"]:
                        if ts["leader_uid"] != uid_str: break
                    # STRICT: never start match until all 4 are confirmed in team
                    if not await _team_is_full(ts=ts):
                        _tcnt = await _team_member_count(ts=ts)
                        _conf = await _team_confirmed_count(ts=ts)
                        if incomplete_since is None:
                            incomplete_since = time.time()
                            print_info(f"⏳ [SQUAD] Holding match start — waiting 4/4 (joined={_tcnt}, confirmed={_conf}/{TEAM_SIZE})")
                        elif (time.time() - incomplete_since) >= 12.0:
                            await _trigger_squad_restart(
                                ts,
                                f"Member dropped/incomplete (joined={_tcnt}, confirmed={_conf}/{TEAM_SIZE}) -> rebuild team"
                            )
                            break
                        await asyncio.sleep(0.6)
                        continue
                    incomplete_since = None

                    oid = current_account_data.get('account_id', own_id_num) if current_account_data else own_id_num
                    try:
                        rdy = ready_for_game(int(oid), current_key, current_iv, region=account_region)
                        if _writer_ref["w"] and not _writer_ref["w"].is_closing():
                            _writer_ref["w"].write(rdy); await _writer_ref["w"].drain()
                    except Exception as e:
                        if DEBUG_TEAM_PACKETS: print_warning(f"[SQUAD] ready err: {e}")
                    await asyncio.sleep(0.35)
                    # Final hard re-check right before start_match_team — abort if not 4/4
                    if not await _team_is_full(ts=ts):
                        continue
                    sm = start_match_team(int(oid), current_key, current_iv, region=account_region)
                    if _writer_ref["w"] and not _writer_ref["w"].is_closing():
                        _writer_ref["w"].write(sm); await _writer_ref["w"].drain()
                        now_s = asyncio.get_running_loop().time()
                        if _search_started_at["t"] is None:
                            _search_started_at["t"] = now_s
                        async with ts["lock"]:
                            ts["searching"] = True
                            if ts.get("search_started_at") is None:
                                ts["search_started_at"] = now_s
                        if not search_logged:
                            print_info(f"⚔️ [SEARCH] Searching BR Ranked match ({current_search_region}, 4/4 squad, {int(MATCH_SEARCH_TIMEOUT)}s timeout)...")
                            search_logged = True
                        try:
                            for _puid in list(ts["peers"].keys()):
                                _pam = await _get_match_count(_puid)
                                if MAX_CONCURRENT_MATCHES <= 0 or _pam < MAX_CONCURRENT_MATCHES:
                                    bot_state.update_status(_puid, "SEARCHING", _pam)
                        except Exception: pass
                except Exception as e:
                    if DEBUG_TEAM_PACKETS: print_warning(f"[SQUAD] start err: {e}")
                try: await asyncio.wait_for(asyncio.sleep(2.5), timeout=3.0)
                except asyncio.TimeoutError: pass
        except asyncio.CancelledError: raise
        except Exception as e:
            print_error(f"[SQUAD] coordinator error: {e}")

    async def _member_match_trigger(my_epoch: int):
        try:
            await asyncio.sleep(TEAM_READY_DELAY + TEAM_MEMBER_START_DELAY)
            while _team_active["flag"] and ts.get("epoch") == my_epoch:
                async with ts["lock"]:
                    is_ldr = (ts["leader_uid"] == uid_str)
                _am = await _get_match_count(uid_str)
                if not is_ldr and (MAX_CONCURRENT_MATCHES <= 0 or _am < MAX_CONCURRENT_MATCHES):
                    break
                await asyncio.sleep(0.7 if is_ldr else 1.0)
            if not _team_active["flag"] or ts.get("epoch") != my_epoch: return
            my_id = current_account_data.get('account_id', uid_str) if current_account_data else uid_str
            while _team_active["flag"] and ts.get("epoch") == my_epoch:
                try:
                    if bot_state.is_paused(uid_str): break
                    async with ts["lock"]:
                        if ts["leader_uid"] == uid_str:
                            await asyncio.sleep(0.7)
                            continue
                    if MAX_CONCURRENT_MATCHES > 0 and await _get_match_count(uid_str) >= MAX_CONCURRENT_MATCHES:
                        _search_started_at["t"] = None
                        await asyncio.sleep(1.0)
                        continue
                    # Members also wait until full 4/4 confirmed before ready
                    if not await _team_is_full(ts=ts):
                        await asyncio.sleep(0.7)
                        continue
                    if _writer_ref["w"] and not _writer_ref["w"].is_closing():
                        try:
                            rdy = ready_for_game(int(my_id), current_key, current_iv, region=account_region)
                            _writer_ref["w"].write(rdy); await _writer_ref["w"].drain()
                            if _search_started_at["t"] is None:
                                _search_started_at["t"] = asyncio.get_running_loop().time()
                            try: bot_state.update_status(uid_str, "SEARCHING", await _get_match_count(uid_str))
                            except Exception: pass
                        except Exception as e:
                            if DEBUG_TEAM_PACKETS: print_warning(f"[SQUAD] member ready err: {e}")
                except Exception: pass
                try: await asyncio.wait_for(asyncio.sleep(2.5), timeout=3.0)
                except asyncio.TimeoutError: pass
        except asyncio.CancelledError: raise
        except Exception: pass

    try:
        while True:
            writer = None; gateway_ping_task = None
            team_coord_task = None; member_trigger_task = None
            try:
                if bot_state.is_paused(uid_str):
                    try: bot_state.update_status(uid_str, "PAUSED", await _get_match_count(uid_str))
                    except Exception: pass
                    await asyncio.sleep(2.0)
                    continue

                if current_account_data:
                    fresh = None
                    lookup_uid = str(current_account_data.get('auth_uid') or current_account_data.get('uid') or "")
                    if lookup_uid:
                        fresh = cache_get(lookup_uid)
                    if not fresh and current_account_data.get('auth_token'):
                        fresh = cache_get(f"tok_{current_account_data['auth_token'][:20]}")
                    if not fresh and current_account_data.get('account_id'):
                        fresh = cache_get(str(current_account_data['account_id']))
                    if fresh:
                        current_account_data = fresh
                        current_key = fresh['aes_ak']; current_iv = fresh['iv_i']
                        current_token = await build_tcp_startup_packet(
                            fresh['account_id'], fresh['token'], fresh['server_time'],
                            current_key, current_iv,
                            region=fresh.get('region', account_region), typ='OnLine')
                        session_loaded_at = time.time()
                        try:
                            lv = int(fresh.get('level', current_level) or current_level)
                            if lv != current_level: current_level = lv
                        except Exception: pass
                    elif (not current_token) or (reconnect_count_total > 0 and (time.time() - session_loaded_at) >= TOKEN_CACHE_TTL):
                        print_warning(f"[FUNC] Cache miss/expired {uid_str} -> re-login")
                        try:
                            if current_account_data.get('auth_uid'):
                                cache_invalidate(str(current_account_data['auth_uid']))
                            if current_account_data.get('auth_token'):
                                cache_invalidate(f"tok_{current_account_data['auth_token'][:20]}")
                        except Exception: pass
                        raise ConnectionError("Cache expired")

                try:
                    if uid_str in bot_state.accounts:
                        ll = int(bot_state.accounts[uid_str].get('level', current_level) or current_level)
                        if ll != current_level:
                            print_info(f"[LEVEL] {uid_str}: {current_level} -> {ll}")
                            current_level = ll
                except Exception: pass

                rip = await resolve_host_cloudflare(ip)
                reader, writer = await asyncio.open_connection(rip, int(port))
                _writer_ref["w"] = writer
                raw_sock = writer.get_extra_info('socket')
                if raw_sock: optimize_tcp_socket(raw_sock)
                await asyncio.sleep(bypass_hello_delay())
                writer.write(bytes.fromhex(current_token)); await writer.drain()
                try:
                    ka = await send_keep_alive(account_region)
                    if ka and not writer.is_closing():
                        writer.write(ka); await asyncio.wait_for(writer.drain(), timeout=3)
                except Exception: pass

                async def func_gateway_keepalive():
                    ka_bytes = await send_keep_alive(account_region)
                    while True:
                        await asyncio.sleep(bypass_ka_jitter(3.0))
                        try:
                            if writer and not writer.is_closing():
                                writer.write(ka_bytes); await writer.drain()
                        except Exception: break
                gateway_ping_task = asyncio.create_task(func_gateway_keepalive())

                # Clean any stale server-side squad before forming a new team.
                if TEAM_MODE:
                    try:
                        _oid_pre = current_account_data.get('account_id', uid_str) if current_account_data else uid_str
                        writer.write(leave_team(int(_oid_pre), current_key, current_iv, region=account_region))
                        await asyncio.wait_for(writer.drain(), timeout=2.0)
                        await asyncio.sleep(0.15)
                    except Exception:
                        pass
                connection_start_time = asyncio.get_running_loop().time()
                last_watchdog_check = connection_start_time
                _search_started_at["t"] = None
                search_attempts = 0
                if account_region:
                    current_search_region = str(account_region).upper()
                elif reconnect_count_total > 0 and (reconnect_count_total % REGION_ROTATE_EVERY_N == 0):
                    region_index = (region_index + 1) % len(REGION_ROTATION_LIST)
                    current_search_region = REGION_ROTATION_LIST[region_index]
                    print_warning(f"[REGION ROTATE] {uid_str} -> {current_search_region}")
                else:
                    current_search_region = REGION_ROTATION_LIST[region_index]

                async with ts["lock"]:
                    my_epoch = int(ts.get("epoch", 0))
                    ts["peers"][uid_str] = {
                        "writer": writer, "data": current_account_data,
                        "key": current_key, "iv": current_iv}
                    ts.setdefault("known_uids", set()).add(uid_str)
                    # Deterministic fixed leader: lock once all TEAM_BOTS UIDs are known so brief match reconnects don't flip leader
                    if len(ts["known_uids"]) >= TEAM_BOTS:
                        ts["fixed_leader"] = min(ts["known_uids"])
                        ts["leader_uid"] = ts["fixed_leader"]
                    elif ts.get("fixed_leader"):
                        ts["leader_uid"] = ts["fixed_leader"]
                    elif ts["leader_uid"] is None or uid_str < str(ts["leader_uid"]):
                        ts["leader_uid"] = uid_str

                print_success(f"🔌 [ONLINE] {uid_str} connected (Lv.{current_level} · {current_search_region})")

                if TEAM_MODE:
                    team_coord_task = asyncio.create_task(_team_coordinator(my_epoch))
                    member_trigger_task = asyncio.create_task(_member_match_trigger(my_epoch))
                else:
                    #  Always Battle Royale
                    await start_game_battle_royale(current_search_region, client_version, writer, current_key, current_iv)
                    _search_started_at["t"] = asyncio.get_running_loop().time()
                    print_info(f"⚔️ [SEARCH] Solo BR Ranked searching ({current_search_region})...")

                recv_buf = bytearray()
                async def _read_next_frame():
                    while True:
                        if len(recv_buf) >= 5:
                            if recv_buf[1] == 0:
                                flen = int.from_bytes(recv_buf[2:5], "big")
                                total_len = 5 + flen
                                if flen <= 262144:
                                    while len(recv_buf) < total_len:
                                        more = await asyncio.wait_for(reader.read(8192), timeout=2.0)
                                        if not more:
                                            raise ConnectionError("closed")
                                        recv_buf.extend(more)
                                    frame = bytes(recv_buf[:total_len])
                                    del recv_buf[:total_len]
                                    return frame
                            frame = bytes(recv_buf)
                            recv_buf.clear()
                            return frame
                        chunk = await asyncio.wait_for(reader.read(8192), timeout=0.3)
                        if not chunk:
                            raise ConnectionError("closed")
                        recv_buf.extend(chunk)

                while True:
                    if TEAM_MODE and int(ts.get("epoch", 0)) != my_epoch:
                        raise ConnectionError("Squad cycle restart")
                    play_matches[:] = [m for m in play_matches if not m.done()]
                    active = await _get_match_count(uid_str)
                    if bot_state.is_paused(uid_str):
                        try: bot_state.update_status(uid_str, "PAUSED", active)
                        except Exception: pass
                        await asyncio.sleep(1.0)
                        last_watchdog_check = asyncio.get_running_loop().time()
                        no_response_count = 0
                        continue

                    holding_max = (MAX_CONCURRENT_MATCHES > 0 and active >= MAX_CONCURRENT_MATCHES)
                    forming_team = (TEAM_MODE and not await _team_is_full(ts=ts))
                    if TEAM_MODE and not forming_team and ts.get("searching") and _search_started_at["t"] is None:
                        _search_started_at["t"] = ts.get("search_started_at") or asyncio.get_running_loop().time()
                    if holding_max:
                        st_label = "IN_MATCH"
                    elif _search_started_at["t"] is not None or (TEAM_MODE and ts.get("searching") and not forming_team):
                        st_label = "SEARCHING"
                    elif active > 0:
                        st_label = "IN_MATCH"
                    elif TEAM_MODE and forming_team:
                        st_label = "IN_TEAM"
                    else:
                        st_label = "ONLINE"
                    try: bot_state.update_status(uid_str, st_label, active)
                    except Exception: pass

                    now = asyncio.get_running_loop().time()
                    any_peer_holding = False
                    if MAX_CONCURRENT_MATCHES > 0 and TEAM_MODE and (forming_team or _search_started_at["t"] is None) and not holding_max:
                        try:
                            async with ts["lock"]:
                                _pids = list(ts["peers"].keys())
                            for _pid in _pids:
                                if await _get_match_count(_pid) >= MAX_CONCURRENT_MATCHES:
                                    any_peer_holding = True
                                    break
                        except Exception:
                            pass
                    # Keep team-wait clock reset while waiting for peers to come online or holding at cap
                    waiting_peers = (TEAM_MODE and len(ts["peers"]) < TEAM_BOTS)
                    if holding_max or any_peer_holding or waiting_peers:
                        connection_start_time = now
                        last_watchdog_check = now
                        no_response_count = 0
                    elif forming_team or _search_started_at["t"] is None:
                        no_response_count = 0
                        if (now - connection_start_time) >= (MATCH_SEARCH_TIMEOUT + 30.0):
                            await _trigger_squad_restart(ts, f"Team wait >{int(MATCH_SEARCH_TIMEOUT+30)}s -> restarting squad")
                            raise ConnectionError("Team wait restart")
                    elif now - last_watchdog_check >= MATCH_WATCHDOG_CHECK:
                        last_watchdog_check = now
                        search_attempts += 1
                        sd = now - _search_started_at["t"]
                        if sd >= 45 and (not TEAM_MODE or ts.get("leader_uid") == uid_str):
                            print_info(f"⏳ [SEARCH] Still searching {int(sd)}s / {int(MATCH_SEARCH_TIMEOUT)}s...")
                        if sd >= MATCH_SEARCH_TIMEOUT or search_attempts >= MAX_SEARCH_ATTEMPTS:
                            await _trigger_squad_restart(ts, f"No match in {int(MATCH_SEARCH_TIMEOUT)}s -> restarting search")
                            raise ConnectionError("Search timeout 90s - restart")

                    try:
                        data = await _read_next_frame()
                    except asyncio.TimeoutError:
                        if not holding_max and not forming_team and _search_started_at["t"] is not None:
                            no_response_count += 1
                            if TEAM_MODE:
                                if no_response_count > TEAM_IDLE_ITERS_TEAM:
                                    raise ConnectionError("Team idle timeout")
                            else:
                                if no_response_count > 120:
                                    raise ConnectionError("idle")
                        continue

                    if not data: raise ConnectionError("closed")
                    hex_data = data.hex()
                    pl = len(data)
                    no_response_count = 0

                    if DEBUG_TEAM_PACKETS and not hex_data.startswith("0300") and not hex_data.startswith("0600"):
                        print_info(f"[RAW-IN {uid_str}] len={pl} prefix={hex_data[:24]}")

                    if hex_data.startswith("0600") and pl > 20:
                        await _process_social_packet(data, current_account_data, tag="MAIN")
                        continue

                    if hex_data.startswith("05") and pl > 10:
                        await _handle_team_invite(hex_data, pl, uid_str, current_account_data,
                                                  current_key, current_iv, writer, ts=ts)
                        continue

                    if hex_data.startswith("0300") and 10 < pl < 30:
                        continue

                    if hex_data.startswith("0300") and pl >= 150:
                        print_success(f"🎯 [MATCH FOUND] {uid_str} ({current_search_region}) -> connecting UDP...")
                        async with ts["lock"]:
                            ts["searching"] = False
                            ts["search_started_at"] = None
                        _search_started_at["t"] = None

                        for tk in (team_coord_task, member_trigger_task):
                            if tk and not tk.done():
                                tk.cancel()
                                try: await tk
                                except asyncio.CancelledError: pass
                        team_coord_task = None; member_trigger_task = None
                        _team_active["flag"] = False

                        try:
                            res = {}
                            try:
                                res = json.loads(await decode_protobuf(hex_data[10:]))
                            except Exception:
                                res = {}
                            if not isinstance(res, dict) or ("5" not in res and "42" not in res):
                                for _moff in (10, 8, 6, 12, 4, 0):
                                    if _moff >= len(hex_data): continue
                                    try:
                                        _cand = decode_protobuf_dict_safe(bytes.fromhex(hex_data[_moff:]))
                                        if isinstance(_cand, dict) and ("5" in _cand or "42" in _cand):
                                            res = _cand
                                            break
                                    except Exception: pass

                            token = udp_key = match_code = server_ip_port = None
                            match_account_id = block_val = None
                            if '42' in res and 'data' in res['42']:
                                match_code = res['42']['data']
                            if '5' in res and 'data' in res['5']:
                                r5 = res['5']['data']
                                server_ip_port = r5.get('2', {}).get('data')
                                udp_key = r5.get('3', {}).get('data')
                                token = r5.get('4', {}).get('data')
                                if '42' in r5: match_code = r5['42']['data']
                            if '1' in res and 'data' in res['1']:
                                match_account_id = res['1']['data']
                            if '5' in res and 'data' in res['5']:
                                block_val = res['5']['data'].get('1', {}).get('data')

                            effective = match_account_id or account_id or "BD_BOT"
                            if token and udp_key and match_code and server_ip_port:
                                try:
                                    async with ts["lock"]:
                                        ts["pk_code"] = str(match_code)
                                        ts["team_code"] = str(match_code)
                                    if DEBUG_TEAM_PACKETS:
                                        print_colored(f"[PK] Room={match_code} Server={server_ip_port} Key={udp_key}", Colors.MAGENTA)
                                except Exception: pass

                                acc_tok = current_account_data.get('access_token', '') if current_account_data else ""
                                #  Always Battle Royale
                                mid, mp = BR_MODE_ID, BR_MAP_ID
                                tag = "BATTLE_ROYALE"
                                thunder, sharma = await build_match_startup_packets(
                                    token, udp_key, match_code, effective, block_val or 0,
                                    server_ip=server_ip_port, region=account_region,
                                    client_version=client_version, access_token=acc_tok,
                                    mode_id=mid, map_id=mp)
                                match_index = await _inc_match(uid_str)
                                try: bot_state.increment_match_started()
                                except Exception: pass
                                total = await _get_total_match_count()

                                if ENABLE_UDP_SHARDING:
                                    new_match = asyncio.create_task(udp_shard_pool.run_match(
                                        server_ip_port, thunder, sharma, udp_key, match_code,
                                        effective, current_search_region, client_version,
                                        current_key, current_iv,
                                        match_index=match_index, on_match_complete=trigger_post_match_refresh,
                                        bot_uid=uid_str))
                                else:
                                    new_match = asyncio.create_task(play_game(
                                        server_ip_port, thunder, sharma, udp_key, match_code,
                                        effective, current_search_region, client_version,
                                        current_key, current_iv,
                                        match_index=match_index, on_match_complete=trigger_post_match_refresh,
                                        bot_uid=uid_str))

                                def _on_match_task_done(_fut, _ts=ts):
                                    _ts['search_stopped'] = False
                                    _ts['consecutive_search_timeouts'] = 0
                                    _ts['search_refresh_cycles'] = 0
                                    _ts['last_timeout_epoch'] = -1
                                    _ts['queue_cooldown_at'] = 0.0
                                    _ts['queue_cooldown_seen'] = False
                                    _ts['server_in_match_hold'] = False

                                try:
                                    new_match.add_done_callback(_on_match_task_done)
                                    register_match_task(uid_str, new_match)
                                    if current_account_data and current_account_data.get('auth_uid'):
                                        register_match_task(str(current_account_data['auth_uid']), new_match)
                                except Exception:
                                    pass
                                play_matches.append(new_match)
                                consecutive_parse_failures = 0
                                active_now = await _get_match_count(uid_str)
                                try: bot_state.update_status(uid_str, "IN_MATCH", active_now)
                                except Exception: pass
                                _mcap = f"{active_now}/{MAX_CONCURRENT_MATCHES}" if MAX_CONCURRENT_MATCHES > 0 else f"{active_now} live"
                                print_success(f"🎯 [MATCH FOUND] {uid_str} ({current_search_region}) -> {server_ip_port} | Match #{match_index} ({_mcap}) · Offline {NEW_MATCH_DELAY:.1f}s -> reload token")

                                # LW FLOW style: detach peer, close TCP, sleep 6s offline, reset reconnects, reload token
                                async with ts["lock"]:
                                    ts["peers"].pop(uid_str, None)
                                await _team_member_leave(uid_str, ts=ts)
                                try: writer.close(); await writer.wait_closed()
                                except Exception: pass
                                await asyncio.sleep(NEW_MATCH_DELAY)
                                reconnects = 0
                                reconnect_count_total += 1
                                break
                            else:
                                consecutive_parse_failures += 1
                                print_warning(f"[FUNC] Non-match big pkt #{consecutive_parse_failures}")
                                if consecutive_parse_failures >= MAX_CONSECUTIVE_PARSE_FAILURES:
                                    consecutive_parse_failures = 0
                                try: writer.close(); await writer.wait_closed()
                                except Exception: pass
                                await asyncio.sleep(NON_MATCH_RECONNECT_DELAY)
                                break
                        except Exception as e:
                            print_error(f"[FUNC] Match parse: {e}")
                            consecutive_parse_failures += 1
                            try: writer.close(); await writer.wait_closed()
                            except Exception: pass
                            await asyncio.sleep(NON_MATCH_RECONNECT_DELAY)
                            break

                    if 30 <= pl <= 40: continue

            except asyncio.CancelledError:
                print_warning(f"[FUNC] Cancelled — cancel {len(play_matches)} UDP")
                for m in play_matches:
                    if not m.done(): m.cancel()
                if play_matches:
                    await asyncio.gather(*play_matches, return_exceptions=True)
                play_matches.clear()
                if gateway_ping_task: gateway_ping_task.cancel()
                async with ts["lock"]:
                    ts["peers"].pop(uid_str, None)
                    if not ts.get("fixed_leader") and ts["leader_uid"] == uid_str:
                        ts["leader_uid"] = min(ts["peers"].keys()) if ts["peers"] else None
                        if DEBUG_TEAM_PACKETS and ts["leader_uid"]:
                            print_info(f"[TEAM] new leader: {ts['leader_uid']}")
                await _team_member_leave(uid_str, ts=ts)
                raise
            except Exception as e:
                if gateway_ping_task: gateway_ping_task.cancel()
                err_s = str(e)
                is_clean_restart = ("restart" in err_s.lower() or "search timeout" in err_s.lower())
                if not is_clean_restart:
                    print_warning(f"🔌 [RECONNECT] {uid_str}: {err_s}")
                play_matches[:] = [m for m in play_matches if not m.done()]
                if writer:
                    try: writer.close(); await writer.wait_closed()
                    except Exception: pass
                if "Cache expired" in err_s:
                    print_warning(f"[LOGIN] Refreshing session for {uid_str}")
                    break
                if is_clean_restart:
                    reconnects = 0
                    await asyncio.sleep(0.7)
                    continue
                reconnect_count_total += 1
                reconnects += 1
                if reconnects > max_reconnects:
                    reconnects = 0
                    await asyncio.sleep(3)
                    continue
                await asyncio.sleep(bypass_human_reconnect_delay(reconnects))
            finally:
                _team_active["flag"] = False
                for tk in (team_coord_task, member_trigger_task):
                    if tk and not tk.done():
                        tk.cancel()
                        try: await tk
                        except (asyncio.CancelledError, Exception): pass
                if gateway_ping_task: gateway_ping_task.cancel()
                if writer:
                    try: writer.close(); await writer.wait_closed()
                    except Exception: pass
                async with ts["lock"]:
                    ts["peers"].pop(uid_str, None)
                    if not ts.get("fixed_leader") and ts["leader_uid"] == uid_str:
                        ts["leader_uid"] = min(ts["peers"].keys()) if ts["peers"] else None
                        if DEBUG_TEAM_PACKETS and ts["leader_uid"]:
                            print_info(f"[TEAM] new leader: {ts['leader_uid']}")
                await _team_member_leave(uid_str, ts=ts)
                _team_active["flag"] = True
    except asyncio.CancelledError:
        for m in play_matches:
            if not m.done(): m.cancel()
        if play_matches: await asyncio.gather(*play_matches, return_exceptions=True)
        play_matches.clear()
        raise'''

_OLD_HELPERS_SOURCE = r'''async def _team_confirmed_count(ts=None):
    """Strict count of members confirmed by server roster / accept."""
    ts = ts or _team_state
    async with ts["members_lock"]:
        return len(ts.get("confirmed_members", set()))


async def _team_is_full(ts=None):
    """True only when all TEAM_SIZE slots are filled AND confirmed."""
    ts = ts or _team_state
    async with ts["members_lock"]:
        members = ts.get("members", set())
        confirmed = ts.get("confirmed_members", set())
        return len(members) >= TEAM_SIZE and len(confirmed) >= TEAM_SIZE
'''

_OLD_MATCHMAKING_CONFIG = {'START_MATCH_INTERVAL': 0.05, 'NEW_MATCH_DELAY': 0.05, 'MAX_CONCURRENT_MATCHES': 0, 'MAX_MATCH_DURATION': 1500, 'MATCH_IDLE_TIMEOUT': 20.0, 'EXP_REFRESH_INTERVAL': 30.0, 'EXP_REFRESH_AFTER_MATCH_DELAY': 1.5, 'MAX_CONSECUTIVE_PARSE_FAILURES': 5, 'NON_MATCH_RECONNECT_DELAY': 0.25, 'BR_MODE_ID': 1, 'BR_MAP_ID': 1, 'MATCH_SEARCH_TIMEOUT': 90.0, 'MATCH_WATCHDOG_CHECK': 15.0, 'REGION_ROTATION_LIST': ['ID', 'SG', 'TH', 'MY', 'VN', 'PH'], 'REGION_ROTATE_EVERY_N': 2, 'MAX_SEARCH_ATTEMPTS': 12, 'TEAM_MODE': True, 'TEAM_SIZE': 4, 'TEAM_BOTS': 4, 'TEAM_PEER_WAIT_TIMEOUT': 12.0, 'TEAM_CREATE_WAIT': 0.35, 'TEAM_INVITE_CYCLE_WAIT': 0.4, 'TEAM_INVITE_MAX_TIME': 45.0, 'TEAM_HEARTBEAT_INTERVAL': 1.5, 'TEAM_IDLE_ITERS_TEAM': 340, 'TEAM_MEMBER_START_DELAY': 0.9, 'TEAM_FINAL_WAIT': 0.35, 'TEAM_READY_DELAY': 0.3, 'DEBUG_TEAM_PACKETS': False}


def install(engine):
    """Install old matchmaking constants + squad helpers + battle-royale loop."""
    for name, value in _OLD_MATCHMAKING_CONFIG.items():
        setattr(engine, name, value)

    ns = engine.__dict__
    exec(compile(_OLD_HELPERS_SOURCE, "<amr_match_patch:old_helpers>", "exec"), ns)
    exec(compile(_OLD_MATCHMAKING_SOURCE, "<amr_match_patch:old_matchmaking>", "exec"), ns)
    return engine.functional_battle_royale
