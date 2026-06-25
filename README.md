# ELRS CRSF Parser

Windows desktop tool for reading ELRS/CRSF serial data and showing 16 RC
channels in real time.

## Quick Start

1. Connect the ELRS receiver CRSF TX output to a USB-TTL adapter RX pin and
   connect GND.
2. Make sure the receiver serial protocol is CRSF.
3. Run `build.ps1` once to create `dist\ELRS_CRSF_Parser.exe`.
4. Open the exe, select Chinese or English from the language selector, select
   the COM port, keep baud rate at `420000` for normal CRSF, then click
   Connect.

## Notes

- The first version parses only CRSF frame type `0x16 RC Channels Packed`.
- The status row shows total valid CRSF frames, channel frames, and a live
  frames-per-second rate.
- CRSF UART is usually 3.3 V. Do not connect a receiver signal pin directly to
  a 5 V-only serial interface.
- If the receiver is configured for inverted CRSF, use hardware or adapter
  support that can read the inverted signal.
- Receiver configuration is not handled by this parser. Use the ExpressLRS Lua
  script or receiver WebUI for receiver settings.

## Development

Run protocol tests:

```powershell
.\run_tests.ps1
```

Build the Windows executable:

```powershell
.\build.ps1
```
