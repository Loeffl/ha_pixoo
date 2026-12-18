# Pixoo Studio

> ⚠️ **Note:** I built this project with AI assistance (Claude) for my own use and share it in case it's useful to someone. It is tailored to my setup and not widely tested. I provide little to no support and may not respond to issues or pull requests. Use at your own risk.

Pixoo Studio is a Home Assistant custom integration for designing and displaying custom 32 × 32 pixel dashboards on the Divoom Pixoo-Max. It uses the existing [Divoom integration](https://github.com/d03n3rfr1tz3/hass-divoom) for local Bluetooth communication.

## Features

- Visual editor with live pixel preview, drag-and-drop positioning and layer management.
- Text, live Home Assistant entity states and attributes, automatic units and configurable number formatting.
- Progress bars with configurable ranges, directions and threshold colors.
- Pixel art drawing and static image import.
- Clock and date layers using the Home Assistant time zone, without a time sensor.
- Dynamic images from supported Home Assistant image proxy paths, including media player album artwork using the local HA proxy (experimental).
- Optional animated scrolling text (experimental, up to 60 frames).
- Compact proportional pixel font and media playback progress / remaining time.
- Theme-aware editor, layer controls and status card.
- Multiple display pages with automatic server-side rotation, conditional visibility and on-demand pages.
- Home Assistant actions for automation-driven display overrides.
- Standalone sidebar editor, embeddable dashboard editor and compact status card.

## Requirements

- Home Assistant
- A working installation of the [Divoom integration](https://github.com/d03n3rfr1tz3/hass-divoom)
- Divoom Pixoo-Max (32 × 32 pixels) with a working Bluetooth Classic connection

## Installation

### HACS

1. Add this repository to HACS as a custom repository of type **Integration**.
2. Download Pixoo Studio and restart Home Assistant.
3. Open **Settings → Devices & services → Add integration** and select **Pixoo Studio**.
4. Open Pixoo Studio from the sidebar and configure the Divoom device name and media directory. Use the device name accepted by the `divoom.image` action and the media directory configured in the Divoom integration.
5. Save the configuration and send a page to the display.

### Manual installation

Copy `custom_components/pixoo_studio` into the Home Assistant configuration directory under `custom_components/`, restart Home Assistant and add the integration as described above.

## Display pages

| Mode | Behavior |
| --- | --- |
| Always | Included in normal rotation |
| Conditional | Included when the configured entity state matches |
| On demand | Displayed only when explicitly requested |
| Disabled | Retained but excluded from normal use |

Rotation runs on the Home Assistant server, including when the browser is closed. Visible dynamic pages are refreshed approximately every five seconds during rotation and timed or indefinite overrides, independently of page duration. Unchanged frames are skipped. Rotation must be started manually after a Home Assistant restart.

## Dashboard cards

Pixoo Studio registers the frontend module automatically. Remove older manual entries for `/pixoo_studio/panel.js` under **Settings → Dashboards → Resources** and reload your browser after restarting Home Assistant. This prevents a cached older version from registering the cards first.

The editor selects one, two or three columns based on available width. Use the footer selector to prefer two or three columns. Narrow containers fall back to fewer columns. The preference is local to the browser. The editor card also accepts `layout: auto`, `layout: 2` or `layout: 3` as its initial layout. Use `fit_viewport: true` only in full-page views to scroll columns independently.

Full editor as a dashboard subview:

```yaml
title: Pixoo Studio
path: pixoo-studio
subview: true
type: panel
cards:
  - type: custom:pixoo-studio-card
    show_header: false
    fit_viewport: true
```

Compact status card:

```yaml
type: custom:pixoo-status-card
```

The status card displays the last successfully transmitted image, rotation status and playback controls. It does not read back the physical display. Editor access requires administrator permissions. Use Home Assistant’s native sidebar customization to hide the standalone entry. Set `show_header: false` on the editor card to hide its header, and optionally `editor_path` on the status card to link to a custom dashboard subview.

## Display controls

Save the Divoom device first. Pixoo Studio provides a Display switch and a Helligkeit number entity (1–100%). Both reflect the last command, without physical readback. External controls can change the hardware independently. The initial assumed state is on at 100%.

Use `pixoo_studio.turn_off` and `pixoo_studio.turn_on` without parameters. While off, Studio suspends image transfers and remembers brightness changes. Turning on reapplies brightness and resumes active rotation or restores the last manual frame within the same session. Restarting Home Assistant restores the requested values without waking the device or restarting rotation.

```yaml
action: pixoo_studio.set_brightness
data:
  brightness: 35
```

## Animation and artwork checks

Stop rotation and any override before using the 2, 10 or 60 frame tests in the editor settings. Each replaces the current image. Wait at least three seconds between transfers. Look for a moving turquoise square and an orange progress bar. A completed service call does not confirm Bluetooth playback. Resend a page or restart rotation afterwards.

For album art, use an image layer with a media player entity and automatic attribute selection. Changes to the media ID or title invalidate cached artwork even if the proxy path stays the same. The backend must be able to reach the Home Assistant proxy using the configured internal URL and a valid image token.

## Automation actions

Temporarily display a saved page:

```yaml
action: pixoo_studio.show_page
data:
  page: "Notification"
  duration: 30
```

`page` accepts a unique page name or a persistent page ID. A duration of `0` holds the page until another request or an explicit resume action. A temporary override returns to the previous rotation state after expiry. New requests replace existing overrides rather than creating a queue.

| Action | Description |
| --- | --- |
| `pixoo_studio.show_page` | Display a saved page |
| `pixoo_studio.resume_rotation` | End the override and resume rotation |
| `pixoo_studio.start_rotation` | Start normal rotation |
| `pixoo_studio.stop_rotation` | Stop rotation and leave the last image visible |

## Limitations

- Designed for the 32 × 32 Pixoo-Max; other Divoom models are not verified.
- Dynamic artwork supports local HA media player and image proxy paths only, preferring `entity_picture_local` by default. Direct external URLs are intentionally not fetched. Availability depends on proxy authentication.
- Scrolling text uses animated GIFs with fixed timing, a shared 32-color palette and at most 60 frames; playback on the Pixoo-Max is not yet verified. The editor preview is static.
- Clock updates require active rotation or an active service-driven override; manually transmitted pages do not refresh automatically.
- Transfers are serialized and rate-limited. Unchanged automatic frames are skipped, and rotation stops after three consecutive errors.
- Version 0.5.2 is a preview. Dynamic artwork and animated GIF playback are experimental.

## Development

```sh
python -m unittest discover -s tests
node --check custom_components/pixoo_studio/panel.js
python -m compileall custom_components
```
