# Sufler AI

[Русский](README.md) · **English**

A Windows MVP that demonstrates agent assistance. The app transcribes Russian speech locally, suggests replies from a playbook, and reads selected replies aloud. Autonomous telephony runs through a built-in call simulator.

**[▶ Watch the demo on YouTube](https://www.youtube.com/watch?v=vWes3zvoUoI)**

[![Sufler AI after a successful simulated call, with the acceptance outcome saved to SQLite](demo-dialogue.png)](https://www.youtube.com/watch?v=vWes3zvoUoI)

*A simulated call for Listok, a fictional service. The customer accepted the offer, and the outcome was saved to the local test database.*

## Business problem

During a call, agents need to listen, find the right playbook branch, and verify offer details. Sufler AI brings conversation history, suggested replies, and playbook controls into one workspace. The simulator lets you test objections, ambiguous replies, and call completion using fictional conversations.

## Features and operating modes

| Mode | How it works |
| --- | --- |
| **Manual** | The agent enters a customer utterance or enables local transcription, selects a playbook branch, and can play the reply aloud. |
| **AI-assisted** | The app finds a playbook suggestion and requests a draft from a local model through LM Studio. The agent chooses what to use and read aloud. |
| **Autonomous demo** | The app answers a simulated incoming call, processes fictional utterances using dialogue rules, ends the call, and stores the outcome in SQLite. |

The workspace includes timestamped conversation history, alternative suggestions, a knowledge base, and a fictional catalog of plans and city-based prices. The demo rules distinguish acceptance, refusal, deferral, and price questions. Ambiguous replies trigger a clarification.

## Technology stack

| Component | Technologies |
| --- | --- |
| Desktop app | Python, PySide6 |
| Speech recognition and reply matching | Faster Whisper, RapidFuzz |
| Draft generation | LM Studio API, with Qwen3 8B as the tested local model |
| Speech synthesis and audio routing | Windows TTS, VB-CABLE |
| Simulated call results | SQLite |

## Architecture

```mermaid
flowchart LR
    Audio["Windows audio"] --> Whisper["Faster Whisper"]
    Text["Manual input"] --> UI["PySide6"]
    Whisper --> UI
    UI <--> Match["Playbook · RapidFuzz"]
    UI <-->|Loopback| LM["LM Studio API"]
    UI -->|Agent action| Voice["Windows TTS"]
    Voice --> Output["System output or VB-CABLE"]
    Sim["Call simulator"] --> Rules["Dialogue rules"]
    Rules --> UI
    Rules -->|Demo reply| Voice
    Rules -->|Call outcome| DB["SQLite"]
```

## Test results

- **10 automated tests** passed in the verification run.
- **81 Russian utterance cases** cover acceptance, negation, silence, contradictory replies, and examples of transcription errors.
- **30 reply branches** and five conversation stages were checked for navigation and reply availability.
- Separate checks verified a Qwen3 8B draft through the local LM Studio API and test-signal routing through an installed VB-CABLE driver.

## Author’s contribution

- Defined the problem, agent workflow, three operating modes, and call completion criteria.
- Designed dialogue branches, objection handling, and fictional test cases.
- Integrated transcription, the local language model, speech synthesis, and the simulator into one desktop application.
- Used AI tools for development and debugging. Tested the application with sample conversations and refined it based on test and audit findings.

## Quick start

On Windows with Python 3.14 x64, open PowerShell in the project directory.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py --demo
```

The demo requires a Russian Windows voice. Faster Whisper and LM Studio models are optional for this mode. Add `--demo-audio` to play speech through the default system output.

Project documentation in Russian: [Installation and integrations](INSTALL.md) · [Project modules](ARCHITECTURE.md) · [Test report](REPORT.md)

## Known limitations

- The application is designed for Windows and training conversations. Autonomous mode uses a call simulator and a fictional catalog.
- Faster Whisper transcribes audio from the default Windows output device, which can include sound from other apps.
- LM Studio drafts require a running local model and agent review. The playbook suggestion remains available when the API is unavailable.
- Dialogue rules cover predefined branches. After two unclear replies in a row, the simulator closes the case with a “Needs an agent” outcome.
