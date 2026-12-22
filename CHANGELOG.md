# Changelog

## 1.0.0 - 2026-12-21

### Added
- `emergency()`.
- `tag`, `hostname` and `include_timestamp` on every shortcut method, as on `log()`.
- `raise_errors=False` to ignore network errors while sending. `log()` now returns `True` or `False`.
- `max_length` to limit packet size. Off by default.
- `__version__`.
- Tests and CI against CircuitPython 9.x, 10.x and 11.x.

### Changed
- The library no longer imports `socketpool`, which it never used. It can now be loaded on boards without that module, using the pool from a network library such as `adafruit_esp32spi`.
- Line breaks and other control characters (except tab) are sent as visible text such as `\n`. Multi-line messages therefore look different on the server.
- Logging from the base class `SyslogClient` raises `NotImplementedError` instead of `AttributeError`.

## 20250416a

- Timestamps, hostname, tag, per-message overrides and `with` support. Not published as a release.
