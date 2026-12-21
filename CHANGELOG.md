# Changelog

## 0.3.5

- Fill empty drafts and optionally send subsequent questions from trusted MCP clients until the extension reloads.
- Return selected text with F8, the context menu or a popup preview. Keep manual paste available.
- Remember conversation paths from selected replies and keep the extension heartbeat active during pending tasks.

## 0.3.0

- Install, diagnose and uninstall the bridge with user-level scripts on Ubuntu. Registration and systemd startup are optional.
- Reuse conversations by project and topic in multiple MCP clients. The new `firefox_project` tool lists, binds or forgets local mappings.
- Leave `project` unset for the original behavior. Use `temporary=True` to start a separate conversation without changing a binding.
- Add a workflow animation, architecture diagram and examples in four languages.

### Upgrading from 0.2.0

Keep your existing manual setup by updating the source, running `.venv/bin/python -m pip install -r requirements.txt` and restarting the manual bridge and your MCP client. Reload the generated Firefox extension. To switch to the installer, stop the manual bridge and remove the old manual registration first if it belongs to this installation. The installer refuses to overwrite an unmanaged entry.

Sending and sharing replies still require user action. The local database stores project and topic identifiers and conversation paths. It does not store message bodies. The separate runtime queue may contain messages.

## 0.2.0

- Added manual question and answer handoff between stdio MCP clients and ChatGPT in Firefox.
