# AiFTP

An SFTP workspace for websites, APIs, game servers and other services. Ask the assistant to find a setting while you browse files alongside the chat. Review edits line by line, then apply or undo them in the same workspace.

**[Download the source and Windows installer](https://github.com/vbqu/AiFTP/archive/refs/heads/main.zip)** · [Grid view](grid.png) · [Change review](review.png) · [Undo](undo.png) · MIT · by [vbqu](https://github.com/vbqu)

![AiFTP showing the sample staging server and assistant](preview.png)

## Try it without a server

On Windows, install Python 3.11 or later with the Python launcher, extract the ZIP and run **Install.cmd**. Setup installs dependencies in a virtual environment under your local app data and adds AiFTP to the Start menu. An internet connection is required during setup. Keep the console open while using the app.

On macOS or Linux, run these commands from the extracted directory.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

The Python app opens a local browser tab. Opening index.html directly does not start the backend. The sample server lives in memory. Its built-in demo uses simple rules for API worker counts, website headings and game settings, with no external model or account required.

1. Choose **Set API workers to 4** and press Enter.
2. Select **Review · api/config.yml**, check the highlighted lines and click **Apply change**.
3. Click **Undo** in the assistant panel. Check the reverse diff and choose **Revert changes** to restore two workers.

![A proposed API worker change awaiting approval](review.png)

## Navigate the workspace

Switch between the file list and [grid view](grid.png). Click a column heading to sort by name, type, modification time or size. Folders stay first. Modification times come from the server and appear in your browser’s local time. The demo uses sample dates.

Drag the divider to resize the assistant. Double-click to reset. The browser remembers the layout for this local address. On small screens, switch between **Assistant** and **Files**. The assistant tab counts proposals waiting for review. AiFTP follows your system’s reduced motion setting.

| Shortcut | Action |
| --- | --- |
| Ctrl+K or Cmd+K | Find a file in this folder or run a workspace action |
| / | Filter the current folder |
| Esc | Clear the filter or close an open menu or dialog |
| Arrow keys | Move between files, or resize the focused divider |
| Enter | Open the selected result or reset the focused divider |
| Ctrl+Enter or Cmd+Enter in the editor | Review edits in a numbered diff |

Right-click a file or use **…** to edit it, download it or copy its path within the workspace. Drop a single text file onto the browser to inspect it in the editor. **Review changes** opens the diff. Closing the review keeps the proposal pending. **Apply change** writes the file.

## Connect your server

Use **Connect SFTP** with a password-based account, port, server folder and the SHA256 host key fingerprint from your provider. Use a dedicated SFTP account limited on the server to the intended folder. The client skips symbolic links. Limit access on the server even when using a smaller workspace in AiFTP.

**Upload** opens a local text file for review. **New file** starts a draft in the current folder. AiFTP handles UTF-8 files up to 256 KiB. It does not transfer binary files or archives. It supports SFTP only.

## Connect a local MCP client

Use a desktop host that launches local MCP servers over **stdio**. This mode does not expose a public HTTP endpoint. Installing AiFTP does not connect a mobile chat or grant a client access to your PC.

1. On Windows run **Install.cmd**. Close the standalone demo. The installer writes a configuration example to `%LOCALAPPDATA%\Programs\vbqu\AiFTP\aiftp-mcp.json`. Merge its `aiftp` entry into your client's `mcpServers` settings without overwriting existing entries. If your client has separate command and arguments fields, use the paths in that file. On other platforms run `python aiftp_mcp.py --config` from the virtual environment to print your configuration.
2. Restart the client and ask it to call **open_workspace**. Use the tab it opens. The Start menu launcher runs a separate session. Keep the private tab URL and credentials out of chat.
3. Try the in-memory sample first. Open **api/config.yml → Share with MCP** and confirm. Ask the client to list shared files, read the snapshot and propose changing the worker count to 4.
4. Choose **Review** in AiFTP and inspect the diff. Only **Apply change** in the local window writes the file. **Discard** cancels the proposal. Use **Undo** to stage a reversal.
5. For a live workspace, use **Connect SFTP** in the MCP tab. Enter credentials and the verified host fingerprint locally. Only share text you can disclose to your client and its model. No built-in provider needs to be enabled.

The tools are `open_workspace`, `list_shared`, `read_shared` and `propose_edit`. The client can read up to twelve explicitly shared snapshots (32 KiB each), including their relative names. It cannot browse other paths, connect to a server, approve a write or run commands. **Stop sharing** revokes future reads. It cannot retract text already sent to a client. A pending proposal still needs separate review. Applying a change revokes its snapshot. Disconnecting or ending a session clears all grants. No SFTP credentials are included in the MCP configuration.

## Let a model inspect the workspace

Connecting a server turns AI off. Open **AI settings** and choose a provider.

- **Ollama** uses the local chat endpoint on port 11434. Enter the exact name of an installed model that follows JSON instructions.
- **Claude** uses the Anthropic Messages API. Enter an Anthropic API key and a model ID that supports text responses.
- **Gemini** uses the Google Gemini API. Enter a Gemini API key and the model ID without the models/ prefix.
- **OpenAI** uses Chat Completions with JSON mode. Provide a compatible model ID and your own API key. Provider charges may apply.

Cloud providers require their own API credentials and can incur charges. Chat subscriptions are separate. Built-in providers have broader access than the MCP snapshot tools. Allow folder access only for data you can share with your provider. Prompts, directory names and the text the model chooses to read are sent to that provider. File filters can miss sensitive data. Keep secrets, private logs and personal information outside the account's accessible folder. Never put passwords in the prompt.

[Select **AI settings → Provider → Model → Effort**](models.png). The model menu contains presets, not a live list of your account or installed models. Select **Custom model…** to enter another ID. Choose a model you have access to. Ollama models must already be installed. **Provider default** sends no effort override. Higher levels can take longer and cost more. The picker shows only configured levels for each preset. To switch models on the same cloud provider, leave the key blank to reuse the current session key.

Try “Find the default timeout for the API and propose 45 seconds.” Each request starts fresh at the root and can make up to ten model calls, with up to 160 entries per listing and 32 KiB per standard text or configuration file. The activity log shows attempted reads. The model can propose exact replacements in up to eight existing files. It cannot run commands, restart the server or write directly.

## Recovery and limitations

**Ask first** is the default. Click it beside the model picker and select **Full permission** to auto-apply the built-in assistant’s edits to existing text files. Click **Full permission** again to switch back. Reloading the tab, reconnecting or saving model settings resets the mode. Manual edits, MCP proposals and history actions still require review.

Use automatic edits only in trusted folders. A bad edit can affect running services. Files are saved individually. An error stops the batch and restores review mode. Check earlier saves in **Change history** and review remaining proposals separately.

In either mode, AiFTP checks for intervening edits and saves a plaintext copy of an existing file in `~/.aiftp/backups` before replacement. The chat records the backup path.

- **Discard** removes an unapproved proposal without writing anything.
- **Undo** opens a reverse diff for an applied edit. Confirm with **Revert changes**, or choose **Cancel** to keep the current file.
- **Redo** opens the forward diff. Confirm with **Reapply changes**. Applying a different edit clears redo for that file.
- **Change history** (clock icon) shows the next available actions per file, including edits from MCP, the built-in assistant and the editor. Click a file name to inspect its current contents. Clearing chat leaves history intact.
- History keeps up to 40 recent replacements across the current session. Disconnecting, reconnecting or exiting clears it. AiFTP refuses to overwrite a file that has changed since the selected revision. Creating a file is excluded because undoing creation would delete it.

![Undo an applied change](undo.png)

![Check the reverse diff before restoring](revert.png)

For older backups, open the target and paste the saved contents into the editor for review. Keep independent server backups.

Overwriting requires the SFTP POSIX rename extension and permission to create temporary files. Replacements preserve ordinary mode bits but ownership and ACLs can change. Avoid simultaneous writers. A final check cannot eliminate every race. Review server-specific syntax before applying. New files have no previous version.

Use the power icon to end the session. The local process also expires after 30 minutes without requests. Reconnecting clears pending changes and provider settings. To remove the Windows installation, remove the AiFTP folder under `%LOCALAPPDATA%\Programs\vbqu` and the AiFTP launcher in the Start menu. Review backups separately.

## Development

```sh
python -m unittest -v
python -m pip install playwright
python -m playwright install chromium
python ui_test.py
# Optional end-to-end stdio and browser review test (POSIX shell)
MCP_BROWSER=1 python -m unittest test_mcp
```

The SFTP test uses the local OpenSSH subsystem where available and skips SSH authentication. The model loop is tested with scripted responses. The Chromium test covers keyboard navigation, uploads, downloads, responsive layouts, provider controls and the review workflow. It also regenerates the screenshots in this README. Live provider calls, remote authentication and Windows setup still need validation on their target systems.
