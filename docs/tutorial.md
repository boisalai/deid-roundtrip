# Tutorial: de-identify a document before giving it to an AI

En français : [tutorial.fr.md](tutorial.fr.md)

The application **Dépersonnaliser** removes from a document what identifies people directly, **before** the document is given to a public AI such as Claude or ChatGPT. It replaces the names, the addresses and the numbers with neutral labels. Once the AI has answered, it puts the real information back in the answer.

The replacement and the restoration take place on your computer. The public AI receives only the de-identified copy.

> [!WARNING]
> **This is a prototype for personal use, not a product for professional practice.** Use it with fictitious data only: it must never receive a real client document. Every document in this tutorial is invented.
>
> **A de-identified (pseudonymized) document is still personal information.** It is not anonymized: the label table makes the process reversible, and the context alone can still identify someone. Privacy law and professional secrecy therefore continue to apply to it.
>
> The software comes with no guarantee that every identifying detail is found. Nothing here is legal advice.

## Why de-identify a document

A deed of sale, a contract or an email contains personal information: names, addresses, dates of birth, numbers.

A public AI runs on the servers of an outside company. Giving it a document means sending that document to this company. Three risks follow:

- **loss of control**: the information leaves the computer, and cannot be taken back;
- **reuse**: depending on the terms of the service, it can be kept, or used to improve the AI;
- **breach of a duty**: the protection of personal information and professional secrecy may forbid this transmission.

Yet the AI rarely needs to know who the people are. It can sum up a deed, explain a clause or prepare a letter without knowing who sells and who buys. The document must therefore be de-identified first, then given to the AI.

## What "de-identify" means

To de-identify a document is to replace each piece of information that identifies a person directly with a label. This process is also called **pseudonymization**.

Here is an extract from the deed used in this tutorial:

| Version | Text |
| --- | --- |
| Original document | Margaret O'CONNELL, retired teacher, residing at 4512 Hawthorn Crescent, Montréal (Québec) H3Z 0Z7 |
| De-identified copy | `[PERSONNE_3]`, retired teacher, residing at `[ADRESSE_2]`, `[LIEU_2]` (Québec) `[CODE_POSTAL_2]` |

A person always has the same label. The AI can therefore follow who does what, without knowing who it is. The labels are in French, as [Part 10](#language) explains.

The application keeps a **label table** on the computer, which links each label to its real value. This table makes it possible to restore the answer. It must never be sent to anyone.

**De-identified is not anonymized.** In Quebec, the [private sector privacy Act](https://www.legisquebec.gouv.qc.ca/fr/document/lc/p-39.1) tells the two apart. The quotes are in French, word for word:

- information is « dépersonnalisé lorsque ce renseignement ne permet plus d'identifier directement la personne concernée » (section 12): it no longer identifies the person directly;
- it is anonymized only « lorsqu'il est, en tout temps, raisonnable de prévoir dans les circonstances qu'il ne permet plus, de façon irréversible, d'identifier directement ou indirectement cette personne » (section 23): as far as one can reasonably foresee, nobody can go back, even indirectly.

The application de-identifies. The table makes it possible to go back, and the context can still point to someone. A de-identified copy therefore always calls for care. The [sanitization standard](sanitization.md) gives more details.

## The four steps

| Step | Description | Place |
| --- | --- | --- |
| 1. **Mask** | The application creates a copy of the document and replaces the information with labels | Your computer |
| 2. **Review and approve** | A person reads the copy, corrects it and approves it | Your computer |
| 3. **Ask the AI** | That person pastes the question and the approved copy in the AI of their choice | The AI service |
| 4. **Restore** | The application puts the real values back in the answer of the AI | Your computer |

The application never communicates with the public AI. The person copies and pastes the message, after reading it.

**Two AIs take part, with different roles:**

- **the local model** finds the names in the documents. It runs on your computer and reads the original document;
- **the public AI**, such as Claude or ChatGPT, answers the question. It reads only the de-identified copy.

## Limits

- The application can miss information. Reading by a person remains essential.
- Details without a name can be enough to recognize someone, such as "the only physician of the village".
- The application is an aid. It replaces neither professional judgment nor legal advice.

## Objectives of the tutorial

The tutorial applies these four steps to a fictitious sale. At the end, you will be able to:

- explain why a label is better than a black bar;
- distinguish what the tool detects from what only a person can see;
- correct a copy, to mask more or to mask less;
- recognize what can be given to an AI, and what must never be;
- check that a copy still matches its original.

The parts build on each other. Reading them in order is recommended the first time.

## Preparation

1. Install the tool and create its icon. The [README](../README.md#install) describes these steps.
2. Copy the practice folder. Type this command in the Terminal, from the folder of the project. On Windows, the Terminal is called PowerShell:

   ```bash
   cp -R data/practice/en ~/Examples
   ```

3. Open the program that runs the model on your computer: **oMLX** on a Mac, **Ollama** on Linux or Windows. oMLX does not start by itself.
4. Open **Dépersonnaliser**:
   - on a Mac, with Spotlight: ⌘ + Space, then its name;
   - on Windows, in the Start menu;
   - on Linux, in the applications menu.
5. Click **English**, at the bottom left. The window opens in French the first time, then keeps this choice.

The pictures of this tutorial come from a Mac. The window has the same screens and the same buttons on Linux and Windows. On Windows, it has not been tried yet: the [README](../README.md#install) tells what was checked on each system.

The folder `~/Examples/Sale` contains five files. Each one illustrates a different case.

| File | Case illustrated |
| --- | --- |
| `Deed of sale.docx` | A Word file, with a comment, a deleted passage and a sketch |
| `Email from the seller.txt` | The same people, named differently |
| `Annexes/Mandate.pdf` | A PDF that contains text |
| `Annexes/Scanned receipt.pdf` | A PDF that contains only an image |
| `Annexes/Budget.xlsx` | A format that the tool does not read |

## Overview of the window

The left bar gives access to every feature.

| Element | Purpose |
| --- | --- |
| The list, at the top | Select the working folder, or add one |
| **Originals** and **De-identified copies** | See where the documents are and where the approved copies go. A click changes the location |
| **Documents** | See each original facing its copy |
| **Give to the AI** | Prepare the question and the copies to attach |
| **Restore** | Put the real values back in the answer |
| **To review** | Open a copy that is not approved yet |
| **Local model** | Select the model that finds the names, on the computer |
| **Français** and **English** | Change the language of the window |
| **Help** | Open a short help on the current screen |
| **Version** | See the version number and what is new |

Two colours always have the same meaning:

- **burgundy** marks a real value, which stays on the computer;
- **green** marks a label, or a copy that can leave.

The window sends nothing to the Internet. A message leaves the computer only when a person pastes it in an online AI. The section **Where my data goes**, in the help, gives more details.

## Part 1. Select the folder

**Purpose:** tell the application where the documents to de-identify are.

Each line of the list, at the top left, stands for **one folder of the computer, with all its files**. It has the name of that folder.

Keeping one folder per case is recommended. The [end of this part](#add-another-folder) gives the reason.

### First opening

![The first screen, which asks where the documents are](images/en/start.png)

Click **Choose a folder**. A dialog opens.

![The dialog to choose a folder: the grey box tells what the folder holds](images/en/choose.png)

There are several ways to reach a folder:

- **by its name**: type `Sale` in the field at the top;
- **by its path**: paste `~/Examples/Sale` in the same field;
- **by browsing**: click in the list, or in the path shown above it;
- **by a shortcut**, on the left: **Home**, **Documents**, **Desktop** or **Downloads**. The locations already chosen appear under **Recent**;
- **by the usual dialog of the system**: click **Browse…**.

Read the grey box before confirming. It states how many files the tool sees, subfolders included. Then click **Choose this folder**.

The tool reads the originals, but never changes them.

### Locations shown

The list now shows `Sale`. The two lines under it give the locations:

- **Originals**: `~/Examples/Sale`. The tool has read-only access to them.
- **De-identified copies**: `~/Depersonnalisation/Sale/approved`. The approved copies are stored there. [Part 8](#part-8-select-the-location-of-the-copies) explains how to select another location.

The **Documents** screen shows the same locations. Each one has a **Change** button and an **Open the folder** link.

### Add another folder

1. Open the list, at the top left.
2. Select **Add a folder…**.
3. Select the folder, then click **Choose this folder**.

The folder joins the list under its own name. If it is already in the list, it opens, without a duplicate.

If two folders have the same name, the list adds the folder that contains them: `Smith/Sale` and `Brown/Sale`.

The **Change** button, beside **Originals**, is used in two cases:

- **the wrong folder was selected**, and nothing is masked yet: the new one replaces it in the list;
- **the folder was moved or renamed**: once its new location is given, the copies stay linked to their originals.

In all other cases, the new folder is added to the list. The previous one stays there, with its copies.

**Reason for one folder per case.** All the documents of a folder share the same labels. A person therefore has the same label in the deed, in the email and in the mandate, and the AI can make the link. In another folder, the numbering starts again and refers to other people.

## Part 2. Mask the documents

**Purpose:** create a copy of each document, where labels replace the personal information. The originals are not changed.

Click the black button, at the top right. It states the number of documents to process: **Mask 4 documents**.

The model reads the documents one at a time, on the computer. A copy that is ready can be reviewed while the model reads the next ones.

![Three copies to review, a scan without a copy and an Excel file that is not read](images/en/documents.png)

Each line links an original, on the left, to its copy, on the right. The status, in the middle, gives the state of the document.

| Status | Meaning |
| --- | --- |
| **Waiting** | The model will read this document in its turn |
| **Masking…** | The model is reading this document now |
| **To review** | The copy is made, but nobody has approved it yet |
| **No copy yet** | The document has no copy |
| **Format not read** | The tool does not read this type of file |

The copies are called `document_1`, `document_2`, and so on. The [end of this part](#from-an-original-to-its-copy) shows which copy comes from which original.

### The scanned PDF

`Scanned receipt.pdf` has no copy. A message in burgundy gives the reason: this PDF contains only images.

A scanned page is a picture. Its text must first be extracted with optical character recognition (OCR). [Unlimited-OCR](https://github.com/boisalai/Unlimited-OCR) does this on the computer. It was made for a Mac:

```bash
cd ~/Examples/Sale/Annexes
~/Code/Unlimited-OCR/ocr-pdf "Scanned receipt.pdf" -o "Scanned receipt.md"
```

In the window, click **Compare again**. The new `.md` file appears in the list, ready to be masked. Compare it with the image first: a word misread by the OCR stays wrong until the end.

This step is optional. The rest of the tutorial does not depend on it.

### The Excel workbook

`Budget.xlsx` has the status **Format not read**. The tool reads Word files (`.docx`), PDFs that contain text, and `.txt` and `.md` files. It also lists the other files, to show that they have no copy.

### From an original to its copy

Each original that the tool can read gives one copy, a text file with a number. The folder `Sale` therefore gives three copies:

```text
~/Examples/Sale/                 ~/Depersonnalisation/Sale/
  Deed of sale.docx                to_review/
  Email from the seller.txt          document_1.txt
  Annexes/                           document_2.txt
    Mandate.pdf                      document_3.txt
    Scanned receipt.pdf            table.json
    Budget.xlsx
```

If all the documents are masked at once, the numbers are the following:

| Original | Copy |
| --- | --- |
| `Annexes/Mandate.pdf` | `document_1.txt` |
| `Deed of sale.docx` | `document_2.txt` |
| `Email from the seller.txt` | `document_3.txt` |

- **Reason for a number.** The name of a file or of a subfolder often contains the name of a client.
- **Order of the numbers.** They follow the order in which the documents are masked. They can therefore differ from those in the pictures. A document keeps its number if it is masked again.
- **Subfolders.** The tool reads them, but does not create them again. All the copies are at the same level.
- **Link with the original.** The **Documents** screen shows it. The tool keeps it in `table.json`.
- **Content of a copy.** It contains only text. The images and the layout stay in the original.

## Part 3. Review a copy

**Purpose:** find what the application missed, and what could still point to someone, before the copy leaves the computer.

This step is the most important one. The tool proposes, and the person decides.

Click **Review**, beside `Deed of sale.docx`.

### Read the copy

The real values are on the left and the copy is on the right, line facing line.

**Purpose of the labels.** With black bars, the AI could not distinguish the seller from the buyers. With labels, it sees that one person sells and that two others buy. It follows the facts without knowing who the people are.

Four features make reading easier:

- **Hovering over a label**: its real value is highlighted on the other side.
- **Clicking a label in the list on the right**: the text scrolls to it.
- **Selecting a view**, at the top: **Real values**, **Side by side** or **Copy only**. The last one shows only what the AI will read.
- **Open the original**: the original file opens. The text on the left is rebuilt from the copy, so a name can differ from the original by its capitals.

**Letter after the number.** The number identifies the person or the thing. The letter marks another way of writing it. For example, `[PERSONNE_1]` can stand for "Priya Ramanathan" and `[PERSONNE_1b]` for "Ramanathan". Both refer to the same person.

### Mask information that was missed

Read the copy as someone who does not know the case would. The question to ask is the following: **does this text make it possible to guess who the people are?**

The names are gone, but the professions remain: "retired teacher", "physician". The tool leaves them on purpose, since they are not names. In a small town, they could still be enough to identify someone.

1. In the copy, select **retired teacher**.
2. A menu opens and offers the types of label.
3. Click **Other**.

![The words "retired teacher" are selected, and a menu offers the kinds of label](images/en/select.png)

Repeat the operation with **physician**.

There is a second method. On the right, under **Mask something**, type the words, select the type, then click **Mask**. The tool states how many times these words can still be read. This method also confirms that a name does not remain anywhere.

In both cases, the words are masked everywhere in the copy.

### Leave a price readable

In Part 5, the AI will have to compute 2% of the price. It cannot compute with a label. The price must therefore stay readable.

1. Find the price in the deed.
2. Click its green label.
3. Click **Leave readable in the copy**.

![The menu of the price shows its real value and a button to leave it readable](images/en/label.png)

In the list on the right, the price moves to **Left readable by you**. The **Mask again** button masks it again.

The same operation is possible with a date or a place. Each time, check that the AI needs this information. Otherwise, keep the label.

### Undo a correction

Click **Undo**, or press ⌘Z. On Linux and Windows, it is Ctrl+Z. Each click undoes the last correction.

The corrections become final when the copy is approved. You can visit the other screens during a review: the corrections are kept. Before it opens another copy or another folder, the window asks for confirmation.

### Unmask a name masked by mistake

For this exercise, approve the deed first, as [Part 4](#part-4-approve-a-copy) explains. Then open the email from the seller.

The email says that the plan of the house was inspired by Frank Lloyd Wright. This famous architect has no connection with the sale. Masking his name protects nobody.

The model may have masked the name or left it readable. If it is readable, mask it for the exercise: select the name, then click **Person**.

Then click its label. For a name, the menu does not offer to leave it readable in one click. It offers **Masked by mistake…**.

![The menu of a name offers "Masked by mistake…"](images/en/mistake.png)

Click this button. The window shows the exact words that the AI will be able to read, and how many times they appear.

![The dialog asks you to confirm before the name is shown](images/en/unmask.png)

- **Keep masked** changes nothing.
- **Unmask** makes the name readable. This choice is suitable only if the name does not refer to anyone who must be protected.

The tool unmasks only the form shown. If the same name is written differently elsewhere, that other form stays masked.

### Information that always stays masked

| Type of information | Possible action |
| --- | --- |
| A price, a date, a place | Leave it readable |
| A person, a professional, a company | Unmask it after confirmation, if it was masked by mistake |
| An address, a postal code, a phone number, an email, a date of birth, a number | None: **This kind of information always stays masked.** |

The mandate gives two examples: a date of birth and a social insurance number. Their labels offer no button.

Information masked with **Other** follows the same rule. To make it readable, use **Undo** before the approval.

The [sanitization standard](sanitization.md) gives the full list and the reasons for these choices.

## Part 4. Approve a copy

**Purpose:** confirm that a person has read the whole copy. Only an approved copy can be given to a public AI.

![Every box is ticked and the button to approve is green](images/en/approve.png)

Under **Before you approve**, tick each box after doing the check that it describes.

| Box | Reason |
| --- | --- |
| Comments not copied | A Word comment can contain a name. It does not go in the copy |
| Deleted passages not copied | Word sometimes keeps deleted text. It does not go in the copy |
| Images not copied | The tool does not read images. The sketch of the deed must be checked by eye |
| The model also saw… | The model named words that the tool did not find in the text. They must be looked for |
| Unmasked: … | A name was unmasked. The AI will be able to read it |
| I have read the whole copy. | The tool can miss a value |

Only the boxes that apply to the document appear. **Open the original** gives access to the comment, the deleted passage and the sketch.

The button stays pale until every box is ticked. Then click **Approve the copy**.

**Human review is the last protection.** No automatic check replaces it.

The approved copy moves from the folder `to_review/` to the folder `approved/`. A message confirms the approval and names the next copy to review. Approve the deed and the email. Leave the mandate with the status **To review**: it will be used in Part 7.

## Part 5. Give to the AI

**Purpose:** ask a public AI, such as Claude or ChatGPT, a question without sending it any real name.

Click **Give to the AI**. At the top, under **Copies to attach**, tick the copy of the deed. Only the approved copies appear there.

Write the question on the left, **with the real names**:

> Sum up this deed in three points for Priya Ramanathan: what she is buying, from whom, and how much 2% of the price is. I must answer her before January 10, 2027.

The right side shows what the AI will receive. Priya Ramanathan has the same label as in the deed.

Always write the question in this window, never directly in the AI, which would then see the real name.

### Correct the question

The deadline is masked too. It identifies nobody, and the AI may need it. Click its label, on the right, then **Leave readable in the question**.

![The menu of the date in the question, with a button to leave it readable](images/en/date.png)

Under the question, the line **Left readable:** keeps a record of this choice. A click on the date, in this line, masks it again.

The reverse operation is possible: select a word on the right, then select its type to mask it.

### Check the message, then copy it

Wait for the green sentence confirming that the local model has read the question. Then click the line that starts with "Followed by the instruction".

![The question is ready, and the instruction for the AI is open below it](images/en/message.png)

The message contains three elements:

- the question, masked;
- an instruction, which asks the AI to copy the labels without changing them;
- the ticked copies.

Read the right side one last time. Click **Copy the message**, then paste it in the AI of your choice, such as Claude or ChatGPT. Until then, the text stays in the clipboard of this computer: the tool asks the system not to offer it to the other devices.

### When the local model does not answer

The tool then looks only for the numbers, the prices, the dates and the names already known in the folder. A new name could be missed. The question must therefore be read again, and the box **I have read it again: no name is left.** ticked, to enable the button.

It is preferable to open oMLX or Ollama, then to change the question, which starts a new reading.

## Part 6. Restore the answer

**Purpose:** read the answer of the AI with the real names, although the AI never received them.

Copy the answer of the AI. In the window, click **Restore**, then paste it on the left.

![The answer with its labels on the left, and with the real values in burgundy on the right](images/en/restore.png)

The real values come back on the right. Those that were masked were never sent to the AI.

For these pictures, the local model played the part of the AI. The answer obtained will therefore be different.

### Read the answer

**The tool restores the names, but does not correct the AI.** Always check:

- **the arithmetic**: 2% of $612,000 is $12,240;
- **the roles**: who sells and who buys;
- **the wording**: a label does not say whether to write "he" or "she".

### Correct a label changed by the AI

An AI can change a label, or invent one. To try it, replace the number of a label with 99 in the text on the left, as in `[PERSONNE_99]`. The picture also shows `[ADDRESS_2]`: an AI sometimes translates the word of a label.

![Two altered labels are underlined on the right, and named at the bottom](images/en/altered.png)

On the right, the label is underlined. At the bottom, a line names it: **Left as it is, unknown or altered**. The tool never guesses. Find the right label in the copy, then correct it on the left.

### Keep the answer

- **Copy** places the restored text in the clipboard of this computer.
- **Save** writes it in `~/Depersonnalisation/Sale/restored/`, then opens that folder.

**This text contains the real names. It must never go back to an AI.** To ask another question, return to **Give to the AI**.

## Part 7. Follow the changes

**Purpose:** avoid giving an AI a copy that no longer matches its original.

An original can change after the masking. The copy then no longer matches it.

To try it:

1. Open `Email from the seller.txt` in TextEdit.
2. Change the phone number, then save the file.
3. Return to **Documents**, then click **Compare again**.

![One copy to review, one whose original changed, one that matches and two files without a copy](images/en/match.png)

| Status | Meaning | Action |
| --- | --- | --- |
| **To review** | Nobody has approved the copy yet | Click **Review** |
| **Original changed** | The original has changed since the masking | Click **Redo the copy**, then review it |
| **Copy changed** | The copy has changed since its approval | Click **Redo the copy**, then review it |
| **No copy yet** | The document is not masked, or could not be | Click **Mask**, or read the message |
| **Not tracked** | The copy comes from an old version of the tool | Click **Redo the copy** |
| **Original missing** | The original was moved or deleted | Put it back in the folder. The tool recognizes it, even renamed |
| **Matches** | The copy is approved and nothing has changed | The copy can be given to the AI |
| **Format not read** | The tool does not read this type of file | Save it as Word, PDF or text |

**Redo the copy** keeps the same labels. The words masked by hand stay masked. The prices left readable are masked again: make them readable a second time, if needed. The previous approved copy stays in place until the new one is approved.

The filters, above the list, show one status at a time. **All** shows the whole list again.

**Method of comparison.** The tool does not rely on the date of the file. It compares a fingerprint, which is a short code computed from the content. If a single letter changes, the fingerprint changes too.

## Part 8. Select the location of the copies

**Purpose:** store the approved copies where they are needed, without any service sending them elsewhere automatically.

By default, the approved copies go to `~/Depersonnalisation/`, in a folder with the name of the folder of originals. Another location can be selected.

On the **Documents** screen, click **Change**, beside **De-identified copies**. The line with the same name, in the left bar, opens the same dialog.

![A folder watched by Syncthing is refused, and the button is disabled](images/en/refused.png)

Some locations are refused. The box turns red and gives the reason.

| Refused location | Reason |
| --- | --- |
| iCloud, OneDrive or another cloud | The copies would leave the computer at once |
| A folder watched by Syncthing | The copies would go to another device |
| A folder watched by Git | A commit could publish the copies |
| The folder of the originals | The copies would mix with the originals |
| A folder of the tool, for another folder of originals | The copies of the two folders would mix |

To see a refusal, paste the path of the folder of this project, which Git watches. Then click **Close**, without changing anything.

When the selected location is allowed:

- the tool creates a folder there, with the name of the folder of originals. If it is the name of a client, give the copies to the AI one by one, never the folder;
- the copies are all at the same level there too, without the subfolders of the originals;
- the copies already approved are moved there;
- **the table of the real values never moves**.

The folder `~/Depersonnalisation/` follows the same rule, since it contains the real values. If a cloud, Syncthing or Git watches it, the tool refuses to write anything new there.

The originals can be in a cloud. The window mentions it, but does not forbid it.

## Part 9. Select the local model

**Purpose:** select the model that finds the names in the documents. It runs on the computer and has no link with the public AI.

Click **Local model**, at the bottom left.

![The models of the server, with what each one found on our fictitious texts](images/en/model.png)

The model finds the names, the addresses and the places. The rules find the numbers, the prices and the dates, whatever the model.

Each line gives four measurements:

- **values found**: what the model and the rules masked, out of the total to mask;
- **names and places**: the most important measurement, since the rules find very few of them;
- **s per text**: the average time for a short text;
- **texts read**: the number of texts processed in 100 seconds. A slow model read fewer texts, so its result is less conclusive.

**Qwen4 35B** is recommended. It found everything in the test texts, and it is the fastest. **Ministral 3 14B**, from Mistral, missed 8 names or places out of 63. Each missed name must be found by the person who reviews.

The test texts were fictitious and known in advance. A perfect result on them does not guarantee a perfect result on other documents.

### Add a model

1. Download the model in oMLX or Ollama.
2. In the window, click **Refresh the list**.
3. If the model does not appear, close oMLX or Ollama, then open it again.

A new model is marked "Never tried here: nobody knows what it misses." Its copies need an even more careful review.

The choice applies to the next documents. The copies already made do not change.

### What is particular to Ollama

- **Some models of Ollama run on the Internet.** Their name ends with `cloud`. The window does not show them, and the tool refuses them: they would read the original document.
- **Ollama cuts a text that is too long, without saying so.** The names in the missing part would stay readable. The tool therefore checks the length before each reading. If the text is too long, nothing is written and a message explains it. Then raise the "Context length" in the settings of Ollama.
- **No model has been measured with Ollama yet.** The results on view come from oMLX. Read the copies with more attention.

## Part 10. Language, help and version

**Purpose:** change the language of the window and find help.

### Language

Click **Français**, at the bottom left, to change to French. Click **English** to return to English.

- Nothing is lost: neither the corrections, nor the question, nor the pasted answer.
- The tool keeps this choice for the next openings.
- The instruction given to the AI follows the language of the window.
- On a Mac, the menu at the top of the screen changes at the next opening.

**The labels stay in French**, even in the English window. The detection was measured with these labels. Translating them would mean repeating every measurement.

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
| `IDENTIFIANT` | Health insurance, licence, passport, account, password, link to a web page |
| `LOT`, `INSCRIPTION`, `MINUTE` | Lot, registration at the land register, notarial minute |
| `NEQ`, `TAXE`, `DOSSIER` | Enterprise number, tax number, court file |
| `NUMERO` | Any other number, and what is masked as **Other** |

### Help

Click **Help**, at the bottom left, or press F1.

![The help sheet, open at the section of the current screen](images/en/help.png)

The sheet opens at the section of the current screen. It also contains the other sections: **Documents**, **Review a copy**, **Give to the AI**, **Restore an answer**, **Local model**, **Where my data goes**, **Labels and colours** and **Shortcuts**. A click on a title opens the section. The Esc key, or the **Close** button, closes the sheet.

### Version

Click the version number, beside the help.

![The card of the version, with what is new](images/en/about.png)

The sheet states the version in use and what is new. The [changelog](../CHANGELOG.md) gives the full history.

## Part 11. Use the commands of the Terminal

**Purpose:** de-identify a document and restore an answer without opening the window.

The same steps exist as commands. Run them from the folder of the project.

```bash
uv run --env-file .env deid mask ~/Examples/Sale/"Deed of sale.docx" --folder practice
uv run deid approve document_1 --folder practice
uv run deid restore ~/Depersonnalisation/answer.md --folder practice
```

- `mask` creates the copy.
- `approve` shows the copy, then waits for an instruction: `mask`, `reveal`, `show`, `approve` or `quit`.
- `restore` puts the real values back in the answer of the AI. Paste that answer in a file first, outside the folder of the project.

Three differences with the window:

- the commands use the model of the file `.env`, not the one selected in the window;
- they do not mask the question, and do not explain the labels to the AI. The [README](../README.md#the-commands) suggests an instruction;
- they never unmask a name, even one masked by mistake.

**Folders created with the commands.** The name given after `--folder` is the name of the folder of the tool. The window keeps one line per folder of originals:

- if two folders of the tool have the same originals, it shows the one with the most copies. This command opens the other one: `uv run --env-file .env deid window --folder practice`;
- if the originals come from several folders of the computer, it shows only the documents already masked.

A scanned PDF must first go through the OCR, as in [Part 2](#the-scanned-pdf). Then give the `.md` file to `mask`.

## Self-assessment

Answering each question before showing the answer is recommended.

<details>
<summary>1. A copy no longer contains any name. Is it anonymized?</summary>

No. It is de-identified. The label table makes it possible to find the real values again, and the context can still point to someone. The section [What "de-identify" means](#what-de-identify-means) explains the difference.
</details>

<details>
<summary>2. The AI must compute a tax on the price. What must be done?</summary>

During the review, click the label of the price, then **Leave readable in the copy**. The AI cannot compute with a label.
</details>

<details>
<summary>3. The restored answer contains a mistake. Can it be pasted in the AI to be corrected?</summary>

No. It contains the real names. The remark must be written in **Give to the AI**, which masks it.
</details>

<details>
<summary>4. Every name is masked, but the copy says "the only physician of the village, aged 42". Can it be approved?</summary>

Not yet. Together, these words can point to a single person. The tool does not see it. They must be selected, then masked with **Other**.
</details>

<details>
<summary>5. A document has the status "Original changed". Can its approved copy still be given to the AI?</summary>

The tool allows it, but the copy no longer matches the original. It is preferable to click **Redo the copy**, then to review it and approve it again.
</details>

<details>
<summary>6. Which file must never leave the computer?</summary>

`table.json`, which links each label to its real value. The texts of the folder `restored/` must never be given to an AI either.
</details>

## Troubleshooting

See the **Help** first, at the bottom left of the window, then this table.

| Situation | Solution |
| --- | --- |
| The local model does not answer | Open oMLX or Ollama. In **Local model**, click **Refresh the list** |
| A text is too long for the memory of the model | Raise the context length in Ollama, then try again |
| The tool says that there is not enough free memory | Close other apps, above all another model that is running, or choose a smaller model |
| The key of the server is missing or has changed | Check the file `.env` of the project, then open the tool again |
| A name is still readable in the copy | Select it, then select its type |
| The window refuses to mask the selected words | Part of them is already masked, or a word is cut. Select only the rest, in whole words |
| The **Approve the copy** button stays pale | Tick every box |
| The copy changed on the disk | Another program changed it. Open it again, then review it |
| A copy is greyed out in **Give to the AI** | It has changed since its approval. Redo it |
| A label is underlined after the restoration | The AI changed it. Correct it in the text on the left |
| No value comes back | Check the selected folder, at the top left |
| A document has no copy, with a message in burgundy | Read the message: it states the problem of the file |
| macOS asks for access to a folder | Accept, if this folder was selected in the window. The question may name "python" |
| The location of a folder of the list is no longer known | Select it in the list, then read the line **Originals** |

## Location of the files

Each folder of the list has its own folder in `~/Depersonnalisation/`. To open it:

- on a Mac, use the menu Go of the Finder, then "Go to Folder…", and paste `~/Depersonnalisation`;
- on Windows, paste `%USERPROFILE%\Depersonnalisation` in the address bar of the File Explorer;
- on Linux, open your home folder, then `Depersonnalisation`.

| File | Contains real values | Can be given to an AI |
| --- | --- | --- |
| `to_review/` | Possibly: nobody has approved it yet | No |
| `approved/` | Only those left readable | **Yes** |
| `table.json` | Yes, all of them | Never |
| `restored/` | Yes | Never |

A register, `register.jsonl`, also keeps a record of each approval.

## Keyboard shortcuts

| Key | Effect |
| --- | --- |
| F1 | Open the help of the current screen |
| ⌘Z on a Mac, Ctrl+Z on Linux and Windows | Undo the last correction, during a review |
| Esc | Close a menu or a sheet |
| Tab, then Enter | Go to a label of the copy, then open its menu |

## End of the exercise

Once the exercise is finished, the practice files can be deleted:

1. In the window, check that `Sale` stands for `~/Examples/Sale`.
2. Put `~/Examples` in the Trash.
3. Put `~/Depersonnalisation/Sale` in the Trash. This folder contains the copies and the table of the exercise. Without this table, an answer can no longer be restored. `Sale` then leaves the list.
4. If you followed Part 11, put `~/Depersonnalisation/practice` in the Trash too.

To consolidate these skills, repeating the exercise with another fictitious deed, without the tutorial, is recommended.
