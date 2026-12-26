# Tutorial: everything the app can do

En français : [tutorial.fr.md](tutorial.fr.md)

You will take a fictitious sale, make copies without the names, ask an AI a question, then read its answer with the real names. On the way, you will meet every screen and every button.

> Use fictitious documents only. This is a prototype.

## What you will learn

- why a label is better than a black bar;
- what the tool finds by itself, and what only you can see;
- how to correct a copy, in both directions;
- what may go to an AI, and what must never go;
- what to do when a document changes after its copy was made.

The parts follow each other. Do them in order the first time.

## Before you start

1. **Install the tool** and make its icon, as the [README](../README.md#install) says.
2. **Copy the practice folder.** Everything in it is invented. Run this from the folder of the project:

   ```bash
   cp -R data/practice/en ~/Examples
   ```

3. **Open oMLX.** This app runs the model on your Mac. It does not start by itself.
4. **Open Dépersonnaliser** with Spotlight.
5. **Click English** at the bottom left. The window opens in French the first time. It then remembers your choice.

The practice folder is called `Sale`. It holds five files, and each one teaches something:

| File | Why it is there |
| --- | --- |
| `Deed of sale.docx` | A Word file with a comment, a deleted passage and a sketch |
| `Email from the seller.txt` | A short text that names the same people another way |
| `Annexes/Mandate.pdf` | A PDF with text, a date of birth and a social insurance number |
| `Annexes/Scanned receipt.pdf` | A scan: the page is a picture, without any text |
| `Annexes/Budget.xlsx` | An Excel file, which the tool does not read |

## The window at a glance

The bar on the left is always there. From top to bottom:

| Place | What it does |
| --- | --- |
| The list at the top | Shows the folder you work on, and lets you open or add another one |
| **Originals** and **De-identified copies** | Show where the originals of this case are, and where the approved copies go. Click a line to change the place |
| **Documents** | Shows each original facing its copy |
| **Give to the AI** | Prepares your question |
| **Restore** | Puts the real values back in an answer |
| **To review** | Lists the copies that nobody has approved yet |
| **Local model** | Shows the model in use, and lets you choose another one |
| **Français**, **English** | Changes the language of the window |
| Version, with its number | Tells what is new |
| **Help** | Explains the screen you are on |

Two colours guide you everywhere:

- **burgundy** is a real value. It stays on your Mac.
- **green** is a label, or a copy that can leave.

The window sends nothing to the Internet. You copy a text, and you paste it where you want. A message leaves your Mac only when you paste it in an online AI. The section **Where my data goes**, in the help, says it again.

## Part 1. Choose the folder

One line of the list, at the top left, is **one folder of your Mac, with all its files**. It has the name of that folder.

Keep one folder per case. You will see why [below](#add-another-folder).

### The first time

On your first visit, the window asks where your documents are.

![The first screen, which asks where the documents are](images/en/start.png)

Click **Choose a folder**. A dialog opens. Go to `Examples`, then `Sale`.

![The dialog to choose a folder: the grey box tells what the folder holds](images/en/choose.png)

There are several ways to get there:

- click the folders one after the other, or a name in the path above the list;
- type a part of the name in the search box, such as "Sale";
- paste a full path, such as `~/Examples/Sale`;
- use **Recent**, which appears once you have chosen a folder;
- click **Open the Finder** to use the usual dialog of the Mac.

Read the grey box before you go on. It tells how many files the folder holds, subfolders included. Then click **Choose this folder**.

The tool only reads your originals. It never changes them.

### What the left bar shows

The list now shows `Sale`. Two lines under it give the places:

- **Originals**: `~/Examples/Sale`. The tool only reads them.
- **De-identified copies**: `~/Depersonnalisation/Sale/approved`. The copies you approve go there. [Part 8](#part-8-choose-where-the-copies-go) tells how to choose another place.

The **Documents** screen shows the same places. Each one has a button **Change** and a link **Open in the Finder**.

### Add another folder

1. Open the list at the top left.
2. Choose **Add a folder…**.
3. Show the folder, then click **Choose this folder**.

It joins the list under its name. If it is already there, it opens: you never get a duplicate.

Do two folders have the same name? The list adds the folder that holds them: `Smith/Sale` and `Brown/Sale`.

**Change**, beside **Originals**, is for two cases:

- **you chose the wrong folder**, and nothing is masked yet: the new one takes its place in the list;
- **you moved or renamed the folder**: show its new place, and your copies stay linked to their originals.

Otherwise, the new folder is added to the list, and the old one stays there with its copies.

**Why one folder per case?** All the documents of a folder share their labels. The buyer has the same label in the deed and in the email, so the AI can make the link. In another folder, the labels start again from 1 and stand for other people.

## Part 2. Mask

Click **Mask 4 documents**. The model reads them one after the other, on your Mac. You can already review a copy while it reads the next one.

![Three copies to review, a scan without a copy and an Excel file that is not read](images/en/documents.png)

Look at the right side. The copies are called `document_1`, `document_2` and so on. The name of a file often holds the name of a client, so the copy does not keep it. Your numbers can differ from the pictures.

Now look at the middle:

- **To review**: the copy is made, and nobody has approved it yet. Three documents are there.
- **No copy yet**: the scan has no copy. The message in burgundy says why.
- **Format not read**: the tool does not read Excel files.

### The scan

A scan is a picture. The tool cannot find a name in a picture. You must first turn the picture into text, with a tool of character recognition. [Unlimited-OCR](https://github.com/boisalai/Unlimited-OCR) does it on your Mac:

```bash
~/Code/Unlimited-OCR/ocr-pdf ~/Examples/Sale/Annexes/"Scanned receipt.pdf" -o ~/Examples/Sale/Annexes/"Scanned receipt.md"
```

Then click **Compare again**. The new text file appears, and you can mask it like the others. Compare it with the scan: a word that was misread comes back misread. This step is optional here.

### The Excel file

Nothing to do. If you need such a document, save it as a PDF or as a text, then mask that file.

## Part 3. Review

Click **Review** beside "Deed of sale.docx". The real values are on the left, and the copy is on the right.

### Read

**Why labels, and not black bars?** With black bars, the AI could not tell the seller from the buyers. With labels, one person sells and two others buy. The AI follows the story without knowing the people.

A letter sometimes follows the number. `[PERSONNE_1]` can be "Priya Ramanathan", and `[PERSONNE_1b]` "Ramanathan" alone. It is the same person, written another way. You will see it in the email.

A few things help you read:

- Move the mouse over a label. Its real value lights up on the other side.
- Click a label in the list on the right of the window. The copy scrolls to it.
- Use the three views at the top: **Real values**, **Side by side** and **Copy only**. **Copy only** is what the AI would see. It is also useful when someone can see your screen.
- Click **Open the original** to see the file itself. The left side is rebuilt from the copy, so a name can differ from the original by its capitals or a line break.

### Mask what is missing

Read the copy as a stranger would. **Could you guess who these people are?**

The names are gone, but the professions are still there: "retired teacher", "physician". The tool leaves them on purpose, since they are not names. In a small town, they could be enough.

Select **retired teacher** in the copy. A menu opens. Click **Other**.

![The words "retired teacher" are selected, and a menu offers the kinds of label](images/en/select.png)

Do the same with **physician**. The deed says it twice, and one click masks both.

You can also type the words instead of selecting them:

1. Type them in the box under **Mask something**, on the right.
2. The window tells how many times the copy still holds them.
3. Choose the kind of label, then click **Mask**.

This is the best way to check that a word is really gone.

### Leave a price readable

The AI cannot compute with a label such as `[PRIX_1]`. In Part 5, you will ask it for a percentage of the price. So it must see the price.

Click the label of the price in the copy. A menu shows the real value. Click **Leave readable in the copy**.

![The menu of the price shows its real value and a button to leave it readable](images/en/label.png)

You can do this with a price, a place or a date. The value moves to **Left readable by you**, in the list on the right. Click **Mask again** there if you change your mind.

### Go back

Click **Undo**, or press ⌘Z. You can go back several times, one correction at a time.

You can visit the other screens in the middle of a review: your corrections wait for you. If you open another copy or another folder, the window asks first. Choose **Go on reviewing** to keep them.

### A name masked by mistake

Approve the deed first, as Part 4 explains. Then open the email and come back here.

The email names Frank Lloyd Wright. He was a famous architect, and he has nothing to do with this sale. There is nobody to protect here.

The model may have masked him, or not. If his name is still readable, mask it yourself to practise: select it, then click **Person**.

Now click his label. The menu offers **Masked by mistake…**.

![The menu of a name offers "Masked by mistake…"](images/en/mistake.png)

A name is never shown with one click. The window tells which words the AI would read, and how many times.

![The dialog asks you to confirm before the name is shown](images/en/unmask.png)

Click **Unmask** to confirm, or **Keep masked**. If you unmask a name, a new box to tick appears before the approval.

### What always stays masked

Addresses, postal codes, phone numbers, emails, dates of birth and every number that points to a person, a property or a file. Click such a label: the menu says that it always stays masked. A wrong click would give away too much. What you mask as **Other** stays masked too, unless you undo it.

The [sanitization standard](sanitization.md) gives the full list, and the reasons.

## Part 4. Approve

Look at the bottom right, under **Before you approve**. The button stays pale until you have ticked every box.

![Every box is ticked and the button to approve is green](images/en/approve.png)

Each box is there for a reason:

| The box speaks of | Why |
| --- | --- |
| Comments not copied | A comment can hold a name. It stays in the original |
| Deleted passages not copied | Word keeps what was deleted. It stays in the original |
| Images not copied | The tool cannot read a picture. Look at what it shows |
| Words that the model also saw | The model named something that is not in the text as such. Look for it |
| Unmasked names | The AI will read them. Be sure of it |
| **I have read the whole copy.** | The tool can miss a value |

The last box is always there. This is not a formality: **your reading is the last protection**.

Click **Approve the copy**. The next screen offers the next copy to review, or your question to the AI.

## Part 5. Give to the AI

Click **Give to the AI**. Under **Copies to attach**, tick the deed. Then type this question on the left, with the real names:

> Sum up this deed in three points for Priya Ramanathan: what she is buying, from whom, and how much 2% of the price is. I must answer her before January 10, 2027.

The right side shows what the AI will receive. "Priya Ramanathan" has the same label as in the deed. The rules mask first. Then the local model reads the question again, and the note at the bottom tells you when it is done.

Always write your question here, never straight in the AI. The AI does not know how to hide a name.

### Correct the question

The date was masked too. The AI may need it, and it identifies nobody. Click its label, then **Leave readable in the question**.

![The menu of the date in the question, with a button to leave it readable](images/en/date.png)

The date is now listed after **Left readable:**. Click it there to mask it again.

You can also select words on the right side to mask them, as in a copy.

### Copy the message

Open the line at the bottom, which starts with "Followed by". It shows the instruction that the AI will receive with your question.

![The question is ready, and the instruction for the AI is open below it](images/en/message.png)

Read the right side one last time. Then click **Copy the message**. The message holds three things:

1. your question, masked;
2. the instruction, which asks the AI to copy the labels exactly;
3. the approved copies that you ticked.

Paste it in the AI of your choice. The copied text stays on this Mac: your other devices do not receive it.

### If the local model does not answer

The window says so. Only the numbers and the names it already knows were looked for. A new name could still be there. Read the question yourself, then tick **I have read it again: no name is left.** The button to copy becomes available.

## Part 6. Restore the answer

Copy the answer of the AI. In the window, click **Restore** and paste it on the left.

![The answer with its labels on the left, and with the real values in burgundy on the right](images/en/restore.png)

The real values come back on the right. They never went to the AI, except the price and the date that you chose to show.

For these pictures, the local model played the part of the AI. Your answer will be different.

**Read the answer too.** The tool restores the names. It does not correct the AI. Check the arithmetic, for example: 2% of $612,000 is $12,240.

### A label that the AI changed

An AI can alter a label, or invent one. Try it: in the text on the left, change the number of a label to 99. In another one, translate `ADRESSE` to `ADDRESS`.

![Two altered labels are underlined on the right, and named at the bottom](images/en/altered.png)

Both labels are underlined, and named at the bottom. The tool does not guess. Find the right labels in the copy, and correct them on the left.

### Keep the answer

- **Copy** puts the restored text in the clipboard, on this Mac only.
- **Save** writes it in `~/Depersonnalisation/Sale/restored/`, and opens that folder.

This text holds the real names. It never goes back to an AI.

## Part 7. Follow the changes

A document can change after its copy was made. The copy is then out of date.

Try it. Approve the email if you have not done it yet. Open the original, change the phone number and save it. Go back to **Documents** and click **Compare again**.

![One copy to review, one whose original changed, one that matches and two files without a copy](images/en/match.png)

Here is every status you can meet:

| Status | What it means | What to do |
| --- | --- | --- |
| **To review** | The copy waits for a person | Click **Review** |
| **Original changed** | The original changed after the masking | Click **Redo the copy** |
| **Copy changed** | Someone changed the approved copy | Click **Redo the copy** |
| **No copy yet** | The document was never masked, or it could not be | Click **Mask**, or read the message |
| **Not tracked** | The copy comes from an old version of the tool, which kept no fingerprint | Click **Redo the copy** |
| **Original missing** | The original was moved out of the folder, or deleted | Put it back, or leave it |
| **Matches** | The copy is approved, and nothing has changed since | Click **Give to the AI** |
| **Format not read** | The tool does not read this kind of file | Save it as Word, PDF or text |

**Redo the copy** makes a new copy, to review like the first one. The words you masked by hand are masked again. The prices you left readable are masked too: show them again if you need to. The old approved copy stays until you approve the new one.

The buttons above the list are filters. Click one to see a single status.

**How does the tool know?** It does not trust the date of a file. It compares a fingerprint of the content: a short code that changes as soon as one letter changes.

## Part 8. Choose where the copies go

The approved copies go to `~/Depersonnalisation/`, in a folder with the name of your own folder. You can choose another place. On the **Documents** screen, click **Change** beside **De-identified copies**. The line with the same name, in the left bar, opens the same dialog.

Some places are refused:

![A folder watched by Syncthing is refused, and the button is disabled](images/en/refused.png)

| Refused | Why |
| --- | --- |
| iCloud, or another cloud | The copies would leave your Mac at once |
| Syncthing | The copies would go to your other devices |
| Git | A commit could publish the copies |
| The folder of the originals | Originals and copies must not be mixed |
| A folder that the tool made for another line of the list | The copies of the two must not be mixed |

Only you decide when a copy leaves. A folder that sends files by itself would decide for you.

If you choose another place, the copies already approved move there, in a folder with the name of your own folder. If it is the name of a client, give the copies to the AI one by one, never the folder. The table of the real values never moves. It stays in `~/Depersonnalisation/`.

## Part 9. Choose the local model

Click **Local model** at the bottom left.

![The models of the server, with what each one found on our fictitious texts](images/en/model.png)

The model finds names, addresses and places. The rules find numbers, prices and dates, whatever model you choose.

For each model, the figures tell:

- how many values were found, out of how many;
- how many names and places were found. **This is the figure that counts most**, since the rules cannot find most of them;
- how long a text takes, and how many texts were read. A slow model read fewer texts, so its score says less.

Our advice: keep **Qwen4 35B**. It found everything on our texts, and it is the fastest. Ministral 3 14B missed 8 names or places out of 63. If you use it, read its copies with more care.

A perfect score on our texts does not promise a perfect score on yours.

**To add a model**, add it in oMLX, then click **Refresh the list**. A model that was never tried here says so. Nobody knows what it misses.

Your choice holds for the next documents. The copies already made do not change.

## Part 10. Language, help and version

Click **Français** or **English** at any time, even in the middle of a review. You lose nothing. The menu at the top of the screen follows the next time you open the app.

### Help

You do not need to keep this page open. Click **Help** at the bottom left, or press F1. ⌘? works too.

![The help sheet, open at the section of the current screen](images/en/help.png)

The sheet opens at the section of the screen you are on. There is one section for each screen. Three more follow: **Where my data goes**, **Labels and colours** and **Shortcuts**. Press Esc to close it. Your work is as you left it.

### Version

Click the version, at the bottom left, to see what is new. The [changelog](../CHANGELOG.md) tells the whole story.

![The card of the version, with what is new](images/en/about.png)

### Why do the labels stay in French?

The tool was made for documents in French, and its detection was measured with French labels. The labels are only names in brackets. The instruction asks the AI to copy them exactly, without translating them. Here is what they mean:

| Label | Meaning |
| --- | --- |
| `PERSONNE` | Person |
| `PROFESSIONNEL` | Professional, such as a notary |
| `SOCIETE` | Company |
| `ADRESSE` | Civic number and street |
| `CODE_POSTAL` | Postal code |
| `LIEU` | Place |
| `TELEPHONE`, `COURRIEL` | Phone number, email |
| `DATE`, `DATE_NAISSANCE` | Date, date of birth |
| `PRIX` | Price |
| `NAS` | Social insurance number |
| `IDENTIFIANT` | Health insurance, licence, passport, account, password |
| `LOT`, `INSCRIPTION`, `MINUTE` | Lot, registration at the land register, notarial minute |
| `NEQ`, `TAXE`, `DOSSIER` | Enterprise number, tax number, court file |
| `NUMERO` | Any other number, and what you mask as **Other** |

## Part 11. Without the window

The same steps exist in the Terminal. Run them from the folder of the project:

```bash
uv run --env-file .env deid mask ~/Examples/Sale/"Deed of sale.docx" --folder practice-terminal
uv run deid approve document_1 --folder practice-terminal
uv run deid restore ~/Depersonnalisation/answer.md --folder practice-terminal
```

- `mask` writes a copy to review.
- `approve` shows the copy, then waits for your corrections. Type `mask PERSONNE` and a name, `reveal PRIX_1`, `show`, `approve` or `quit`.
- `restore` reads the answer of the AI in a file, and writes it again with the real values. Save the answer in that file first.

Three things differ from the window:

- the commands use the model of the file `.env`, not the one you chose in the window;
- they do not mask your question, and you explain the labels to the AI yourself, as the [README](../README.md#the-commands) says;
- they never unmask a name, even one masked by mistake.

With the commands, you name the folder of the tool yourself, after `--folder`. The window keeps one line per folder of your Mac. If two folders of the tool have the same originals, it shows the one with the most copies. To see the other one, write its name: `uv run --env-file .env deid window --folder practice-terminal`. If the originals come from several folders of your Mac, the window shows only the ones already masked.

A scanned PDF goes through `ocr-pdf` first, as in Part 2. Then give the `.md` file to `mask`.

## Check what you have learned

Try to answer before you open each one.

<details>
<summary>1. The copy holds no name. Is it anonymized?</summary>

No. It is de-identified. The label table can bring the names back, and the context can still point to someone. See the [sanitization standard](sanitization.md#de-identified-is-not-anonymized).
</details>

<details>
<summary>2. The AI must compute a tax on the price. What do you do?</summary>

Leave the price readable during the review. The AI cannot compute with a label.
</details>

<details>
<summary>3. Every name is masked, but the copy says "the only physician of the village". Is that enough?</summary>

No. These words can identify someone by themselves. The tool does not see it. You do: select them and mask them.
</details>

<details>
<summary>4. The restored answer has a mistake. Can you paste it back to the AI?</summary>

No. It holds the real names. Write your remark in **Give to the AI**, which masks it.
</details>

<details>
<summary>5. A document says "Original changed". Can you still use its copy?</summary>

It is safer to redo it. The copy may no longer say what the original says.
</details>

<details>
<summary>6. Which file must never leave the Mac?</summary>

`table.json`. It links each label to its real value. The files of `restored/` must not go to an AI either.
</details>

## If something goes wrong

Start with **Help**, at the bottom left of the window. Then look here:

| What you see | What to do |
| --- | --- |
| The model does not answer | Open oMLX, then click **Local model** and **Refresh the list** |
| The key of the server is missing or has changed | Check the file `.env` of the project, then open the app again |
| A name is still readable in the copy | Select it and choose its kind. It is masked everywhere in the copy |
| The window refuses to mask the words you selected | Part of them is already masked, or it is not a whole word. Select only the rest |
| A copy cannot be ticked in **Give to the AI** | It changed since its approval. Redo it from **Documents** |
| The window finds no label when you restore | You may be in another folder. Choose the right one at the top left |
| You no longer know where a folder of the list is | Choose it in the list, then read the line **Originals** under it |
| A document has no copy, and a message in burgundy | Read the message. It tells what is wrong with the file |
| The Mac asks for access to a folder | Accept it if you chose that folder. The question may name "python" |

## Where your files are

The tool keeps everything in `~/Depersonnalisation/`, with one folder for each line of the list. To go there, open the Finder, then the menu Go, then "Go to Folder…", and paste `~/Depersonnalisation`.

| File | Holds real values? | Can it go to an AI? |
| --- | --- | --- |
| `to_review/` | It may: nobody has approved it yet | No |
| `approved/` | Only what you chose to show | **Yes** |
| `table.json` | Yes, all of them | Never |
| `restored/` | Yes | Never |

## Shortcuts

| Key | What it does |
| --- | --- |
| ⌘Z | Takes back the last correction of a copy |
| F1, or ⌘? | Opens the help |
| Esc | Closes a menu, a dialog or the help |
| Enter, on a label of a copy | Opens the menu of the label |

## To finish

- First check in the window that `Sale` stands for `~/Examples/Sale`.
- Put `~/Examples` in the Trash.
- The tool still keeps its copies and its table in `~/Depersonnalisation/Sale`. Put that folder in the Trash too: `Sale` will leave the list. Without its table, an answer can no longer be restored.
- Did you try Part 11? Put `~/Depersonnalisation/practice-terminal` in the Trash too.
