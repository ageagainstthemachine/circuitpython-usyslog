# circuitpython-usyslog

[![CI](https://github.com/ageagainstthemachine/circuitpython-usyslog/actions/workflows/ci.yml/badge.svg)](https://github.com/ageagainstthemachine/circuitpython-usyslog/actions/workflows/ci.yml)

A small syslog client for CircuitPython. It sends log messages from your device to a syslog server over UDP, so you can see what the device is doing without a serial cable.

This is an independent fork of [micropython-usyslog](https://github.com/kfricke/micropython-usyslog), changed to work with CircuitPython. It does not run on MicroPython.

## What you need

- A CircuitPython board with a network connection and a socket pool. Boards with built-in Wi-Fi, such as a Raspberry Pi Pico W or an ESP32-S3 board, use the built-in [`socketpool`](https://docs.circuitpython.org/en/latest/shared-bindings/socketpool/index.html) module, as in the example below. Boards that use a separate network chip get a compatible pool from its library, such as `adafruit_esp32spi.adafruit_esp32spi_socketpool`.
- A syslog server on your network that accepts UDP messages, usually on port 514.

## Install

Download `usyslog.py` from the [latest release](https://github.com/ageagainstthemachine/circuitpython-usyslog/releases/latest) and copy it into the `lib` folder on your `CIRCUITPY` drive.

## Example

```python
import socketpool
import usyslog
import wifi

wifi.radio.connect("my-network", "my-password")
pool = socketpool.SocketPool(wifi.radio)

log = usyslog.UDPClient(pool, "192.168.1.10", hostname="greenhouse", tag="sensors")
log.info("Started")
log.warning("Battery low")
log.log(usyslog.S_ERR, "Pump failed", tag="pump")
log.close()
```

The server receives lines such as `<14>Dec  5 09:08:07 greenhouse sensors: Started`.

You can also use `with usyslog.UDPClient(...) as log:`, which closes the socket for you.

## Recommended settings

- **Always pass the server's address.** The default, `127.0.0.1`, is the device itself, so messages would be lost without an error.
- **Set both `hostname` and `tag`.** The syslog format expects a hostname after the timestamp. Without one, a strict server can mistake the first word of your message for the hostname.
- **Set the clock, or turn timestamps off.** Timestamps come from the device's clock, which is wrong after power-up until you set it, for example with [`adafruit_ntp`](https://docs.circuitpython.org/projects/ntp/en/latest/). With `include_timestamp=False`, most servers use the time the message arrived.
- **Decide what happens when the network drops.** By default a failed send raises `OSError`, which stops your program unless you catch it. Pass `raise_errors=False` to carry on instead.

## Reference

### `UDPClient(pool, ip, port, ...)`

| Argument | Default | Meaning |
|---|---|---|
| `pool` | required | The socket pool to use, such as a `socketpool.SocketPool` |
| `ip` | `"127.0.0.1"` | Address of the syslog server |
| `port` | `514` | UDP port of the syslog server |
| `facility` | `F_USER` | Facility code sent with every message, 0 to 23 |
| `tag` | `None` | Name of your program |
| `hostname` | `None` | Name of your device |
| `include_timestamp` | `True` | Start messages with the device's date and time |
| `raise_errors` | `True` | Raise `OSError` when a send fails; if `False`, `log()` returns `False` |
| `max_length` | `None` | Cut packets to this many bytes, header included. RFC 3164 allows 1024 |

Creating the client looks up the server's address and opens the socket. Errors at that point are always raised.

### Methods

- `log(severity, message, tag=None, hostname=None, include_timestamp=None)` sends one message. The last three replace the client's settings for that message only. It returns `True` once the message is handed to the network.
- `emergency()`, `alert()`, `critical()`, `error()`, `warning()`, `notice()`, `info()` and `debug()` take a message and the same optional settings as `log()`.
- `close()` closes the socket.

Line breaks and other control characters are sent as visible text such as `\n`, so one message always stays one log entry. Tabs are kept.

### Severities

`S_EMERG` (0), `S_ALERT` (1), `S_CRIT` (2), `S_ERR` (3), `S_WARN` (4), `S_NOTICE` (5), `S_INFO` (6), `S_DEBUG` (7)

Values outside 0 to 7 are not rejected, but the server will show the wrong facility and severity. Python `logging` levels (10 to 50) are a different scale, so convert them first.

### Facilities

`F_KERN` (0), `F_USER` (1), `F_MAIL` (2), `F_DAEMON` (3), `F_AUTH` (4), `F_SYSLOG` (5), `F_LPR` (6), `F_NEWS` (7), `F_UUCP` (8), `F_CRON` (9), `F_AUTHPRIV` (10), `F_FTP` (11), `F_NTP` (12), `F_AUDIT` (13), `F_ALERT` (14), `F_CLOCK` (15), `F_LOCAL0` to `F_LOCAL7` (16 to 23)

## Limitations

- UDP only. Messages are not encrypted, and there is no confirmation that they arrived.
- Uses the older [RFC 3164](https://www.rfc-editor.org/rfc/rfc3164) format. RFC 5424 structured data is not supported.

## Development

The tests run on your PC with [uv](https://docs.astral.sh/uv/):

```
uv sync
uv run ruff check .
uv run pytest
```

CI also compiles the library for CircuitPython 9.x, 10.x and 11.x, and runs `tests/portable_checks.py` inside CircuitPython itself. It does not test real Wi-Fi hardware.

Changes are listed in [CHANGELOG.md](CHANGELOG.md).

### Releasing

A person must approve every release:

1. In a pull request, set the version in `usyslog.py` and `pyproject.toml`, run `uv lock`, and add a dated entry for that version to the changelog.
2. After merging, once CI has passed on `master`, open **Actions → Release → Run workflow**. It checks the version, changelog and CI result, then stops.
3. Read the release notes in the run's summary, then choose **Review deployments** to approve or reject. Nothing is published before approval.

Tick **Rehearsal** to try this without publishing anything.

## License

MIT. Copyright (c) 2016 Kai Fricke. See [LICENSE](LICENSE).
