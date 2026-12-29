# Changelog

What each version brings. The window shows the latest one: click "Version" at the bottom left.

## Next

- The dialogs name the file they speak of, and each button says what it does.
- Names with any accent of the Latin alphabets are masked, such as García or Dvořák. Before, only the accents of French were known, even when masking by hand.
- Accents that a program wrote as two characters no longer hide a name or a date.
- Masking "11" no longer touches "ville", nor "Élie" the word "elle". A misread name, such as "Gi1les", is still found.
- Two ways of writing that differ by an accent or a misread character, such as "Côté" and "Cote" or "2O1" and "201", have two labels: `[PERSONNE_1]` and `[PERSONNE_1b]`. Each one comes back as it was.
- When a copy is made again, what you masked by hand in this document stays masked, even a single word in lower case or a short number.
- When the model finds "Chantal Pépin" and forgets "Chantal" or "Pépin" alone, the tool looks for them, with their capital letter.
- A name of two letters, such as "Li" or "Ng", is masked where it has its capital letter. One that is also a small word, such as "Le", is masked only after a title: "M. Le".
- A social insurance number is masked however it is written, such as `046.454.286` or with a digit in each box. So is a phone number such as `418/555-0199`, a lot such as `4.377.219` and a price such as `1.500,00 $`.
- A date of birth is recognized after "Date de naissance", "né à Lévis, le" or "DOB", and always stays masked. Before, it could take the label of a plain date, which you can show. The same day written elsewhere in the document stays masked too.
- In a question that you paste, a phone number or a postal code with a no-break space or hyphen, as Word and many web pages write them, no longer stays readable.
- A name written with a joined "ﬁ", an unusual apostrophe or a long dash is masked like the others: these characters become plain letters, apostrophes and hyphens in the copy. "Jean-Pierre Roy" is also found as "Jean Pierre Roy".
- A link to a page is masked whole, since it can hold a name or open a file by itself. The address of a site alone, such as `www.exemple.ca`, stays readable.
- An approved copy no longer shows **Matches** when its original has changed since, even if a newer copy was made and then deleted.
- A line cut in the register, after a power failure for example, no longer blocks the folder.
- In a dialog, ⌘Z no longer takes back a correction of the copy behind it.
- When the memory is too full for the local model, the tool says so, instead of asking you to open oMLX or Ollama.
- A folder whose table is damaged says so, and the other folders can still be opened. A folder duplicated in the Finder no longer stops the window from opening: the list leaves it aside.
- Nothing new is written if a cloud, Syncthing or Git watches the folder `Depersonnalisation` itself, where the real values are. What is already there can still be read.
- The window and a command, or two windows, can work on the same folder at once: each one waits its turn to write. If the other one takes too long, the tool says so and keeps your corrections.
- The place of the approved copies is checked down to the folder that receives them, even if it was already there or is a link.

## 0.5.0, 2026-12-25

- The tool runs on Linux and Windows too. On Linux, the window was tried from end to end, in a virtual computer. On Windows, only the tests ran, in an emulator: consider it experimental until someone tries the window.
- The local model can be served by Ollama. A model of Ollama that runs on the Internet is refused, and so is a text that Ollama would cut without saying so.
- More places are refused for the copies: the folders of OneDrive, Dropbox, Google Drive, Nextcloud and other clouds.
- The window says the same words on the three systems, such as **Browse…** and **Open the folder**.
- `deid app` makes the icon of each system: an app on a Mac, an entry in the applications menu on Linux, a shortcut in the Start menu on Windows.
- In French, the window and the instruction given to the AI say "vous", like the tutorial.

## 0.4.0, 2026-12-25

- One line of the list is one folder of your Mac, with all its files. It has the name of that folder: there is no other name to invent.
- **Add a folder…** replaces the sheet of 0.3.0: choose the folder, and it joins the list. If it is already there, it opens.
- A folder made with the commands shows every document of the directory of its originals too. Before, it showed only the ones already masked.
- Before the first choice, the window shows a single button.

## 0.3.0, 2026-12-25

- **New folder** asks for everything on one sheet: the name, the folder of the originals, and the place of the approved copies.
- Under the name of a folder, the left bar shows the originals and the de-identified copies. Click one to change its place.
- The two buttons that change a place look the same. When nothing is chosen yet, there is only one thing to click.
- A folder made with the commands also tells what it stands for: the names of its documents, and where they are.
- The help tells where the data goes. The padlock of the left bar is gone: it checked nothing.

## 0.2.0, 2026-12-25

- The window speaks French or English. The choice is at the bottom left, and it is kept. The labels stay in French.
- Help in the window, for each screen: click **Help** at the bottom left, or press F1.
- Under the name of a folder, the window shows where its originals are and where the tool keeps its files.
- Ministral 3 14B, from Mistral, joins the models that were tried. Qwen4 35B is still the most complete.
- Each model shows the logo of its publisher.
- A practice folder and a complete tutorial, in French and in English.
- The version, in the window and with `deid --version`.

## 0.1.0, 2026-12-25

- Mask, approve and restore, with commands and in a window.
- Text, Word and PDF files.
- A question masked like the copies, before it goes to an AI.
- An icon that opens the window without the Terminal.
