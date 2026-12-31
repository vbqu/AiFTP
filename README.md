# AiFTP

A two-pane SFTP workspace for server configuration. Ask the assistant to find a setting on the left. Browse the server, edit files and review each proposed change on the right.

**[Download the source and Windows installer](https://github.com/vbqu/AiFTP/archive/refs/heads/main.zip)** · [Review screenshot](review.png) · MIT · by [vbqu](https://github.com/vbqu)

![AiFTP showing the sample Paper server and assistant](preview.png)

## Try it without a server

On Windows, install Python 3.11 or later with the Python launcher, extract the ZIP and run **Install.cmd**. Setup installs dependencies in a virtual environment under your local app data and adds AiFTP to the Start menu. An internet connection is required during setup. Keep the console open while using the app.

On macOS or Linux, run these commands from the extracted directory.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

The Python app opens a local browser tab. Opening index.html directly does not start the backend. The sample server lives in memory. Its built-in demo uses simple rules for player limits and view distance, with no external model or account required.

1. Choose **Set the limit to 40 players** and press Enter.
2. Select **Review · server.properties**, check the highlighted lines and click **Apply change**.
3. Open the file and choose **Restore previous** to review the reverse change.

![A proposed player limit change awaiting approval](review.png)

## Connect your server

Use **Connect SFTP** with a password-based account, port, server folder and the SHA256 host key fingerprint from your provider. Use a dedicated SFTP account limited on the server to the intended folder. The client skips symbolic links. Limit access on the server even when using a smaller workspace in AiFTP.

Open a file to edit or download it. **Upload** stages a local text file for review. **New file** creates a file in the current folder. This first version handles UTF-8 files up to 256 KiB. It does not transfer plugin JARs, worlds or archives. It supports SFTP only.

## Let a model inspect the workspace

Connecting a server turns AI off. Open **AI settings** and choose a provider.

- **Ollama** uses the local chat endpoint on port 11434. Enter the exact name of an installed model that follows JSON instructions.
- **OpenAI** uses Chat Completions with JSON mode. Provide a compatible model ID and your own API key. Provider charges may apply.

Allow folder access only for data you can share with your provider. Prompts, directory names and the text the model chooses to read are sent to that provider. File filters can miss sensitive data. Keep secrets, private logs and player information outside the account's accessible folder. Never put passwords in the prompt.

Try “Find where the welcome message is set and propose a shorter greeting.” Each request starts fresh at the root and can make up to ten model calls, with up to 160 entries per listing and 32 KiB per standard text or configuration file. The activity log shows attempted reads. The model can propose exact replacements in up to eight existing files. It cannot run commands, restart the server or write directly.

## Recovery and limitations

Review and apply one file at a time. AiFTP checks for intervening edits and saves a plaintext copy of an existing file in `~/.aiftp/backups` before replacement. The chat records the backup path. **Restore previous** is available for the latest replacement of each file during the session. For older backups, open the target and paste the saved contents into the editor for review. Keep independent server backups.

Overwriting requires the SFTP POSIX rename extension and permission to create temporary files. Replacements preserve ordinary mode bits but ownership and ACLs can change. Avoid simultaneous writers. A final check cannot eliminate every race. Review server-specific syntax before applying. New files have no previous version.

Use the power icon to end the session. The local process also expires after 30 minutes without requests. Reconnecting clears pending changes and provider settings. To remove the Windows installation, remove the AiFTP folder under `%LOCALAPPDATA%\Programs\vbqu` and the AiFTP launcher in the Start menu. Review backups separately.

## Development

```sh
python -m unittest -v test_aiftp
python -m pip install playwright
python -m playwright install chromium
python ui_test.py
```

The SFTP test uses the local OpenSSH subsystem where available and skips SSH authentication. The model loop is tested with scripted responses. The browser test regenerates both screenshots. Live provider calls, remote authentication and Windows setup still need validation on their target systems.
