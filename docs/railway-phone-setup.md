# Use WhatsApp from the Claude phone app (hosted on Railway)

Claude reaches a custom connector from Anthropic's cloud, not from your phone,
so the connector has to run on a server that is always online. This setup runs
the bridge and the MCP server together in one container on
[Railway](https://railway.com) and needs only a phone and a browser:

- **Linking without a QR code.** With `WHATSAPP_PHONE` set, the bridge prints a
  `PAIRING CODE` that you type into WhatsApp. That's how you link a phone that
  can't scan its own screen.
- **A secret address.** The MCP server answers only at `/mcp/<secret>`. Every
  other path returns 404. The secret is generated once, kept on the volume,
  and printed in the logs as `CONNECTOR URL`.
- **Permission-friendly tools.** Reading tools are marked read-only, and tools
  that other people see (messages, reactions, read receipts) are marked as
  actions, so Claude can ask before each send.

Before you start, two risks:

- This links WhatsApp the way WhatsApp Web does, through an unofficial client.
  WhatsApp's terms don't allow that, and the number can be banned.
- Anyone who messages you can try to hide instructions in a message (prompt
  injection). Set the send tools to ask first (step 6).

## Steps

1. **Fork this repository** on GitHub, so Railway can deploy your copy.
2. **Create a Railway project.** Sign up at railway.com with GitHub, then
   tap New Project → Deploy from GitHub repo → your fork. Railway builds the
   `Dockerfile` automatically. If Railway can't verify a new GitHub account,
   it puts the account on a "Limited Trial", and you need the Hobby plan to
   run this.
3. **Add a volume.** Open the service, go to Settings → Volumes → Add Volume,
   and set the mount path to `/data`. The volume keeps the WhatsApp session,
   the message history and the secret address across restarts and redeploys.
4. **Set variables.** Under Variables, add:
   - `WHATSAPP_PHONE`: your number with country code, digits only, like
     `919876543210`.
   - `PORT`: `8080`.
5. **Give it an address.** Go to Settings → Networking → Generate Domain and
   use port `8080`. Then deploy the staged changes.
6. **Link WhatsApp.** In Deploy Logs, find `PAIRING CODE: XXXX-XXXX`. In
   WhatsApp, go to Linked devices → Link a device → Link with phone number
   instead, and type the code. Codes last about 2 minutes, and a new one is
   printed automatically, up to 10 times. After that, restart the service to
   get more.
7. **Add the connector.** Copy the `CONNECTOR URL` line from the logs. On
   claude.ai, go to Customize → Connectors → + Add → Add custom connector,
   and paste the URL. In the connector's Permissions tab, set
   `send_message`, `send_reaction`, `mark_messages_read`, `send_file` and
   `send_audio_message` to Always ask.
8. **Use it.** In a chat, tap + → Connectors and turn WhatsApp on. You can
   type or use voice mode, for example "What messages came today?" or
   "Send Mom: I'll be home by 7."

Railway's trial ends after 30 days or when its $5 credit runs out, and then
the service stops. The Hobby plan keeps it running.

## Settings

| Variable | Default here | What it does |
| --- | --- | --- |
| `WHATSAPP_PHONE` | none | Number to link by pairing code (country code + number). Unset means QR-only linking, as upstream. |
| `PORT` | `8080` | Port the connector listens on. Railway's domain must point at it. |
| `MCP_SECRET` | generated | Sets the secret part of the address. Use 24 or more letters, digits, `-` or `_`. Change it to revoke the old URL, then update the connector in Claude. |
| `PUBLIC_DOMAIN` | `RAILWAY_PUBLIC_DOMAIN` | Domain used to print the full `CONNECTOR URL` on other hosts. |
| `WHATSAPP_LOG_MESSAGE_TEXT` | `false` | Whether message text is echoed to the logs (upstream default: `true`). |
| `WHATSAPP_LOG_LEVEL` | `INFO` | Bridge log level: `DEBUG`, `INFO`, `WARN` or `ERROR` (upstream default: `DEBUG`). |
| `WHATSAPP_DEVICE_NAME` | `Claude connector` | Name shown in WhatsApp → Linked devices. Applies at pairing. |
| `WHATSAPP_AUTO_DOWNLOAD_MEDIA` | `false` | Whether every incoming photo, video and file is downloaded to the volume. `download_media` and `view_media` still fetch media on request. |

The bridge's own REST API stays inside the container on port 8081.

## Troubleshooting

- **No `PAIRING CODE` line:** check `WHATSAPP_PHONE`, then look in the logs for
  "Could not get a WhatsApp pairing code". If you see `PAIRING PAUSED`,
  restart the service.
- **The log line says `CONNECTOR PATH` instead of `CONNECTOR URL`:** the
  service has no domain yet. Generate one (step 5) and redeploy.
- **Claude can't connect:** paste the whole URL, including `/mcp/...`, and make
  sure the domain points at port 8080.
- **The volume warning appears:** the volume isn't mounted at `/data`, so
  WhatsApp will be unlinked on every restart.
- **To stop it for good:** in WhatsApp → Linked devices, log out
  "Claude connector". Then delete the Railway service and its volume to erase
  the stored messages.

Elsewhere, the same image runs with
`docker run -v whatsapp-data:/data -e WHATSAPP_PHONE=... -e PUBLIC_DOMAIN=... -p 8080:8080 <image>`
behind HTTPS.
