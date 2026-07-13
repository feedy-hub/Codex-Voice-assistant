# Custom Avatar Package Guide

## Minimal package

```text
my-avatar.zip
├── avatar.json
└── idle.png
```

`avatar.json`:

```json
{
  "name": "my-avatar",
  "display_name": "我的助手",
  "version": "1.0",
  "states": {
    "idle": "idle.png"
  }
}
```

## Full package

```text
my-avatar.zip
├── avatar.json
├── idle.png
├── thinking.gif
├── working.gif
├── testing.gif
├── success.gif
├── failed.gif
└── waiting.gif
```

```json
{
  "name": "my-avatar",
  "display_name": "我的助手",
  "version": "1.0",
  "default_voice": "",
  "states": {
    "idle": "idle.png",
    "thinking": "thinking.gif",
    "working": "working.gif",
    "testing": "testing.gif",
    "success": "success.gif",
    "failed": "failed.gif",
    "waiting": "waiting.gif"
  }
}
```

## Image recommendations

- Use a transparent background.
- Recommended canvas size: 512 × 512 or smaller.
- Keep the character centered with margin around the edges.
- PNG is best for static artwork.
- GIF is supported for lightweight animation.
- Keep the entire ZIP below 100 MB.
- Avoid very long GIFs; the plugin loads up to 120 frames per state.

## Import

1. Open `configure.cmd`.
2. Select **Avatar**.
3. Choose **Import ZIP avatar package**.
4. Select the imported package in the dropdown.
5. Select **Save and apply**.

Imported packages are stored under:

```text
%USERPROFILE%\.codex-voice-brief\avatars\
```

## Security rules

The importer rejects:

- ZIP path traversal such as `../file`
- Absolute resource paths
- Unsupported image extensions
- More than 200 archive entries
- Packages larger than the configured archive and extraction limits
