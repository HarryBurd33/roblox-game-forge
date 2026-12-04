# Set up on a Lenovo running Windows

This walkthrough assumes a Windows 10/11 Lenovo with a Roblox Studio-supported processor and graphics driver. Check the current [Studio system requirements](https://create.roblox.com/docs/studio/setup) against the model. For a Lenovo that runs another OS, use a supported Windows installation or connect to a supported computer that runs Studio. Test the bridge on the same host as Studio.

1. Install [Roblox Studio](https://create.roblox.com/docs/studio/setup), sign into your Roblox account, and launch a local Baseplate. Install Git for Windows, Python 3.9+ and the native [Codex CLI](https://learn.chatgpt.com/docs/cli) on PATH using the Windows tab of its installation guide. Open a fresh PowerShell window and check `codex --version` and `py -3 --version`. Sign in to Codex with your existing ChatGPT account and allowance. All Forge Python tools use the standard library. FFmpeg is optional for promo rendering.
2. In a **native PowerShell** session, clone the repository and install the skill. Keep this checkout in place because the installation links back to its scripts.

   ```powershell
   git clone https://github.com/HarryBurd33/roblox-game-forge.git
   cd roblox-game-forge
   py -3 scripts/install_studio.py --upgrade
   py -3 -m unittest discover -s tests -p "test_*.py"
   ```

3. In Studio open **Assistant → … → Manage MCP Servers → Enable Studio as MCP server**. In Quick Connect select **Codex CLI** if available and restart the client. If configuring manually, point the local MCP client at `cmd.exe` with arguments `/c` and the expanded path to `%LOCALAPPDATA%\Roblox\mcp.bat`. Keep the app and CLI on native Windows for this setup. Verify with `codex mcp list` and `py -3 scripts/probe_studio.py`. Open a local copy of the bundled `examples/camp-delivery/CampDelivery-482f17a6.rbxlx` in Studio. Ask Codex to list open Roblox Studio places and read the `CampDeliveryFixture_482f17a6` marker from Workspace in that local place. An empty place list means you still need to open a place and establish the connection. [Roblox MCP instructions](https://create.roblox.com/docs/studio/mcp)
4. In the installed Forge project chat, send an original game idea or run `py -3 scripts/studio.py start --idea "Grow herbs on a rooftop" --codex`. See the [one-idea workflow](one-idea.md). You can also create a new game using a folder you own, or open a copy of the bundled Camp Delivery example for the acceptance run. From the repo folder:

   ```powershell
   New-Item -ItemType Directory -Force games | Out-Null
   py -3 scripts/studio.py new --idea "Grow and deliver herbs at a rooftop greenhouse" --out "games/greenhouse"
   py -3 scripts/studio.py assets --project "games/greenhouse" --query "garden"
   py -3 scripts/studio.py launch --build --project "games/greenhouse"
   ```

5. Verify the place identity, build objects and a script, read back the edits and play a complete round using real input. For Camp Delivery, deliver empty, fill and deliver, repeat the empty delivery, and refill and deliver. Record scores **0 → 1 → 1 → 2**, check Output, stop Play, save the local place and reopen it. Test mobile input in the emulator and test with a second client if required by the design. Carry over the game source, asset credits, test receipts and local place. Sign into each device independently.
6. For release work, see [production tools](production-tools.md) and [phone review](review.md). A desktop view, playtest logs and asset inventory are useful parity checks between machines. Physical Lenovo performance, GPU drivers and touch/controller devices need testing on that machine. Keep the first release private until the owner chooses the audience and approves publishing.
