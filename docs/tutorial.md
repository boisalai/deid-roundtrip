# Tutorial: from a deed to an answer

You will take a fictitious deed of sale, make a copy without the names, ask an AI a question about it, then read the answer with the real names.

**What you will learn**

- why a label is better than a black bar;
- what the tool finds by itself, and what only you can see;
- what may go to an AI, and what must never go.

The window is in French. The names of its buttons are given as they are on the screen.

Two colours guide you everywhere:

- **burgundy**: a real value. It stays on your Mac.
- **green**: a label, or a copy that can leave.

## Before you start

Install the tool and make its icon, as the [README](../README.md#install) says. Then make a folder of practice. Everything in it is invented. Run this from the folder of the project:

```bash
mkdir -p ~/Exemples/Vente
textutil -convert docx -inputencoding UTF-8 -output ~/Exemples/Vente/"Acte de vente.docx" data/deed_01.txt
cp data/deed_03.txt ~/Exemples/Vente/"Vente par une société.txt"
cat > ~/Exemples/Vente/"Courriel du vendeur.txt" <<'FIN'
DOCUMENT FICTIF.

Bonjour Me Marchand-Duguay,

Je confirme la vente du 412, rue des Érables-Rouges à Mme Ouellet. Vous pouvez me joindre au 418 555-0142.

Jean-Philippe Tremblay-Auclair
FIN
```

Open **oMLX**, then open **Dépersonnaliser** with Spotlight.

If you already have a case in the tool, open the list at the top left and choose **Nouveau dossier…**. One case, one folder: its documents share their labels.

## Step 1. Choose the originals

On the **Documents** screen, click **Choisir** beside **Originaux**. Go to `Exemples`, then `Vente`, or type "Vente" to search. Then click **Choisir ce dossier**.

![The dialog to choose a folder, which counts one Word file and two text files](images/choose.png)

The grey box tells what the folder holds, before you choose it. The tool only reads your originals. It never changes them.

## Step 2. Mask

Click **Masquer 3 documents**. The model reads each document on your Mac. It takes a few seconds.

![Three originals facing their three copies, all to be reviewed](images/documents.png)

Look at the names on the right: `document_1`, `document_2`, `document_3`. The name of a file often holds the name of a client, so the copy does not keep it.

The line says **À vérifier** (to review). A copy that nobody has read cannot go to an AI.

## Step 3. Read and correct

Click **Vérifier** beside "Acte de vente.docx". The real values are on the left, and the copy is on the right.

The left side is rebuilt from the copy and the label table, so a name can differ from the original by its capitals or a line break. **Ouvrir l'original** opens the file itself.

**Why labels, and not black bars?** With black bars, the AI could not tell the seller from the buyer. With labels, `[PERSONNE_1]` sells and `[PERSONNE_2]` buys. The AI can follow the story without knowing the people.

Now read the copy as a stranger would. **Could you guess who these people are?** The names are gone, but the professions are still there: "technicien en informatique", "infirmière". The tool leaves them on purpose, since they are not names. In a small village, they could be enough.

Select **infirmière** in the copy. A menu opens: click **Autre** (other). Do the same with **technicien en informatique**.

![The word "infirmière" is selected and a menu offers the kinds of label](images/correct.png)

You can also do the reverse. Click a green label to act on it:

| You click | You can |
| --- | --- |
| A price, a place, a date | Leave it readable, with **Laisser lisible dans la copie**. Do it if the AI needs it, for a calculation for example |
| A name | Show it only if it is not a name, with **Masqué par erreur…**. You must confirm |
| An address, a number | Nothing: they always stay masked |

A mistake? Click **Annuler**, or press ⌘Z.

## Step 4. Approve

Read the copy to the end. Then tick **J'ai lu la copie en entier** (I have read the whole copy) and click **Approuver la copie**.

![Both professions are masked, the box is ticked and the button is green](images/approve.png)

The button stays pale until every box is ticked. Other boxes appear when there is something more to look at, such as an image left out of a Word file. This is not a formality. The tool can miss a value, and **your reading is the last protection**.

## Step 5. Ask your question

Click **Donner à l'IA**. Tick `document_1` if it is not ticked, then type your question with the real names:

> Résume cet acte en trois points pour Mélanie Ouellet : ce qu'elle achète, de qui, et à quel prix.

![The question with the real name on the left, and with a label on the right](images/ask.png)

On the right, "Mélanie Ouellet" has become `[PERSONNE_2]`, the same label as in the deed. Always write your question here, never straight in the AI: the AI does not know how to hide a name.

Read the right side, then click **Copier le message**. The message holds three things:

- your question, masked;
- an instruction that asks the AI to copy the labels exactly;
- the approved copy.

Paste it in the AI of your choice. The tool itself sends nothing.

## Step 6. Restore the answer

Copy the answer of the AI. In the window, click **Restaurer** and paste it on the left.

![The answer with labels on the left, and with the real values in burgundy on the right](images/restore.png)

The real values come back on the right, in burgundy. They never went to the AI. A label that the AI changed or invented is underlined: the tool does not guess.

For these pictures, the local model played the part of the AI. Your answer will be different.

**Read the answer too.** In this one, look at the end of point 2. The deed says « le Vendeur », but the answer says « la vendeuse ». A label says nothing about the person, so the AI guessed, and it was wrong. The tool restores the names. It does not correct the AI.

Click **Copier** or **Enregistrer** (save). This text holds the real names: it never goes back to an AI.

## Step 7. When an original changes

Review and approve the email too, `document_2`. Then open the original, change the phone number and save it. Go back to **Documents** and click **Comparer de nouveau**.

![One copy to review, one whose original has changed, and one that matches](images/match.png)

| The line says | It means | What to do |
| --- | --- | --- |
| **Concorde** | The copy matches the original | You can give it to the AI |
| **À vérifier** | Nobody has approved the copy yet | Read it |
| **Original modifié** | The original changed after the masking | Click **Refaire la copie**, then review it again |

The tool does not trust the date of a file. It compares a fingerprint of the content, a short code that changes as soon as one letter changes.

## Check what you have learned

Try to answer before you open each one.

<details>
<summary>1. The copy holds no name. Is it anonymized?</summary>

No. It is de-identified. The label table can bring the names back, and the context can still point to someone. See the [sanitization standard](sanitization.md#de-identified-is-not-anonymized).
</details>

<details>
<summary>2. You want the AI to compute a tax on the sale price. What do you do?</summary>

Show the price during the review: click its label, then **Laisser lisible dans la copie**. The AI cannot compute with `[PRIX_1]`.
</details>

<details>
<summary>3. The restored answer has a mistake. Can you paste it back to the AI to correct it?</summary>

No. It holds the real names. Write your remark in **Donner à l'IA**, which masks it.
</details>

<details>
<summary>4. Which file must never leave the Mac?</summary>

`table.json`, which links each label to its real value. The files of `restored/` must not go to an AI either.
</details>

## If something goes wrong

| What you see | What to do |
| --- | --- |
| The model does not answer | Open oMLX, then click **Modèle local** at the bottom left, and **Actualiser la liste** |
| A name is still readable in the copy | Select it and choose its kind. It is masked everywhere in the copy |
| The folder for the copies is refused | iCloud, another cloud, Syncthing or Git watches it. Choose a folder that stays on this Mac |
| A label is underlined after the restoration | The AI changed it. Find the right one in the copy and correct it on the left |

## To finish

The practice folder is `~/Exemples`. You can put it in the Trash when you are done.
