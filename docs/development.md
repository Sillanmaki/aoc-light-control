# Development

The standard-library-only package has four parts:

| File | Responsibility |
| --- | --- |
| `protocol.py` | Captured packets and timing tokens |
| `controller.py` | Sequencing, rate limiting and lifecycle |
| `winusb.py` | Device discovery and transport |
| `cli.py` | Standalone commands |

Run from the repository root:

```powershell
python -m unittest discover -s tests -v
```

Tests use fake transports and cover packet contents, failures, recovery, cleanup
and command handling. Validate visible colours, streaming, sleep/wake, reconnect
and exclusive access on real hardware before a release.

## Glowback adapter

`integrations/glowback/aoc_adapter.py` adapts this controller to Glowback's device
interface. Update it here, then refresh the fork's pinned bundle with
`tools/vendor_aoc.py --source CHECKOUT --revision COMMIT_SHA`.

See the fork's maintenance notes for Windows builds. Protocol behaviour is
documented in [protocol.md](protocol.md).
