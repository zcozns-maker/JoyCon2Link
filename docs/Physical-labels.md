# UCL physical labels v1

Preview 8 adds an optional local service for emulator developers. Existing emulators will continue to show their own binding names until their input UI consumes the metadata. No emulator binary, settings or game prompts are changed by turning it on.

## Try it

1. In UCL open Settings > Controllers, check Share physical labels with local emulator plugins and save. This option defaults to off.
2. Connect a controller and compare Profiles with the output of `python docs/ucl_labels.py`. The client uses the Python standard library. Without a controller, the devices list should be empty.
3. Rename a held input in Profiles or swap buttons in Edit button layout. Request a fresh list. Verify the source label follows the original physical control.
4. Disable sharing and save. Check that the client times out. Use the emulator's existing names if UCL is unavailable.

## Wire format

Send the ASCII bytes `UCL-LABELS/1` without a newline to UDP 127.0.0.1 port 26773. Receive one UTF-8 JSON object with version 1 and a devices array. The size limit is 60000 bytes. Cache the result and request updates off the rendering and input threads, for example once per second while the bindings panel is open. Use a short timeout. Discard incompatible, malformed, missing or ambiguous results.

| Field | Meaning |
|---|---|
| family, model | UCL family identifier and descriptive family name. Neither authenticates hardware. |
| hand, grip, source | Reported model or side, current grip and input transport. |
| slot | Current DSU slot if assigned. Never use array position as a player index. |
| preferred_virtual | Selected Windows translation preference. It does not confirm a target is active. |
| labels | Source button key to physical legend. Includes user-provided names. This dictionary is vocabulary, not a capability list. |
| sources | Logical digital button key to possible source keys after HID remaps and sideways rotation. Multiple sources can map to the same action. |
| sticks | Directional stick key such as L_UP to a source name. Includes sideways orientation. Separate user axis inversion, steering and game-side remaps must be resolved by the caller. |

## Eden, Eglantine and Lichii

Resolve an existing binding through the emulator's own input backend first. For Eden and Eglantine, match only a known UCL DSU endpoint and a unique live slot. For Lichii Direct, resolve the physical hand from the Direct binding, then use its physical key. Never translate a raw SDL axis, hat number, XInput index or device order by guesswork. Keep the original display name if the association is uncertain. Do not overwrite serialized bindings.

An A/B swap can produce `sources.B = ["A"]`. Display `labels.A` for that B action. Keep the emulated action in its own column. Use plain text, limit length and ignore control characters. Avoid combining names across hands.

Any local application can query this opt-in service. It shares label overrides, mode and mappings. It omits addresses, product strings, hardware serials, input values, pairing data and paths. Do not place private information in custom labels. The protocol cannot authorize a device or authenticate a plugin.

