# Designing and testing one playable loop

Use this when choosing a first playable, tuning an interaction, or investigating a playtest failure. Write decisions in the [game brief](../templates/game-brief.md) and observations in the [playtest log](../templates/playtest-log.md). The examples below are illustrative.

## Give the player a decision

In one sentence, identify what the player can see, what they can do, and what changes because they chose it. For a timing game, the decision might be *release now for a small delivery, or hold for a bigger one and risk missing the dock*. For an exploratory game, it might be *follow the visible footprints, or investigate the bell you just heard*. A cozy game can offer a choice without a penalty.

Build enough of the world to try the choice twice. Include the clue before the action, feedback when input registers, the consequence when the rule resolves, and the next opportunity to act. In the brief, name one uncertainty and what would lead to a revision. For instance, “If a new player keeps holding after the bar fills, revise the release cue.” Keep other variables steady while testing that change.

## Observe the first decision without coaching

1. Start a fresh player at the normal spawn. Give an independent tester only the place and ordinary play scope. Keep the designer's hypothesis and intended route in the builder's notes.
2. Record the first action, any repeated or abandoned action, the cue visible at that moment, and the outcome. An elapsed time is useful if pacing is the question. Save the viewport at the troublesome moment on the device profile actually used.
3. After the attempt, a human can explain what they expected. For an independent agent, record it as an agent observation. A builder replay can measure a control or verify a rule. Keep first-time discovery and subjective human preference attributed to their observers.
4. Change one likely cause and repeat. The returning tester can reproduce an input or judge a before/after difference. Use another fresh tester when the question is whether a newcomer discovers the action.

For example, a player walks to a decorative light and ignores the usable crank beside it. Check the spawn camera and distance to the crank on the intended viewport. Change the crank silhouette or move the light, then repeat the entrance. If the crank is found immediately but turning it seems ineffective, inspect input acknowledgement and rule resolution separately. A longer tutorial would answer a different question.

## Check a phone HUD during the action

For a phone target, use Studio's Device Simulator and the narrowest phone profile and orientation the brief supports. Start an avatar playtest. Record the preset, viewport size, orientation and whether the input was simulated touch or physical touch. Enable the normal on-screen movement controls. [Studio testing modes](https://create.roblox.com/docs/studio/testing-modes#device-simulation)

1. From spawn, perform the first core action using touch. In the delivery example, approach the dock empty and read its rejection, pick up the parcel, then deliver. Capture the view while the longest message is on screen and the touch controls are visible.
2. In that same state, try the next required input. If a panel opens, close it, then move or interact again. Check the full instruction is readable, a tap activates the intended control exactly once, and the score or message leaves the next action reachable. If another orientation is supported, repeat the troublesome state in it.
3. Record the screen and input for the first failed step. For example, if tapping a bottom-edge prompt jumps instead, capture where the prompt meets the jump button, move the prompt, and retest the same tap and jump separately. A keyboard shortcut can help isolate a faulty touch target. Keep phone-touch acceptance open until a touch run succeeds. Record hardware comfort and performance separately when the brief requires them.

This procedure adapts the simultaneous HUD-state checks in [TabooHarmony's Roblox UI](https://github.com/TabooHarmony/roblox-brain/blob/df19f2545ec5eae64022cf22754b0ee29d6b6aa9/skills/gameplay/roblox-ui/SKILL.md) and the device-specific observation method in [AshExplained's Roblox Mobile Playtest](https://github.com/AshExplained/roblox-skills/blob/a3a7b940f0899d4a69c1a7df625996bdfc917388/roblox-mobile-playtest/SKILL.md).

## Follow one action through Studio

Use actual avatar controls in Play on the marked build. Pick one player-visible transition. Before starting, write its starting state, legal input and authoritative outcome. Give the run a device/input profile, observer, place marker, and build revision. Choose a small number of checkpoints identifiable by events, so the same log is useful when a later run takes longer.

The following example describes **expected** behavior in a single-delivery round. A successful delivery ends the round and banks one token. An empty delivery has no effect. The next round keeps banked tokens.

| Checkpoint | Player input | Client observation to collect | Server observation to collect |
| --- | --- | --- | --- |
| Spawn | Join a fresh local test | Empty hands, pickup cue | Round open, empty hands, zero tokens |
| Empty attempt | Use the dock before picking up a parcel | Specific empty-hands feedback | Round remains open, zero tokens |
| Pickup | Use the parcel | Parcel visible, destination identifiable | This player holds one parcel |
| Deliver | Use dock with parcel | Hands clear, delivery confirmation, one token shown | Parcel consumed once, round complete, one token |
| Repeat input | Use the dock again | Display stays at one token | Token count and round completion stay unchanged |
| Replay | Start another round, pick up and deliver | Pickup returns, second delivery works | New round begins empty, second delivery raises total to two |

For each exercised row, record the real input, elapsed time or event, what the client displayed, what the server held, and where to inspect each observation. A screenshot of a token counter establishes its presentation. In Studio, switch to the server view or read a server-owned state/log entry to establish the award. Where that read is unavailable, mark the server observation unavailable. Choose checkpoint fields from the game's rules. A local camera-only feature can use a local observation alone. On a shared mechanic, use distinct clients for the claims that involve them.

Compare the first divergent row. If the server consumes the parcel once but the counter increases twice, inspect the client update subscription and its lifetime. If the server increments twice, trace which accepted interaction created the second award. If both agree and players still miss the outcome, compare the visual cue against the camera framing, text size and competing effects at that instant.

### Compare two recorded runs

From the [Forge checkout](production.md), run `python3 scripts/trace.py first.json second.json`. Each JSON file needs a `scenario`, `revision`, separate `run_id`, `input_profile` and ordered `steps`. Match the scenario and input profile. Give every step a unique `id`, its actual `input`, and separate nonempty `player` and `server` objects containing the observed boolean, integer or text fields. Use the same step names and field meanings in both files. The exit status is 0 for a match, 1 for the first divergence, or 2 for unavailable or incompatible traces. A match shows the observations repeat. Check them against the brief to decide whether the game behaved correctly.

## Keep the repair reproducible

Preserve the old run under its original revision. After one repair, replay the same input sequence from the same preconditions on the updated build. Include one neighboring case that could have regressed. For a change to the dock prompt, repeat the empty attempt and two valid delivery cycles. For a reset change, check both the per-round parcel and the banked token balance. Adjust the expected values if the accepted design intentionally changed and record the reason.

Attach the run and observations to the relevant acceptance criterion and defect. Record the first mismatch and actual result even when another checkpoint passes. Screenshots, logs and optional read-only state probes can support a live input run. Directly granting the parcel or triggering completion only exercises that narrower diagnostic path. Follow the [build and test guide](build-and-test.md) for device, multiplayer, save and reopen checks applicable to this game.

## Source notes

The player hypothesis and uncoached trial draw on Egor Maximov's [Game Designer playtesting guidance](https://github.com/setcodes/gamedev-skills/blob/096c224aa498a789fa99d476583029fcb9f538e1/skills/game-designer/references/playtesting.md). Pairing a sequence of inputs with visible and inspectable results draws on OpenAI's historical [Develop Web Game](https://github.com/openai/skills/blob/0ed635aad23fb73b98f75e0f99f407ffcaeba4ea/skills/.curated/develop-web-game/SKILL.md). The Studio observation split and state-isolation checks draw on [luumenlabs' Roblox Core](https://github.com/luumenlabs/luau-skills/blob/6550b6b4c36390b759b4a9ee04783a343c5883e2/skills/roblox/roblox-core/SKILL.md) and [MSayib's Roblox test documentation](https://github.com/MSayib/roblox-dev-skill/blob/e9cc5ba84d33dad46d8d25717c44e495363b6ab9/docs/testing.md). The delivery example and procedures are original to Forge. They require only the project's ordinary Studio workflow.
