import os
import re
import threading
import time

import requests
import udi_interface

LOGGER = udi_interface.LOGGER

SCHEMA = '0.7.0'        # node LAYOUT marker (not the plugin version): change it only when the nodes' items change, because that resets the nodes
NODE_ADDRESSES = ('duvet1', 'dvright', 'dvleft')
DEFAULT_GAP_S = 30      # default least time between two commands (setting: command_gap_seconds)
MIN_GAP_FLOOR_S = 10    # the gap can never be set below this
REFRESH_EVERY_S = 60    # Refresh Now works at most this often
POST_READ_DELAY_S = 2    # status read this long after a command, like the app does
START_QUIET_S = 300      # no regular status checks for the first 5 minutes after the plugin starts (or leaves safe mode)
FIRST_CHECK_S = 60       # one early connection check this long after a start, so a duvet that is off is reported soon
HTTP_TIMEOUT = 8
PAUSE_AFTER_MISSES = 3   # failed status reads in a row before polling pauses
PAUSE_S = 600
NOTICE_AFTER_MISSES = 2  # failed regular status reads in a row before the 'connection lost' message (the duvet restarts itself in the morning)
FAIL_LIMIT = 2           # failed commands in a row before Responding turns False
NO_NET_ERRORS = ('ConnectTimeout', 'ConnectionError')   # a command failing like this means the duvet could not be reached at all
DEFAULT_MAX_HEAT = 3     # highest heating level ever sent (setting: max_heat)
DEFAULT_FILL_S = 60      # Make Bed: how long the bed is shown as 'Making Bed' (setting: makebed_fill_seconds)
DEFAULT_COOL_MIN = 5     # then how long it is 'Cooling Down' while the valve vents (setting: makebed_cool_minutes)
BREATHE_COOLDOWN_S = 1800   # one Breathe per 30 minutes at most
DEFAULT_BREATHE_MIN = 2     # setting: breathe_minutes
MAX_BREATHE_MIN = 15        # the longest run seen from the app
DEFAULT_ON_PCT = 100     # setting on_brightness: the light comes on at this percent
EVENT_RESET_S = 1.5      # the Last Event item shows None this long before a new event, so a repeated event is still a change
SAFE_TEXT = ('Smart DuVet: IN SAFE MODE. Nothing is sent to the duvet. To allow commands set safe_mode to no in the plugin '
             'settings, or run Safe Mode Off on the Smart DuVet node.')
RESET_TEXT = ('Smart DuVet: the nodes were reset for a new layout. Restart the plugin once to add them again. '
              'Nodes MAY have moved out of their folders: please check and refile if needed.')
# the values the real app sent on one Breathe press (captured 2026-11-08); tt is the minutes and is filled in at send time.
# What the other values mean is not known.
BREATHE_BODY = {'lof': True, 'tinf': 10, 'tdef': 8, 'ldef': [0, 255, 0, 0], 'tint': 30, 'linf': [255, 0, 0, 255]}
# the only things this plugin ever sends (all seen from the real app)
ALLOWED_PATHS = ('/api/light', '/api/temp/right', '/api/temp/left', '/api/makbednow', '/api/breathe')
# event reported to programs when a command with this tag was sent (setting the brightness reports nothing)
SENT_EVENT = {'LIGHTON': 'LIGHTON', 'LIGHTOFF': 'LIGHTOFF', 'COLOR': 'COLCHG', 'MAKEBED': 'MBSENT', 'BREATHE': 'BRSENT',
              'HEAT': 'HEATSENT', 'COOL': 'COOLSENT', 'OFF': 'OFFSENT'}
# value of the Last Event item (editor sd_event) for each event
EVENT_CODE = {'LIGHTON': 1, 'LIGHTOFF': 2, 'COLCHG': 3, 'MBSENT': 4, 'BRSENT': 5, 'HEATSENT': 6, 'COOLSENT': 7,
              'OFFSENT': 8, 'CMDQ': 9, 'CMDIGN': 10, 'CMDNONET': 11, 'CMDERR': 12}

# Named light colors -> (red, green, blue). Red, Green and Blue are what the app sent; the others are sensible values.
COLORS = {1: (255, 6, 0), 2: (255, 70, 0), 3: (255, 180, 0), 4: (48, 255, 33), 5: (0, 255, 200),
          6: (45, 52, 255), 7: (130, 0, 255), 8: (255, 0, 110), 9: (255, 180, 120)}

_lock = threading.Lock()      # protects the queue
_io = threading.Lock()        # one request to the duvet at a time
_st = {'ctl': None, 'nodes': {}, 'queue': [], 'worker': None, 'stop': False, 'started': 0.0,
       'last_cmd': 0.0, 'last_poll': 0.0, 'misses': 0, 'paused_until': 0.0, 'inflight': False, 'cmd_fail': 0,
       'last_refresh': 0.0, 'first_done': False, 'seen_ok': False, 'undo': None, 'light_on': None,
       'was_safe': False, 'reset_pending': False,
       'safe_posted': False, 'safe_day': '', 'safe_item': None,
       'color': (255, 6, 0), 'bright': 255, 'makebed_at': 0.0, 'breathe_at': 0.0, 'breathe_end': 0.0}


def _params():
    return getattr(_st['ctl'], '_params', {}) or {}


def _yes(name, default='no'):
    """True when the setting says yes/true/1/on; an empty or missing setting counts as `default`."""
    return str(_params().get(name) or default).strip().lower() in ('yes', 'true', '1', 'on')


def _safe():
    """Safe mode (ON by default: yes, empty or missing): nothing at all is sent to the duvet (no status reads,
    no commands). Only an explicit no/false/0/off turns it off."""
    return _yes('safe_mode', 'yes')


def _on_bright():
    """Brightness (0-255) the light comes on at: the on_brightness setting in percent (1-100, default 100)."""
    try:
        pct = float(str(_params().get('on_brightness') or DEFAULT_ON_PCT).replace('%', '').strip())
    except (TypeError, ValueError):
        pct = DEFAULT_ON_PCT
    pct = max(1.0, min(100.0, pct))
    return int(round(pct * 255.0 / 100.0))


def _safe_notice(force=False):
    """The blue safe-mode message on the plugin page. While safe mode is on it is posted at every plugin start
    (force), when safe mode is switched on, and once a day (first check after midnight); a message the person
    has cleared stays cleared until one of those. It is deleted when safe mode is switched off. The Safe Mode
    item on the bed node is written whenever it changes."""
    ctl = _st['ctl']
    if ctl is None:
        return
    safe = _safe()
    today = time.strftime('%Y-%m-%d')
    try:
        if safe:
            if force or not _st['safe_posted'] or _st['safe_day'] != today:
                ctl.poly.Notices['sd_safe'] = SAFE_TEXT
                _st['safe_posted'] = True
                _st['safe_day'] = today
        elif _st['safe_posted'] or force:
            ctl.poly.Notices.delete('sd_safe')
            _st['safe_posted'] = False
    except Exception:
        pass
    item = 1 if safe else 0
    if _st['safe_item'] != item and _st['nodes'].get('bed') is not None:
        _set(_st['nodes'].get('bed'), 'SAFE', item)
        _st['safe_item'] = item


def set_safe_mode(on):
    """Switch safe mode from a node command. It writes the SAME safe_mode setting as the plugin configuration page,
    saving all settings together, and applies it at once. Refused (nothing written) when the settings are not loaded."""
    ctl = _st['ctl']
    if ctl is None:
        return False
    value = 'yes' if on else 'no'
    params = dict(getattr(ctl, '_params', {}) or {})
    if not params.get('duvet_ip'):
        LOGGER.error('Smart DuVet: safe mode was not changed, the settings are not loaded yet; use the plugin settings page')
        return False
    params['safe_mode'] = value
    ctl._params = params
    try:
        from udi_interface import Custom
        Custom(ctl.poly, 'customparams').load(params, True)
        LOGGER.warning('Smart DuVet: safe mode set to %s from the node and saved in the plugin settings', value)
    except Exception as e:
        LOGGER.error('Smart DuVet: safe mode set to %s but it could not be saved (%s: %s); it lasts until the next restart or settings change',
                     value, type(e).__name__, e)
    _safe_notice(True)
    return True


def _notice(lost):
    """Show or clear the 'connection lost' message on the plugin page (blue message and count in the plugin list)."""
    ctl = _st['ctl']
    if ctl is None:
        return
    try:
        if lost:
            ctl.poly.Notices['sd_conn'] = 'Smart DuVet: connection lost, restart plugin'
        else:
            ctl.poly.Notices.delete('sd_conn')
    except Exception:
        pass


def _publish_event(node, event):
    """Also write the event into the node's Last Event item, because the eisy never starts programs from control
    events sent by plugins but does from a changed status. The item goes back to None first (for a moment), so the
    same event twice in a row is still a change. Runs in its own short thread so nothing waits."""
    code = EVENT_CODE.get(event)
    if code is None:
        return

    def run():
        try:
            node.setDriver('LEV', 0, True, True)
            time.sleep(EVENT_RESET_S)
            node.setDriver('LEV', code, True, True)
        except Exception as e:
            LOGGER.error('Smart DuVet: could not write Last Event %s: %s', event, e)

    t = threading.Thread(target=run, daemon=True)
    t.start()


def _report(key, event):
    """Report an event for programs on the node the command belongs to: a side node for the right/left commands,
    else the bed node. Nothing is sent when event is None."""
    if not event:
        return
    nodes = _st['nodes']
    node = nodes.get(key) if key in ('right', 'left') else nodes.get('bed')
    if node is None:
        return
    try:
        node.reportCmd(event)
        LOGGER.info('Smart DuVet: event %s reported for %s', event, key)
    except Exception as e:
        LOGGER.error('Smart DuVet: could not report %s: %s', event, e)
    _publish_event(node, event)


def _report_failure(key, msg):
    """'Command Failed - Off Network' if the duvet could not be reached at all, else 'Command Failed - Error'.
    The plugin never retries; the person should wait before sending the command again."""
    _report(key, 'CMDNONET' if str(msg) in NO_NET_ERRORS else 'CMDERR')


def _gap():
    """Least seconds between two commands: the command_gap_seconds setting (default 30), never below 10."""
    try:
        value = float(_params().get('command_gap_seconds') or DEFAULT_GAP_S)
    except (TypeError, ValueError):
        value = DEFAULT_GAP_S
    return max(float(MIN_GAP_FLOOR_S), value)


def _ip(ctl):
    ip = str((getattr(ctl, '_params', {}) or {}).get('duvet_ip') or '').strip()
    return ip if re.match(r'^\d{1,3}(\.\d{1,3}){3}$', ip) else None


def _poll_every(ctl):
    try:
        return max(300.0, float((getattr(ctl, '_params', {}) or {}).get('poll_minutes') or 10) * 60.0)
    except (TypeError, ValueError):
        return 600.0


def _max_heat():
    try:
        value = int(float(_params().get('max_heat') or DEFAULT_MAX_HEAT))
    except (TypeError, ValueError):
        value = DEFAULT_MAX_HEAT
    return max(0, min(5, value))


def _breathe_enabled():
    return _yes('enable_breathe')


def _breathe_minutes(asked=None):
    """Minutes for one Breathe run: the box on the command if given, else the breathe_minutes setting (default 2); 1 to 15."""
    value = asked
    if value is None:
        try:
            value = int(float(_params().get('breathe_minutes') or DEFAULT_BREATHE_MIN))
        except (TypeError, ValueError):
            value = DEFAULT_BREATHE_MIN
    return max(1, min(MAX_BREATHE_MIN, int(value)))


def _makebed_times():
    """(seconds shown as 'Making Bed', seconds then shown as 'Cooling Down'); never below 30 s and 5 min."""
    params = _params()
    try:
        fill = float(params.get('makebed_fill_seconds') or DEFAULT_FILL_S)
    except (TypeError, ValueError):
        fill = DEFAULT_FILL_S
    try:
        cool = float(params.get('makebed_cool_minutes') or DEFAULT_COOL_MIN) * 60.0
    except (TypeError, ValueError):
        cool = DEFAULT_COOL_MIN * 60.0
    return max(30.0, fill), max(300.0, cool)


def _makebed_state():
    """0 = Idle, 1 = Making Bed, 2 = Cooling Down (a clock; the duvet itself reports no progress)."""
    if _st['makebed_at'] <= 0:
        return 0
    fill, cool = _makebed_times()
    elapsed = time.time() - _st['makebed_at']
    if elapsed < fill:
        return 1
    if elapsed < fill + cool:
        return 2
    return 0


def _set(node, driver, value):
    if node is not None and value is not None:
        node.setDriver(driver, value, True, True)


def update_makebed(node=None):
    node = node if node is not None else _st['nodes'].get('bed')
    if node is not None:
        _set(node, 'MBED', _makebed_state())


def _level(t):
    """temp value -> (mode, level): 6 = off, below 6 = cooling (6 - level), above 6 = heating (level - 6)."""
    try:
        t = int(t)
    except (TypeError, ValueError):
        return None, None
    if t == 6:
        return 0, 0
    if t < 6:
        return 1, min(5, 6 - t)
    return 2, min(5, t - 6)


def _color_index(r, g, b):
    """Name of the light's color by hue: 1 Red, 2 Orange, 3 Yellow, 4 Green, 5 Cyan, 6 Blue, 7 Purple, 8 Pink, 9 White, 0 Custom."""
    mx, mn = max(r, g, b), min(r, g, b)
    if mx < 30:
        return 0
    if (mx - mn) / float(mx) < 0.3:
        return 9
    d = float(mx - mn)
    if mx == r:
        h = (60.0 * ((g - b) / d)) % 360.0
    elif mx == g:
        h = 60.0 * ((b - r) / d) + 120.0
    else:
        h = 60.0 * ((r - g) / d) + 240.0
    if h < 12 or h >= 345:
        return 1
    if h < 35:
        return 2
    if h < 65:
        return 3
    if h < 160:
        return 4
    if h < 200:
        return 5
    if h < 255:
        return 6
    if h < 300:
        return 7
    return 8


class DuvetNode(udi_interface.Node):
    """The bed: light, Make Bed and the Safe Mode switch."""
    id = 'duvet'
    drivers = [
        {'driver': 'ST', 'value': 0, 'uom': 2},
        {'driver': 'SAFE', 'value': 1, 'uom': 25},
        {'driver': 'LEV', 'value': 0, 'uom': 25},
        {'driver': 'LIGHT', 'value': 0, 'uom': 25},
        {'driver': 'LCOL', 'value': 0, 'uom': 25},
        {'driver': 'LRED', 'value': 0, 'uom': 56},
        {'driver': 'LGRN', 'value': 0, 'uom': 56},
        {'driver': 'LBLU', 'value': 0, 'uom': 56},
        {'driver': 'LBRI', 'value': 0, 'uom': 51},
        {'driver': 'MBED', 'value': 0, 'uom': 25},
    ]

    def update(self, info):
        _set(self, 'ST', 1)
        if 'light_onoff' in info:
            _st['light_on'] = bool(info['light_onoff'])
            _set(self, 'LIGHT', 1 if info['light_onoff'] else 0)
        lv = info.get('light_value')
        if lv:
            nums = [int(x) for x in re.findall(r'\d+', str(lv))]
            if len(nums) >= 4:
                r, g, b, bri = [max(0, min(255, n)) for n in nums[:4]]
                _set(self, 'LRED', r)
                _set(self, 'LGRN', g)
                _set(self, 'LBLU', b)
                _set(self, 'LBRI', int(round(bri * 100.0 / 255.0)))
                _set(self, 'LCOL', _color_index(r, g, b))
                _st['color'] = (r, g, b)
                if bri > 0:
                    _st['bright'] = bri

    def cmd_on(self, command=None):
        # Light On: ONE command that turns the light on together with the on_brightness setting (default 100%)
        r, g, b = _st['color']
        bri = _on_bright()
        before = (_st['color'], _st['bright'])
        if enqueue('light', '/api/light', _light_body(True, r, g, b, bri), tag='LIGHTON'):
            _st['undo'] = before      # put back if the command fails
            _st['bright'] = bri
            LOGGER.info('Smart DuVet: Light On sent with brightness %d of 255', bri)

    def cmd_off(self, command=None):
        # Light Off is what the app sends: off + brightness 0
        r, g, b = _st['color']
        enqueue('light', '/api/light', _light_body(False, r, g, b, 0), tag='LIGHTOFF')

    def cmd_bri(self, command):
        pct = max(0, min(100, int(float(command.get('value')))))
        bri = int(round(pct * 255.0 / 100.0))
        r, g, b = _st['color']
        before = (_st['color'], _st['bright'])
        # no event for a brightness change (by design)
        if enqueue('light', '/api/light', _light_body(bri > 0, r, g, b, bri), tag='BRIGHT') and bri > 0:
            _st['undo'] = before      # put back if the command fails
            _st['bright'] = bri

    def cmd_color(self, command):
        rgb = COLORS.get(int(float(command.get('value'))))
        if rgb is None:
            LOGGER.error('Smart DuVet: unknown color %s', command)
            return
        # a light that is off (or not known yet) comes on at on_brightness; a light that is on keeps its brightness
        bri = (_st['bright'] or _on_bright()) if _st['light_on'] else _on_bright()
        before = (_st['color'], _st['bright'])
        if enqueue('light', '/api/light', _light_body(True, rgb[0], rgb[1], rgb[2], bri), tag='COLOR'):
            _st['undo'] = before      # put back if the command fails
            _st['color'] = rgb
            _st['bright'] = bri

    def cmd_makebed(self, command=None):
        state = _makebed_state()
        if state != 0:
            LOGGER.warning('Smart DuVet: Make Bed ignored, the state is %s (only Idle accepts it)',
                           'Making Bed' if state == 1 else 'Cooling Down')
            update_makebed(self)
            _report('bed', 'CMDIGN')
            return
        if not enqueue('makebed', '/api/makbednow', {}, tag='MAKEBED'):
            return      # ignored inside the command gap (or safe mode): no clock
        _st['makebed_at'] = time.time()    # the clock starts once the command is accepted into the queue
        update_makebed(self)
        fill, cool = _makebed_times()
        for delay in (fill + 1.0, fill + cool + 1.0):      # flip the state on schedule
            t = threading.Timer(delay, update_makebed)
            t.daemon = True
            t.start()

    def cmd_breathe(self, command=None):
        if not _breathe_enabled():
            LOGGER.warning('Smart DuVet: Breathe ignored, the enable_breathe setting is not yes')
            _report('bed', 'CMDIGN')
            return
        if _makebed_state() != 0:
            LOGGER.warning('Smart DuVet: Breathe ignored while Make Bed is running')
            _report('bed', 'CMDIGN')
            return
        now = time.time()
        if now < _st['breathe_end'] or now - _st['breathe_at'] < BREATHE_COOLDOWN_S:
            LOGGER.warning('Smart DuVet: Breathe ignored, one press per %d minutes and never during a run', BREATHE_COOLDOWN_S // 60)
            _report('bed', 'CMDIGN')
            return
        asked = None
        try:
            if command is not None and command.get('value') not in (None, ''):
                asked = int(float(command.get('value')))
        except (TypeError, ValueError):
            asked = None
        minutes = _breathe_minutes(asked)
        body = dict(BREATHE_BODY)
        body['tt'] = minutes
        if not enqueue('breathe', '/api/breathe', body, tag='BREATHE'):
            return
        _st['breathe_at'] = now
        _st['breathe_end'] = now + minutes * 60.0 + 120.0    # no status reads until the run is over
        LOGGER.info('Smart DuVet: Breathe for %d minute(s)', minutes)

    def cmd_refresh(self, command=None):
        """Read the status once on request (for example after the SmartDuvet app was used). Reports no event."""
        if _safe():
            LOGGER.warning('Smart DuVet: Refresh Now ignored, safe mode is on')
            return
        now = time.time()
        with _lock:
            busy = _st['inflight'] or bool(_st['queue']) or now - _st['last_cmd'] < _gap()
        if busy:
            LOGGER.warning('Smart DuVet: Refresh Now ignored, a command was sent less than %d seconds ago or is waiting', int(_gap()))
            return
        if now - _st['last_refresh'] < REFRESH_EVERY_S:
            LOGGER.warning('Smart DuVet: Refresh Now ignored, once a minute at most')
            return
        if now < _st['breathe_end']:
            LOGGER.warning('Smart DuVet: Refresh Now ignored while a Breathe run is going')
            return
        if not _io.acquire(blocking=False):
            LOGGER.warning('Smart DuVet: Refresh Now ignored, the duvet is being talked to')
            return
        try:
            _st['last_refresh'] = now
            _st['last_poll'] = now
            _read_info()
        finally:
            _io.release()

    def cmd_safe_on(self, command=None):
        set_safe_mode(True)

    def cmd_safe_off(self, command=None):
        set_safe_mode(False)

    commands = {'DON': cmd_on, 'DOF': cmd_off, 'SETBRI': cmd_bri, 'SETCOLOR': cmd_color, 'MAKEBED': cmd_makebed,
                'BREATHE': cmd_breathe, 'REFRESH': cmd_refresh, 'SAFEON': cmd_safe_on, 'SAFEOFF': cmd_safe_off}


class SideNode(udi_interface.Node):
    """One side of the bed (right or left, as you sit in it): the saved heat/cool setting and its controls."""
    id = 'dvside'
    drivers = [
        {'driver': 'ST', 'value': 0, 'uom': 25},
        {'driver': 'LVL', 'value': 0, 'uom': 25},
        {'driver': 'LEV', 'value': 0, 'uom': 25},
    ]

    def __init__(self, polyglot, primary, address, name, side):
        super().__init__(polyglot, primary, address, name)
        self.side = side

    def update(self, temp_value):
        mode, lvl = _level(temp_value)
        _set(self, 'ST', mode)
        _set(self, 'LVL', lvl)

    def _temp(self, mode, level):
        """mode 'cool', 'heat' or 'off'. 6 = off, cool = 6 - level, heat = 6 + level (heat is capped by max_heat)."""
        level = max(0, min(5, int(level)))
        if mode == 'heat':
            if level > _max_heat():
                LOGGER.warning('Smart DuVet: heating level %d lowered to the max_heat setting %d', level, _max_heat())
                level = _max_heat()
            value = 6 + level
        elif mode == 'cool':
            value = 6 - level
        else:
            value = 6
        tag = 'OFF' if value == 6 else ('HEAT' if value > 6 else 'COOL')
        # turning a side off is never lost to the gap: it waits for the command gap instead of being ignored
        enqueue(self.side, '/api/temp/' + self.side, {'temp_' + self.side: value}, urgent=(value == 6), tag=tag)

    def cmd_cool(self, command):
        self._temp('cool', float(command.get('value')))

    def cmd_heat(self, command):
        self._temp('heat', float(command.get('value')))

    def cmd_off(self, command=None):
        self._temp('off', 0)

    commands = {'COOL': cmd_cool, 'HEAT': cmd_heat, 'OFF': cmd_off}


def _light_body(on, r, g, b, bri):
    return {'light_onoff': bool(on), 'red': int(r), 'green': int(g), 'blue': int(b), 'intensity': int(bri)}


def _http(method, path, body=None):
    """One request to the duvet on its own short-lived connection. Returns (ok, parsed json or text). Never retries.
    In safe mode no request is made at all."""
    if _safe():
        return False, 'safe mode'
    ctl = _st['ctl']
    ip = _ip(ctl) if ctl is not None else None
    if not ip:
        return False, 'no valid duvet_ip set'
    headers = {'Connection': 'close'}
    try:
        if method == 'POST':
            r = requests.post('http://%s%s' % (ip, path), json=body, headers=headers, timeout=HTTP_TIMEOUT)
        else:
            r = requests.get('http://%s%s' % (ip, path), headers=headers, timeout=HTTP_TIMEOUT)
    except requests.RequestException as e:
        return False, type(e).__name__
    if r.status_code != 200:
        return False, 'HTTP %d' % r.status_code
    try:
        return True, r.json()
    except ValueError:
        return True, r.text


def _read_info():
    """Read the status once and update the nodes. Caller holds _io."""
    ok, data = _http('GET', '/api/info')
    nodes = _st['nodes']
    if ok and isinstance(data, dict):
        _st['misses'] = 0
        _st['cmd_fail'] = 0       # the duvet answers again: a stale count of failed commands must not flip Responding back
        _st['seen_ok'] = True
        _st['paused_until'] = 0.0
        _notice(False)
        # only the fields we need are used; nothing else from the reply is kept or logged
        info = {k: data[k] for k in ('temp_right', 'temp_left', 'light_onoff', 'light_value') if k in data}
        if nodes.get('bed') is not None:
            nodes['bed'].update(info)
        if nodes.get('right') is not None and 'temp_right' in info:
            nodes['right'].update(info['temp_right'])
        if nodes.get('left') is not None and 'temp_left' in info:
            nodes['left'].update(info['temp_left'])
        return True
    if data == 'safe mode':
        return False
    _st['misses'] += 1
    # a single missed check is normal (the duvet restarts itself in the morning); show the message after two in a row,
    # or at once if nothing has worked since the plugin started
    if _st['misses'] >= NOTICE_AFTER_MISSES or not _st['seen_ok']:
        _notice(True)
    LOGGER.warning('Smart DuVet status read failed (%s), miss %d', data if not ok else 'unexpected reply', _st['misses'])
    if _st['misses'] >= PAUSE_AFTER_MISSES:
        _st['paused_until'] = time.time() + PAUSE_S
        _set(nodes.get('bed'), 'ST', 0)
    return False


def enqueue(key, path, body, urgent=False, tag=None, quiet=False):
    """Queue one command. Returns True if it was accepted, False if it was ignored (inside the command gap, or safe mode).
    urgent commands (a side turned off) are never ignored by the gap; they wait for it. Safe mode refuses everything.
    tag says which command it is, so the right event can be reported when it has been sent.
    quiet: an automatic command; when it cannot go now it is dropped without a log line or an event."""
    if path not in ALLOWED_PATHS:
        LOGGER.error('Smart DuVet: refused to send to %s', path)
        return False
    if _safe():
        if not quiet:
            LOGGER.warning('Smart DuVet: %s ignored, safe mode is on (nothing is sent to the duvet)', key)
            _report(key, 'CMDIGN')
        return False
    with _lock:
        if urgent:
            _st['queue'] = [q for q in _st['queue'] if q[0] != key]
            _st['queue'].append((key, path, body, tag))
            return True
        ignored = bool(_st['queue']) or _st['inflight'] or time.time() - _st['last_cmd'] < _gap()
        if not ignored:
            _st['queue'].append((key, path, body, tag))
            return True
    if quiet:
        return False
    LOGGER.warning('Smart DuVet: %s ignored, another command was sent less than %d seconds ago or is waiting', key, int(_gap()))
    _report(key, 'CMDIGN')
    return False


def _worker():
    while not _st['stop']:
        item = None
        with _lock:
            if _st['queue']:
                item = _st['queue'].pop(0)
                _st['inflight'] = True
        if item is None:
            time.sleep(0.5)
            continue
        try:
            wait = _st['last_cmd'] + _gap() - time.time()
            if wait > 0:
                time.sleep(wait)
            key, path, body, tag = item
            if _safe():
                # safe mode was switched on while this command waited: drop it, send nothing
                LOGGER.warning('Smart DuVet: %s dropped, safe mode is on', key)
                _report(key, 'CMDIGN')
                continue
            with _io:
                ok, msg = _http('POST', path, body)
                _st['last_cmd'] = time.time()
                bed = _st['nodes'].get('bed')
                if ok:
                    _st['cmd_fail'] = 0
                    _st['seen_ok'] = True
                    if key == 'light':
                        _st['undo'] = None
                    _set(bed, 'ST', 1)
                    _notice(False)
                    busy = 'wait' in str(msg).lower()
                    if busy:
                        LOGGER.warning('Smart DuVet: %s accepted, but the duvet said it is busy (%s)', key, str(msg)[:60])
                        _report(key, 'CMDQ')
                    else:
                        LOGGER.info('Smart DuVet: %s sent', key)
                        _report(key, SENT_EVENT.get(tag))
                    if key == 'breathe':
                        # no status read after Breathe, and none until the run is over
                        _st['paused_until'] = max(_st['paused_until'], _st['breathe_end'])
                    elif not busy and time.time() >= _st['paused_until']:
                        time.sleep(POST_READ_DELAY_S)
                        _read_info()
                else:
                    _st['cmd_fail'] += 1
                    _notice(True)
                    LOGGER.error('Smart DuVet: %s FAILED (%s), not retried', key, msg)
                    if key == 'light' and _st['undo']:
                        _st['color'], _st['bright'] = _st['undo']      # the light did not change: forget the remembered change
                        _st['undo'] = None
                    if key == 'makebed':
                        _st['makebed_at'] = 0.0
                        update_makebed()
                    if key == 'breathe':
                        _st['breathe_end'] = 0.0
                        _st['breathe_at'] = 0.0
                    _report_failure(key, msg)
                    if _st['cmd_fail'] >= FAIL_LIMIT:
                        _set(bed, 'ST', 0)
                        LOGGER.error('Smart DuVet: %d commands in a row failed, Responding is now False', _st['cmd_fail'])
        except Exception as e:
            LOGGER.error('Smart DuVet: worker error: %s: %s', type(e).__name__, e)
        finally:
            _st['inflight'] = False


def _start_worker():
    if _st['worker'] is None or not _st['worker'].is_alive():
        _st['worker'] = threading.Thread(target=_worker, daemon=True)
        _st['worker'].start()


def _side_name(key, default):
    name = str(_params().get(key) or '').strip()[:20] or default
    return name + ' Side'


def ensure_nodes(ctl):
    """Create (or rename) the bed node and the two side nodes. Side names come from right_name / left_name.
    Does nothing while the one-time node reset is waiting for its second start."""
    _st['ctl'] = ctl
    if _st['reset_pending']:
        LOGGER.warning('Smart DuVet: nodes are not added yet, restart the plugin once to finish the node reset')
        return _st['nodes']
    poly = ctl.poly
    wanted = (('bed', 'duvet1', 'Smart DuVet', None),
              ('right', 'dvright', _side_name('right_name', 'Right'), 'right'),
              ('left', 'dvleft', _side_name('left_name', 'Left'), 'left'))
    for key, address, name, side in wanted:
        addr = poly.getValidAddress(address)
        node = poly.getNode(addr)
        if node is None:
            if key == 'bed':
                node = poly.addNode(DuvetNode(poly, ctl.address, addr, poly.getValidName(name)))
            else:
                node = poly.addNode(SideNode(poly, ctl.address, addr, poly.getValidName(name), side))
        elif node.name != name:
            try:
                poly.renameNode(addr, poly.getValidName(name))
                LOGGER.info('Smart DuVet: node renamed to %s', name)
            except Exception as e:
                LOGGER.error('Smart DuVet: rename failed: %s', e)
        _st['nodes'][key] = node
    return _st['nodes']


def _schema_path(ctl):
    return os.path.join(ctl.persist_dir, 'schema.txt')


def _schema_read(ctl):
    try:
        with open(_schema_path(ctl)) as fh:
            return fh.read().strip()
    except OSError:
        return ''


def _schema_write(ctl, text):
    try:
        with open(_schema_path(ctl), 'w') as fh:
            fh.write(text)
    except OSError as e:
        LOGGER.error('Smart DuVet: could not write the node layout marker: %s', e)


def start_phase(ctl):
    _st['ctl'] = ctl
    _st['stop'] = False
    _st['started'] = time.time()
    _st['first_done'] = False
    _st['seen_ok'] = False
    _st['light_on'] = None
    _st['was_safe'] = False
    _st['reset_pending'] = False
    _st['safe_posted'] = False
    _st['safe_day'] = ''
    _st['safe_item'] = None
    _st['nodes'] = {}
    _notice(False)          # a 'connection lost' message left from an earlier run is stale
    marker = _schema_read(ctl)
    if marker not in (SCHEMA, SCHEMA + ':deleted'):
        # one-time node reset for a new layout (the eisy keeps a node's old item list): delete now, add at the next start
        for address in NODE_ADDRESSES:
            try:
                ctl.poly.delNode(ctl.poly.getValidAddress(address))
            except Exception as e:
                LOGGER.error('Smart DuVet: could not delete node %s: %s', address, e)
        time.sleep(8)
        _schema_write(ctl, SCHEMA + ':deleted')
        _st['reset_pending'] = True
        try:
            ctl.poly.Notices['sd_reset'] = RESET_TEXT
        except Exception:
            pass
        _safe_notice(True)
        LOGGER.warning('Smart DuVet: the nodes were deleted for a new layout. Restart the plugin once to add them again.')
        return
    ensure_nodes(ctl)
    if marker != SCHEMA:
        _schema_write(ctl, SCHEMA)
    try:
        ctl.poly.Notices.delete('sd_reset')
    except Exception:
        pass
    _safe_notice(True)
    if _safe():
        LOGGER.warning('Smart DuVet: IN SAFE MODE, nothing is sent to the duvet. Set safe_mode to no in the settings, or run Safe Mode Off on the node, to allow commands.')
    _start_worker()


def stop_worker():
    _st['stop'] = True


def poll(ctl):
    """Called every minute by the platform; only reads the duvet when it is really time. Does nothing in safe mode."""
    if not _st['nodes']:
        return
    if not _st['stop'] and (_st['worker'] is None or not _st['worker'].is_alive()):
        LOGGER.error('Smart DuVet: the command worker had stopped, starting it again')
        _st['inflight'] = False
        _start_worker()
    update_makebed()        # no request to the duvet: just refreshes the Make Bed state by the clock
    _safe_notice()          # re-posts the safe-mode message only once a day
    now = time.time()
    if _safe():
        _st['was_safe'] = True
        return              # safe mode: nothing at all is sent to the duvet
    if _st['was_safe']:
        # safe mode was just switched off: start like a fresh start (early check after a minute, regular checks after five)
        _st['was_safe'] = False
        _st['started'] = now
        _st['first_done'] = False
        _st['seen_ok'] = False
        _st['misses'] = 0
        _notice(False)
        LOGGER.warning('Smart DuVet: safe mode is off; the first status check follows in about a minute')
        return
    if not _st['first_done'] and now - _st['started'] >= FIRST_CHECK_S:
        # one early connection check, so a duvet that is off is reported about a minute after a start
        if _io.acquire(blocking=False):
            try:
                _st['first_done'] = True
                _st['last_poll'] = now
                _read_info()
            finally:
                _io.release()
        return
    if now - _st['started'] < START_QUIET_S:
        return
    if now < _st['paused_until']:
        return
    if now - _st['last_poll'] < _poll_every(ctl):
        return
    if not _io.acquire(blocking=False):
        return   # a command is in progress; try again next minute
    try:
        _st['last_poll'] = now
        _read_info()
    finally:
        _io.release()
