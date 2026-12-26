# uBITX Settings Editor: to do

Started 2026-12-25.

## Serial port errors (Mark, 2026-12-25)

1. **Say why the port won't open.** `openSelectedComPort` catches every exception from `serial.Serial(...)`, and the message ("Unexpected error trying to open serial communications… power cycle your radio") points at the radio. Seen at the station: the port was held by the Arduino IDE's Serial Monitor (`serial-monitor`, found with `lsof /dev/cu.usbmodem…`), and the hub slot was blamed. Tell the cases apart:
   - **Port busy:** another program has it open (Arduino IDE Serial Monitor, uBITX CEC Desktop, a leftover process). Say so, name the usual suspects, and on macOS/Linux suggest `lsof <port>`.
   - **Port not there:** unplugged, or the name changed. Suggest refresh.
   - **Anything else:** show the exception text.

   Offer a retry instead of exiting.

2. **Recover from a bad read instead of hanging or exiting** (`eepromObj.py`, `read1024Bytes`, `getEEPROMSize`):
   - Clear the input buffer (`reset_input_buffer()`) before sending the command, so stale bytes don't shift the reply.
   - Check that the first byte is STX (0x02) instead of discarding it unchecked.
   - Read with a timeout throughout. Today, after the data bytes, it waits for the checksum and ACK with no timeout, so a short reply hangs forever.
   - On a short reply or a bad checksum, retry the block (up to `RETRIES`) instead of `sys.exit`.
   - Read the reply in one `read(n)` with a timeout instead of a busy loop over `in_waiting`.

3. **Possible firmware side, only if timeouts come back with the Pico on the Raduino:** send the 1024-byte EEPROM reply in 64-byte blocks, each written in full (`catWriteAll`). Byte-by-byte writes on the Pico's USB serial can be dropped when the buffer stays full. Drafted 2026-12-25, not sent. The timeout that prompted it turned out to be the Pico unplugged from the Raduino (no EEPROM to read), so it waits to see whether the problem repeats.
