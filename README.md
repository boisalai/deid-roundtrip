# deid-roundtrip

De-identify a document on your own computer before you give it to a public AI, such as Claude or ChatGPT. Then restore the real values in the answer.

> [!WARNING]
> **This is a prototype for personal use, not a product for professional practice.** Use it with fictitious data only.
>
> **A de-identified (pseudonymized) document is still personal information.** It is not anonymized: the label table makes the process reversible, and the context alone can still identify someone. Privacy law and professional secrecy therefore continue to apply to it.
>
> The software comes with no guarantee that every identifying detail is found. Nothing here is legal advice.

![The review screen: the real values on the left, the copy with its labels on the right](docs/images/en/approve.png)

1. **Mask.** The tool replaces names, addresses, places, numbers, prices and dates with labels such as `[PERSONNE_1]`.
2. **Approve.** You read the copy, correct it and approve it.
3. **Ask.** You give the approved copy to an AI. The tool plays no part in this step.
4. **Restore.** The tool puts the real values back in the answer.

**Where to go next**

- [Tutorial](docs/tutorial.md), also [in French](docs/tutorial.fr.md): why and how to de-identify a document, on a fictitious case, with pictures.
- [Sanitization standard](docs/sanitization.md): what is masked, what stays readable, and what the tool does not promise.
- [Plan](docs/plan.md): what was decided, measured and left for later.
- [Changelog](CHANGELOG.md): what each version brings. This is version 0.6.0.

## Install

The tool runs on a Mac, on Linux and on Windows. It was written on a Mac, and only the Mac version is used every day:

| | Server of the model | What was checked |
| --- | --- | --- |
| **Mac** | oMLX, or Ollama | Everything, with the real model on oMLX. With Ollama, only a short text and a very small model |
| **Linux**, experimental | Ollama | The tests and the whole window, in a virtual Ubuntu 24.04, with a stand-in for the model |
| **Windows**, experimental | Ollama | The tests only, in an emulator (Wine). The window, the icon and the connection to Ollama have never been tried |

You need [uv](https://docs.astral.sh/uv/) and a server that runs the model on your computer: oMLX, which needs an Apple Silicon Mac, or [Ollama](https://ollama.com). The recommended model, Qwen4 35B, is a file of about 37 GB. It needs a computer with more memory than that.

In the Terminal, or in PowerShell on Windows:

```bash
uv sync
cp .env.example .env
```

Fill in `.env`: it tells what to write for each server. Git ignores this file. Then make the icon, once on each computer:

```bash
uv run deid app
```

The icon is called `Dépersonnaliser`. It holds no code and no key: it starts this project, with its `.env`. If the project moves, run the command again.

- **On a Mac**, it is an app in `~/Applications`. Find it with Spotlight, or drag it to the Dock.
- **On Linux**, it is in the applications menu.
- **On Windows**, it is in the Start menu. The window needs WebView2, from Microsoft. Windows 11 already has it.

**Open the server of the model before the tool.** oMLX does not start by itself.

<details>
<summary>On Linux, if the window does not open</summary>

The window uses Qt, which needs a few libraries of the system. On an empty Ubuntu 24.04, these were missing:

```bash
sudo apt install libgl1 libegl1 libnss3 libxkbcommon-x11-0 libxkbfile1 libxcb-cursor0 \
  libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-randr0 libxcb-render-util0 libxcb-shape0 \
  libxcb-xinerama0 libxcb-xkb1 libxcomposite1 libxdamage1 libxrandr2 libxtst6 libasound2t64 \
  libdbus-1-3 libfontconfig1 libsnappy1v5 libwebpmux3 libwebpdemux2 libminizip1t64 libxslt1.1 \
  liblcms2-2 libopus0 libevent-2.1-7t64 libre2-10 libjsoncpp25
```

</details>

### With Ollama

- Set the context length to 32768 or more, in its settings or with `OLLAMA_CONTEXT_LENGTH`. Ollama cuts a longer text without saying so. The tool checks this before each reading, and refuses the text rather than leave names readable.
- The models whose name ends with `cloud` run on the servers of Ollama. The tool refuses them.
- Detection has not been measured with Ollama yet. The results below come from oMLX.

## The sanitization standard, in short

This is the project's own rule, not an official standard. The [full text](docs/sanitization.md) gives the details and the law behind it.

| | What | Can you show it? |
| --- | --- | --- |
| **Always masked** | Addresses, postal codes, phone numbers, emails, and every number that points to a person, a property or a file | No |
| **Always masked** | Names of persons, professionals and companies | Only if the name was masked by mistake, in the window, after a confirmation |
| **Masked by default** | Prices, places, dates | Yes, one by one |
| **Left readable** | Statutes, provinces, professions, ages, civil status, years alone, rates, areas | You can mask them by hand |

- If a detected value remains in the copy, or if the local model does not answer, nothing is written.
- Nothing is handed over before a person has read and approved the copy.
- The label table never leaves the computer.

## The window

It has five screens. It opens no network port, and its page can neither load nor send anything. It speaks French or English: choose at the bottom left. The labels stay in French, since detection was measured that way.

| Screen | What it does |
| --- | --- |
| **Documents** | Shows each original facing its copy, and tells if they still match |
| **To review** (À vérifier) | Shows the real values and the copy side by side, to correct and approve |
| **Give to the AI** (Donner à l'IA) | Masks your question with the same labels, and copies it with the approved copies |
| **Restore** (Restaurer) | Puts the real values back in the answer you paste |
| **Local model** (Modèle local) | Lets you choose the model, with what each one found on our fictitious texts |

**Help**, at the bottom left, explains the screen you are on. F1 opens it too.

You can also open the window from the Terminal: `uv run --env-file .env deid window`.

## The commands

The same steps, in the Terminal:

```bash
uv run --env-file .env deid mask document.txt --folder dossier_01
uv run deid approve document_1 --folder dossier_01
uv run deid restore answer.md --folder dossier_01
```

`mask` reads text files (`.txt`, `.md`), Word files (`.docx`) and PDFs that hold text (`.pdf`). The commands use the model of `.env`; the choice made in the window holds for the window only.

With the commands, you write to the AI yourself. Give it the approved copy only. Ask it to copy the labels exactly, without adding anything inside the brackets. Tell it that a letter after the number marks the same thing written another way: `[PERSONNE_1b]` ("Rousseau") is the person of `[PERSONNE_1]` ("Gilles Rousseau"). The window adds this instruction by itself.

**Scanned PDFs** go through a local OCR first, which turns the picture of a page into text. [Unlimited-OCR](https://github.com/boisalai/Unlimited-OCR) does it and writes Markdown:

```bash
~/Code/Unlimited-OCR/ocr-pdf ~/Depersonnalisation/scan.pdf -o ~/Depersonnalisation/scan.md
uv run --env-file .env deid mask ~/Depersonnalisation/scan.md --folder dossier_01
```

Keep that file outside the repository, since it holds the real values. Compare it with the scan: a word the OCR misread comes back misread in the answer.

## Where the files go

Everything goes to `~/Depersonnalisation/`, with one folder for each folder of originals. Documents of one folder share their labels. In the window, one line of the list is one folder of your computer, with all its files, and the tool uses the same name. With the commands, you choose the name, such as `dossier_01`.

| File | Holds real values? | Can it go to an AI? |
| --- | --- | --- |
| `to_review/` | It may: nobody has read it yet | No |
| `approved/` | Only what you chose to show | **Yes** |
| `table.json` | Yes, all of them | Never |
| `restored/` | Yes | Never |

### From an original to its copy

Each original that the tool can read gives one copy, a text file with a number. The tool reads the subfolders of the originals, but it does not create them again: all the copies are at the same level.

Here is a folder of three documents. The first copy is approved, and the two others wait for your review:

```text
Sale/                            ~/Depersonnalisation/Sale/
  Deed of sale.docx                approved/
  Email from the seller.txt          document_1.txt
  Annexes/                         to_review/
    Mandate.pdf                      document_2.txt
                                     document_3.txt
                                   table.json
                                   register.jsonl
```

| Original | Copy |
| --- | --- |
| `Annexes/Mandate.pdf` | `document_1.txt` |
| `Deed of sale.docx` | `document_2.txt` |
| `Email from the seller.txt` | `document_3.txt` |

- **Why a number?** The name of a file or of a subfolder often holds the name of a client.
- **Which number?** The numbers follow the order in which you mask the documents. If you mask them all at once, it is the alphabetical order of their paths, subfolders included. A document keeps its number if you mask it again.
- **Which copy is which?** The **Documents** screen shows each original facing its copy. The link is kept in `table.json`.
- **When does a copy move?** When you approve it, it goes from `to_review/` to `approved/`. `register.jsonl` gets one line for each approval.
- **What does a copy hold?** Only text: the images and the layout stay in the original, which the tool never changes.

### Another place for the approved copies

You can choose another folder for the approved copies. A place that iCloud, OneDrive, another cloud, Syncthing or Git watches is refused. There too, the copies go to one folder with the name of yours, such as `Sale/`, without its subfolders.

The same goes for `~/Depersonnalisation/` itself, since it holds the real values. If one of these services watches it, the tool writes nothing new there until you stop that.

## How it works

- **Rules** find numbers and fixed forms: lots, land register numbers, postal codes, phone numbers, prices, dates and so on. They need no model.
- **A local model** (Qwen4, served by oMLX or Ollama) finds names, addresses and places. It returns words; the code locates them in the text.
- **Labels** keep one number per value and one letter per way of writing it. "TROIS CENT MILLE DOLLARS (300 000 $)" becomes `[PRIX_1]`, and "300 000 $" becomes `[PRIX_1b]`. The restored text is identical, except for the case of a name and for line breaks.
- **Verification** reads the copy again and blocks the output if a detected value remains.

The connection to the model refuses any host other than this computer, ignores the proxies set on it and follows no redirect.

## Other local models

The window lists every model that oMLX or Ollama serves. To add one, download it there, then click **Refresh the list**. Five were tried with oMLX on our fictitious texts, one text at a time, for 100 seconds each:

| Model | Values found | Names and places | Time per text |
| --- | --- | --- | --- |
| **Qwen4 35B**, recommended | 155 of 155 | 77 of 77 | 2 s |
| Qwen3.8 27B | 67 of 68 | 28 of 29 | 13 s |
| Qwen3-VL 30B | 92 of 95 | 51 of 54 | 4 s, 2 texts failed |
| Inkling 2 Mini | 15 of 15 | 7 of 7 | 60 s |
| Ministral 3 14B, from Mistral | 105 of 115 | 55 of 63 | 4 s |

A slow model read fewer texts, so the totals differ. The prompt was tuned with Qwen4, which favours it. The logos of the window come from [Lobe Icons](https://github.com/lobehub/lobe-icons), MIT License; they belong to their owners.

## Tests and measurements

```bash
uv run pytest
uv run python -m deid_roundtrip.evaluation
uv run --env-file .env python -m deid_roundtrip.evaluation --detector llm
```

The tests run offline. The second command measures the rules alone, and the third one the rules and the model together. Three sets of fictitious texts measure detection:

- the deeds, by default;
- short messages, with `--set messages`;
- an exam written by someone else, with `--set exam`. It comes from [DocCloak.Core](https://github.com/WLojek/DocCloak.Core), under the Apache License 2.0.
