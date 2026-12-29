# Tutoriel : dépersonnaliser un document avant de le soumettre à une IA

In English: [tutorial.md](tutorial.md)

L'application **Dépersonnaliser** sert à retirer d'un document ce qui identifie directement les personnes, **avant** de le soumettre à une IA publique, comme Claude ou ChatGPT. Elle remplace les noms, les adresses et les numéros par des étiquettes neutres. Lorsque l'IA a répondu, elle remet les vraies informations dans la réponse.

Le remplacement et la restauration se font sur votre ordinateur. L'IA publique reçoit seulement la copie dépersonnalisée.

> [!WARNING]
> **Cette application est un prototype pour usage personnel, et non un produit destiné à la pratique professionnelle.** Utilisez-la seulement avec des données fictives : elle ne doit recevoir aucun document réel de client. Tous les documents de ce tutoriel sont inventés.
>
> **Un document dépersonnalisé (pseudonymisé) demeure un renseignement personnel.** Il n'est pas anonymisé : la table des étiquettes rend le procédé réversible, et le contexte seul peut encore faire reconnaître quelqu'un. Les lois sur la protection des renseignements personnels et le secret professionnel continuent donc de s'y appliquer.
>
> Rien ne garantit que l'application trouve tous les renseignements qui identifient une personne. Ce tutoriel ne constitue pas un avis juridique.

## Pourquoi dépersonnaliser un document

Un acte de vente, un contrat ou un courriel contient des renseignements personnels : des noms, des adresses, des dates de naissance, des numéros.

Une IA publique fonctionne sur les serveurs d'une entreprise externe. Lui soumettre un document revient à transmettre ce document à cette entreprise. Trois risques en découlent :

- **la perte de maîtrise** : les renseignements quittent l'ordinateur, sans retour possible ;
- **la réutilisation** : selon les conditions du service, ils peuvent être conservés ou servir à améliorer l'IA ;
- **le manquement à une obligation** : la protection des renseignements personnels et le secret professionnel peuvent interdire cette transmission.

Or l'IA a rarement besoin de connaître l'identité des personnes. Elle peut résumer un acte, expliquer une clause ou préparer une lettre sans savoir qui vend et qui achète. Le document doit donc être dépersonnalisé d'abord, puis soumis à l'IA.

## Ce que signifie « dépersonnaliser »

Dépersonnaliser un document, c'est remplacer chaque information qui identifie directement une personne par une étiquette. Ce procédé porte aussi le nom de **pseudonymisation**.

Voici un extrait de l'acte utilisé dans ce tutoriel :

| Version | Texte |
| --- | --- |
| Document original | Mélanie OUELLET, infirmière, domiciliée au 88, avenue du Petit-Bois, Québec (Québec) G1R 0Z2 |
| Copie dépersonnalisée | `[PERSONNE_2]`, infirmière, domiciliée au `[ADRESSE_2]`, `[LIEU_2]` (Québec) `[CODE_POSTAL_2]` |

Une même personne porte toujours la même étiquette. L'IA peut donc suivre qui fait quoi, sans savoir de qui il s'agit.

L'application conserve sur l'ordinateur une **table des étiquettes**, qui relie chaque étiquette à sa vraie valeur. Cette table permet de restaurer la réponse. Elle ne doit jamais être transmise.

**Dépersonnaliser n'est pas anonymiser.** Au Québec, la [Loi sur la protection des renseignements personnels dans le secteur privé](https://www.legisquebec.gouv.qc.ca/fr/document/lc/p-39.1) distingue les deux :

- un renseignement est « dépersonnalisé lorsque ce renseignement ne permet plus d'identifier directement la personne concernée » (article 12) ;
- il est anonymisé seulement « lorsqu'il est, en tout temps, raisonnable de prévoir dans les circonstances qu'il ne permet plus, de façon irréversible, d'identifier directement ou indirectement cette personne » (article 23).

L'application dépersonnalise. La table permet de revenir en arrière, et le contexte peut encore faire reconnaître quelqu'un. Une copie dépersonnalisée demande donc toujours de la prudence. La [norme d'assainissement](sanitization.md), en anglais, donne plus de détails.

## Les quatre étapes

| Étape | Description | Lieu |
| --- | --- | --- |
| 1. **Masquer** | L'application crée une copie du document et y remplace les renseignements par des étiquettes | Votre ordinateur |
| 2. **Vérifier et approuver** | Une personne lit la copie, la corrige et l'approuve | Votre ordinateur |
| 3. **Interroger l'IA** | Cette personne colle sa question et la copie approuvée dans l'IA de son choix | Le service d'IA |
| 4. **Restaurer** | L'application remet les vraies valeurs dans la réponse de l'IA | Votre ordinateur |

L'application ne communique jamais avec l'IA publique. La personne copie et colle elle-même le message, après l'avoir lu.

**Deux IA interviennent, avec des rôles différents :**

- **le modèle local** repère les noms dans les documents. Il fonctionne sur votre ordinateur et lit le document original ;
- **l'IA publique**, comme Claude ou ChatGPT, répond à la question. Elle lit seulement la copie dépersonnalisée.

## Limites

- L'application peut manquer une information. La lecture par une personne reste indispensable.
- Des détails sans nom peuvent suffire à reconnaître quelqu'un, comme « la seule infirmière de l'île ».
- L'application est une aide. Elle ne remplace ni le jugement professionnel, ni un avis juridique.

## Objectifs du tutoriel

Le tutoriel applique ces quatre étapes à une vente fictive. À la fin, vous saurez :

- expliquer pourquoi une étiquette vaut mieux qu'une barre noire ;
- distinguer ce que l'outil détecte de ce que seule une personne peut voir ;
- corriger une copie, pour masquer plus ou pour masquer moins ;
- reconnaître ce qui peut être donné à une IA et ce qui ne doit jamais l'être ;
- vérifier qu'une copie correspond encore à son original.

Les parties se suivent. Il est conseillé de les lire dans l'ordre la première fois.

## Préparation

1. Installez l'outil et créez son icône. Le [README](../README.md#install), en anglais, décrit ces étapes.
2. Copiez le dossier d'exercice. Écrivez cette commande dans le Terminal, depuis le dossier du projet. Sous Windows, le Terminal s'appelle PowerShell :

   ```bash
   cp -R data/practice/fr ~/Exemples
   ```

3. Ouvrez le programme qui fait tourner le modèle sur votre ordinateur : **oMLX** sur un Mac, **Ollama** sous Linux ou Windows. oMLX ne démarre pas tout seul.
4. Ouvrez **Dépersonnaliser** :
   - sur un Mac, avec Spotlight : ⌘ + Espace, puis son nom ;
   - sous Windows, dans le menu Démarrer ;
   - sous Linux, dans le menu des applications.

Les images de ce tutoriel viennent d'un Mac. La fenêtre a les mêmes écrans et les mêmes boutons sous Linux et Windows. Sous Windows, elle n'a pas encore été essayée : le [README](../README.md#install) indique ce qui a été vérifié pour chaque système.

Le répertoire `~/Exemples/Vente` contient cinq fichiers. Chacun illustre un cas différent.

| Fichier | Cas illustré |
| --- | --- |
| `Acte de vente.docx` | Un fichier Word, avec un commentaire, un passage supprimé et un croquis |
| `Courriel du vendeur.txt` | Les mêmes personnes, nommées autrement |
| `Annexes/Mandat.pdf` | Un PDF qui contient du texte |
| `Annexes/Reçu numérisé.pdf` | Un PDF qui ne contient qu'une image |
| `Annexes/Budget.xlsx` | Un format que l'outil ne lit pas |

## Présentation de la fenêtre

La barre de gauche donne accès à toutes les fonctions.

| Élément | Fonction |
| --- | --- |
| La liste, tout en haut | Choisir le répertoire de travail, ou en ajouter un |
| **Originaux** et **Copies dépersonnalisées** | Voir où sont les documents et où vont les copies approuvées. Un clic permet de changer l'endroit |
| **Documents** | Voir chaque original en face de sa copie |
| **Donner à l'IA** | Préparer la question et les copies à joindre |
| **Restaurer** | Remettre les vraies valeurs dans la réponse |
| **À vérifier** | Ouvrir une copie qui n'est pas encore approuvée |
| **Modèle local** | Choisir le modèle qui repère les noms, sur l'ordinateur |
| **Français** et **English** | Changer la langue de la fenêtre |
| **Aide** | Ouvrir une aide courte sur l'écran affiché |
| **Version** | Voir le numéro de version et les nouveautés |

Deux couleurs ont toujours le même sens :

- **le bordeaux** désigne une vraie valeur, qui reste sur l'ordinateur ;
- **le vert** désigne une étiquette, ou une copie qui peut sortir.

La fenêtre n'envoie rien sur Internet. Un message quitte l'ordinateur seulement lorsqu'une personne le colle dans une IA en ligne. La section **Où vont mes données**, dans l'aide, donne plus de détails.

## Partie 1. Choisir le répertoire

**But :** indiquer à l'application où se trouvent les documents à dépersonnaliser.

Chaque ligne de la liste, en haut à gauche, représente **un répertoire de l'ordinateur, avec tous ses fichiers**. Elle porte le nom de ce répertoire.

Il est recommandé de garder un répertoire par affaire. La [fin de cette partie](#ajouter-un-autre-répertoire) en donne la raison.

### Première ouverture

![La fenêtre à la première ouverture : aucun dossier choisi, et un bouton pour en choisir un](images/fr/start.png)

Cliquez sur **Choisir un dossier**. Une boîte de choix s'ouvre.

![La boîte de choix ouverte sur le dossier Vente, avec le nombre de fichiers de chaque sorte](images/fr/choose.png)

Il y a plusieurs façons d'atteindre un répertoire :

- **par son nom** : écrivez `Vente` dans le champ du haut ;
- **par son chemin** : collez `~/Exemples/Vente` dans le même champ ;
- **par la navigation** : cliquez dans la liste, ou dans le chemin affiché au-dessus ;
- **par un raccourci**, à gauche : **Départ**, **Documents**, **Bureau** ou **Téléchargements**. Les endroits déjà choisis paraissent sous **Récents** ;
- **par la boîte habituelle du système** : cliquez sur **Parcourir…**.

Avant de valider, lisez le cadre gris. Il indique combien de fichiers l'outil voit, sous-dossiers compris. Cliquez ensuite sur **Choisir ce dossier**.

L'outil lit les originaux, mais ne les modifie jamais.

### Emplacements affichés

La liste montre maintenant `Vente`. Les deux lignes placées en dessous donnent les emplacements :

- **Originaux** : `~/Exemples/Vente`. L'outil y accède en lecture seule.
- **Copies dépersonnalisées** : `~/Depersonnalisation/Vente/approved`. Les copies approuvées y sont rangées. La [partie 8](#partie-8-choisir-lemplacement-des-copies) explique comment choisir un autre endroit.

L'écran **Documents** montre les mêmes emplacements. Chacun a un bouton **Changer** et un lien **Ouvrir le dossier**.

### Ajouter un autre répertoire

1. Ouvrez la liste, en haut à gauche.
2. Choisissez **Ajouter un dossier…**.
3. Sélectionnez le répertoire, puis cliquez sur **Choisir ce dossier**.

Le répertoire entre dans la liste sous son nom. S'il s'y trouve déjà, il s'ouvre, sans doublon.

Si deux répertoires ont le même nom, la liste ajoute celui qui les contient : `Tremblay/Vente` et `Roy/Vente`.

Le bouton **Changer**, à côté de **Originaux**, sert dans deux cas :

- **le mauvais répertoire a été choisi**, et rien n'est encore masqué : le nouveau remplace l'ancien dans la liste ;
- **le répertoire a été déplacé ou renommé** : une fois le nouvel endroit indiqué, les copies restent liées à leurs originaux.

Dans les autres cas, le nouveau répertoire s'ajoute à la liste. L'ancien y reste, avec ses copies.

**Raison d'un répertoire par affaire.** Tous les documents d'un répertoire partagent les mêmes étiquettes. Une même personne porte donc la même étiquette dans l'acte, dans le courriel et dans le mandat, et l'IA peut faire le lien. Dans un autre répertoire, la numérotation recommence et désigne d'autres personnes.

## Partie 2. Masquer les documents

**But :** créer une copie de chaque document, où des étiquettes remplacent les renseignements personnels. Les originaux ne sont pas modifiés.

Cliquez sur le bouton noir, en haut à droite. Il indique le nombre de documents à traiter : **Masquer 4 documents**.

Le modèle lit les documents un à la fois, sur l'ordinateur. Une copie prête peut être vérifiée pendant que le modèle lit les suivants.

![Cinq originaux en face de leurs copies : trois à vérifier, un sans copie, un format non lu](images/fr/documents.png)

Chaque ligne relie un original, à gauche, à sa copie, à droite. Le statut, au milieu, indique l'état du document.

| Statut | Signification |
| --- | --- |
| **En attente** | Le modèle lira ce document à son tour |
| **Masquage…** | Le modèle lit ce document en ce moment |
| **À vérifier** | La copie est faite, mais personne ne l'a encore approuvée |
| **Sans copie** | Le document n'a pas de copie |
| **Format non lu** | L'outil ne lit pas ce type de fichier |

Les copies s'appellent `document_1`, `document_2`, et ainsi de suite. La [fin de cette partie](#de-loriginal-à-sa-copie) montre quelle copie vient de quel original.

### Le PDF numérisé

`Reçu numérisé.pdf` reste sans copie. Un message en bordeaux en donne la raison : ce PDF ne contient que des images.

Une page numérisée est une photo. Il faut d'abord en extraire le texte par reconnaissance de caractères (OCR). L'outil [Unlimited-OCR](https://github.com/boisalai/Unlimited-OCR) le fait sur l'ordinateur. Il a été conçu pour un Mac :

```bash
cd ~/Exemples/Vente/Annexes
~/Code/Unlimited-OCR/ocr-pdf "Reçu numérisé.pdf" -o "Reçu numérisé.md"
```

Dans la fenêtre, cliquez ensuite sur **Comparer de nouveau**. Le nouveau fichier `.md` paraît dans la liste, prêt à être masqué. Comparez-le d'abord avec l'image : un mot mal lu par l'OCR reste mal écrit jusqu'à la fin.

Cette étape est facultative. Le reste du tutoriel n'en dépend pas.

### Le classeur Excel

`Budget.xlsx` porte le statut **Format non lu**. L'outil lit les fichiers Word (`.docx`), les PDF qui contiennent du texte et les fichiers `.txt` et `.md`. Il affiche aussi les autres fichiers, pour signaler qu'ils n'ont pas de copie.

### De l'original à sa copie

Chaque original que l'outil peut lire donne une seule copie, un fichier texte qui porte un numéro. Le répertoire `Vente` donne donc trois copies :

```text
~/Exemples/Vente/                ~/Depersonnalisation/Vente/
  Acte de vente.docx               to_review/
  Courriel du vendeur.txt            document_1.txt
  Annexes/                           document_2.txt
    Mandat.pdf                       document_3.txt
    Reçu numérisé.pdf              table.json
    Budget.xlsx
```

Si tous les documents sont masqués d'un coup, les numéros sont les suivants :

| Original | Copie |
| --- | --- |
| `Acte de vente.docx` | `document_1.txt` |
| `Annexes/Mandat.pdf` | `document_2.txt` |
| `Courriel du vendeur.txt` | `document_3.txt` |

- **Raison d'un numéro.** Le nom d'un fichier ou d'un sous-dossier contient souvent le nom d'un client.
- **Ordre des numéros.** Ils suivent l'ordre dans lequel les documents sont masqués. Ils peuvent donc différer de ceux des images. Un document garde son numéro s'il est masqué de nouveau.
- **Sous-dossiers.** L'outil les lit, mais ne les recrée pas. Toutes les copies sont au même niveau.
- **Lien avec l'original.** L'écran **Documents** le montre. L'outil le conserve dans `table.json`.
- **Contenu d'une copie.** Elle contient seulement du texte. Les images et la mise en page restent dans l'original.

## Partie 3. Vérifier une copie

**But :** repérer ce que l'application a manqué, et ce qui pourrait encore faire reconnaître quelqu'un, avant que la copie quitte l'ordinateur.

Cette étape est la plus importante. L'outil propose, et la personne décide.

Cliquez sur **Vérifier**, en face de `Acte de vente.docx`.

### Lire la copie

Les vraies valeurs sont à gauche et la copie est à droite, ligne en face de ligne.

**Intérêt des étiquettes.** Avec des barres noires, l'IA ne pourrait pas distinguer le vendeur de l'acheteuse. Avec des étiquettes, elle voit qu'une personne vend et qu'une autre achète. Elle suit les faits sans connaître l'identité des personnes.

Quatre fonctions facilitent la lecture :

- **Survol d'une étiquette** : sa vraie valeur est mise en évidence en face.
- **Clic sur une étiquette, dans la liste de droite** : le texte défile jusqu'à elle.
- **Choix de la vue**, en haut : **Vraies valeurs**, **Côte à côte** ou **Copie seule**. Cette dernière montre seulement ce que l'IA lira.
- **Ouvrir l'original** : le fichier d'origine s'ouvre. Le texte de gauche est reconstruit à partir de la copie. Un nom peut donc différer de l'original par ses majuscules.

**Lettre après le numéro.** Le numéro désigne la personne ou la chose. La lettre indique une autre façon de l'écrire. L'acte dit « Hélène MARCHAND-DUGUAY » et le courriel, « Marchand-Duguay ». Les étiquettes sont alors du type `[PROFESSIONNEL_1]` et `[PROFESSIONNEL_1b]`. Il s'agit de la même personne.

### Masquer une information oubliée

Lisez la copie comme le ferait une personne qui ne connaît pas l'affaire. La question à se poser est la suivante : **ce texte permet-il de deviner l'identité des personnes ?**

Les noms ont disparu, mais les professions restent : « infirmière », « technicien en informatique ». L'outil les laisse volontairement, car ce ne sont pas des noms. Dans un petit village, elles pourraient pourtant suffire à identifier quelqu'un.

1. Dans la copie, sélectionnez **infirmière**.
2. Un menu s'ouvre et propose des types d'étiquettes.
3. Cliquez sur **Autre**.

![Le mot « infirmière » est sélectionné, et un menu propose les types d'étiquettes](images/fr/select.png)

Répétez l'opération avec **technicien en informatique**.

Il existe une seconde méthode. À droite, sous **Masquer une information**, écrivez les mots, choisissez le type, puis cliquez sur **Masquer**. L'outil indique combien de fois ces mots sont encore lisibles. Cette méthode permet aussi de confirmer qu'un nom ne reste nulle part.

Dans les deux cas, les mots sont masqués partout dans la copie.

### Laisser un prix lisible

Dans la partie 5, l'IA devra calculer 2 % du prix. Elle ne peut pas calculer avec une étiquette. Le prix doit donc rester lisible.

1. Repérez le paragraphe « PRIX » de l'acte.
2. Cliquez sur l'étiquette verte du prix.
3. Cliquez sur **Laisser lisible dans la copie**.

![Un clic sur l'étiquette du prix montre sa vraie valeur et le bouton pour la laisser lisible](images/fr/label.png)

Dans la liste de droite, le prix passe sous **Laissées lisibles par vous**. Le bouton **Remasquer** le masque de nouveau.

La même opération est possible avec une date ou un lieu. Vérifiez chaque fois que l'IA a besoin de cette information. Sinon, gardez l'étiquette.

### Annuler une correction

Cliquez sur **Annuler**, ou appuyez sur ⌘Z. Sous Linux et Windows, c'est Ctrl+Z. Chaque clic annule la dernière correction.

Les corrections deviennent définitives à l'approbation de la copie. Vous pouvez consulter les autres écrans pendant une vérification : les corrections sont conservées. Avant d'ouvrir une autre copie ou un autre répertoire, la fenêtre demande une confirmation.

### Démasquer un nom masqué par erreur

Pour cet exercice, approuvez d'abord l'acte, comme l'explique la [partie 4](#partie-4-approuver-une-copie). Ouvrez ensuite le courriel du vendeur.

Le courriel indique que le plan de la maison s'inspire de Frank Lloyd Wright. Cet architecte célèbre n'a aucun lien avec la vente. Masquer son nom ne protège personne.

Le modèle peut l'avoir masqué ou l'avoir laissé lisible. S'il est lisible, masquez-le pour l'exercice : sélectionnez le nom, puis cliquez sur **Personne**.

Cliquez ensuite sur son étiquette. Pour un nom, le menu ne propose pas de le laisser lisible en un clic. Il propose **Masqué par erreur…**.

![Le menu d'un nom propose « Masqué par erreur… » au lieu de « Laisser lisible »](images/fr/mistake.png)

Cliquez sur ce bouton. La fenêtre affiche les mots exacts que l'IA pourra lire, et le nombre de fois où ils paraissent.

![La fenêtre demande de confirmer avant de démasquer Frank Lloyd Wright](images/fr/unmask.png)

- **Garder masqué** ne change rien.
- **Démasquer** rend le nom lisible. Ce choix convient seulement si le nom ne désigne personne à protéger.

L'outil démasque uniquement la forme affichée. Si le même nom est écrit autrement ailleurs, cette autre forme reste masquée.

### Informations toujours masquées

| Type d'information | Action possible |
| --- | --- |
| Un prix, une date, un lieu | La laisser lisible |
| Une personne, un professionnel, une société | La démasquer après confirmation, si elle a été masquée par erreur |
| Une adresse, un code postal, un téléphone, un courriel, une date de naissance, un numéro | Aucune : **Ce type d'information reste toujours masqué.** |

Le mandat en donne deux exemples : une date de naissance et un numéro d'assurance sociale. Leurs étiquettes n'offrent aucun bouton.

Une information masquée avec **Autre** suit la même règle. Pour la rendre lisible, utilisez **Annuler** avant l'approbation.

La [norme d'assainissement](sanitization.md), en anglais, donne la liste complète et les raisons de ces choix.

## Partie 4. Approuver une copie

**But :** confirmer qu'une personne a lu la copie en entier. Seule une copie approuvée peut être soumise à une IA publique.

![Toutes les cases sont cochées et le bouton « Approuver la copie » est vert](images/fr/approve.png)

Sous **Avant d'approuver**, cochez chaque case après avoir fait la vérification demandée.

| Case | Raison |
| --- | --- |
| Commentaires non copiés | Un commentaire Word peut contenir un nom. Il ne va pas dans la copie |
| Passages supprimés non copiés | Word conserve parfois un texte supprimé. Il ne va pas dans la copie |
| Images non copiées | L'outil ne lit pas les images. Le croquis de l'acte porte une adresse |
| Le modèle a aussi vu… | Le modèle a cité des mots que l'outil n'a pas retrouvés dans le texte. Il faut les chercher |
| Démasqué : … | Un nom a été démasqué. L'IA pourra le lire |
| J'ai lu la copie en entier. | L'outil peut manquer une valeur |

Seules les cases utiles au document paraissent. Pour l'acte, il y en a au moins quatre. **Ouvrir l'original** permet de consulter le commentaire, le passage supprimé et le croquis.

Le bouton reste pâle tant qu'une case n'est pas cochée. Cliquez ensuite sur **Approuver la copie**.

**La lecture humaine est la dernière protection.** Aucune vérification automatique ne la remplace.

La copie approuvée passe du dossier `to_review/` au dossier `approved/`. Un message confirme l'approbation et nomme la prochaine copie à vérifier. Approuvez l'acte et le courriel. Laissez le mandat au statut **À vérifier** : il servira dans la partie 7.

## Partie 5. Donner à l'IA

**But :** interroger une IA publique, comme Claude ou ChatGPT, sans lui transmettre de vrais noms.

Cliquez sur **Donner à l'IA**. En haut, sous **Copies à joindre**, cochez la copie de l'acte. Seules les copies approuvées y paraissent.

Écrivez la question à gauche, **avec les vrais noms** :

> Résumez cet acte en trois points pour Mélanie Ouellet : ce qu'elle achète, de qui, et combien font 2 % du prix. Je dois lui répondre avant le 10 janvier 2027.

Le côté droit montre ce que l'IA recevra. Mélanie Ouellet y porte la même étiquette que dans l'acte.

Écrivez toujours la question dans cette fenêtre, jamais directement dans l'IA, qui verrait alors le vrai nom.

### Corriger la question

La date limite est masquée elle aussi. Elle n'identifie personne, et l'IA peut en avoir besoin. Cliquez sur son étiquette, à droite, puis sur **Laisser lisible dans la question**.

![Le menu de la date, dans la question, avec le bouton pour la laisser lisible](images/fr/date.png)

Sous la question, la ligne **Laissé lisible :** conserve la trace de ce choix. Un clic sur la date, dans cette ligne, la masque de nouveau.

L'opération inverse est possible : sélectionnez un mot à droite, puis choisissez son type pour le masquer.

### Vérifier le message, puis le copier

Attendez la phrase verte qui confirme la relecture par le modèle local. Cliquez ensuite sur la ligne qui commence par « Suivi de la consigne ».

![La question masquée à droite, et la consigne donnée à l'IA sur les étiquettes, juste en dessous](images/fr/message.png)

Le message contient trois éléments :

- la question, masquée ;
- une consigne, qui demande à l'IA de recopier les étiquettes sans les modifier ;
- les copies cochées.

Relisez le côté droit une dernière fois. Cliquez sur **Copier le message**, puis collez-le dans l'IA de votre choix, comme Claude ou ChatGPT. Avant ce collage, le texte reste dans le presse-papiers de cet ordinateur : l'outil demande au système de ne pas le proposer aux autres appareils.

### Lorsque le modèle local ne répond pas

L'outil cherche alors seulement les numéros, les prix, les dates et les noms déjà connus du répertoire. Un nouveau nom pourrait lui échapper. Il faut donc relire la question et cocher **J'ai relu : aucun nom ne reste.** pour activer le bouton.

Il est préférable d'ouvrir oMLX ou Ollama, puis de modifier la question pour lancer une nouvelle relecture.

## Partie 6. Restaurer la réponse

**But :** lire la réponse de l'IA avec les vrais noms, sans que l'IA les ait reçus.

Copiez la réponse de l'IA. Dans la fenêtre, cliquez sur **Restaurer**, puis collez-la à gauche.

![La réponse avec les étiquettes à gauche, et avec les vraies valeurs en bordeaux à droite](images/fr/restore.png)

Les vraies valeurs reviennent à droite. Celles qui étaient masquées n'ont jamais été transmises à l'IA.

Pour ces images, le modèle local a tenu le rôle de l'IA. La réponse obtenue sera donc différente.

### Relire la réponse

**L'outil restaure les noms, mais ne corrige pas l'IA.** Vérifiez toujours :

- **les calculs** : 2 % de 345 000 $ font 6 900 $ ;
- **les rôles** : qui vend et qui achète ;
- **les accords** : une étiquette n'indique pas s'il faut écrire « le vendeur » ou « la vendeuse ».

### Corriger une étiquette modifiée par l'IA

Une IA peut modifier une étiquette, ou en inventer une. Pour en faire l'essai, remplacez, dans le texte de gauche, le numéro d'une étiquette par 99, comme `[PERSONNE_99]`. L'image montre aussi `[ADDRESS_1]` : une IA traduit parfois le mot d'une étiquette.

![Deux étiquettes abîmées sont soulignées à droite, et une ligne rouge les nomme en bas](images/fr/altered.png)

À droite, l'étiquette est soulignée. En bas, une ligne la nomme : **Laissé tel quel, inconnu ou déformé**. L'outil ne devine jamais. Trouvez la bonne étiquette dans la copie, puis corrigez-la à gauche.

### Conserver la réponse

- **Copier** place le texte restauré dans le presse-papiers de cet ordinateur.
- **Enregistrer** l'écrit dans `~/Depersonnalisation/Vente/restored/`, puis ouvre ce dossier.

**Ce texte contient les vrais noms. Il ne doit jamais retourner à une IA.** Pour poser une autre question, revenez à **Donner à l'IA**.

## Partie 7. Suivre les changements

**But :** éviter de soumettre à une IA une copie qui ne correspond plus à son original.

Un original peut changer après le masquage. La copie ne lui correspond alors plus.

Pour en faire l'essai :

1. Ouvrez `Courriel du vendeur.txt` dans TextEdit.
2. Modifiez le numéro de téléphone, puis enregistrez le fichier.
3. Revenez à **Documents**, puis cliquez sur **Comparer de nouveau**.

![Cinq lignes et cinq statuts : à vérifier, original modifié, sans copie, concorde, format non lu](images/fr/match.png)

| Statut | Signification | Action |
| --- | --- | --- |
| **À vérifier** | Personne n'a encore approuvé la copie | Cliquer sur **Vérifier** |
| **Original modifié** | L'original a changé depuis le masquage | Cliquer sur **Refaire la copie**, puis la relire |
| **Copie modifiée** | La copie a changé depuis son approbation | Cliquer sur **Refaire la copie**, puis la relire |
| **Sans copie** | Le document n'est pas masqué, ou n'a pas pu l'être | Cliquer sur **Masquer**, ou lire le message |
| **Non suivie** | La copie vient d'une ancienne version de l'outil | Cliquer sur **Refaire la copie** |
| **Original introuvable** | L'original a été déplacé ou supprimé | Le remettre dans le répertoire. L'outil le reconnaît, même renommé |
| **Concorde** | La copie est approuvée et rien n'a changé | La copie peut être donnée à l'IA |
| **Format non lu** | L'outil ne lit pas ce type de fichier | L'enregistrer en Word, en PDF ou en texte |

**Refaire la copie** conserve les mêmes étiquettes. Les mots masqués à la main le restent. Les prix laissés lisibles sont masqués de nouveau : il faut les rendre lisibles une seconde fois, au besoin. L'ancienne copie approuvée reste en place jusqu'à l'approbation de la nouvelle.

Les filtres, au-dessus de la liste, montrent un seul statut à la fois. **Tout** affiche de nouveau la liste entière.

**Méthode de comparaison.** L'outil ne se fie pas à la date du fichier. Il compare une empreinte, c'est-à-dire un code court calculé à partir du contenu. Si une seule lettre change, l'empreinte change aussi.

## Partie 8. Choisir l'emplacement des copies

**But :** ranger les copies approuvées à l'endroit voulu, sans qu'un service les envoie ailleurs automatiquement.

Par défaut, les copies approuvées vont sous `~/Depersonnalisation/`, dans un dossier qui porte le nom du répertoire. Un autre endroit peut être choisi.

Sur l'écran **Documents**, cliquez sur **Changer**, à côté de **Copies dépersonnalisées**. La ligne du même nom, dans la barre de gauche, ouvre la même boîte.

![Un dossier surveillé par Syncthing est refusé, et le bouton pour le choisir est grisé](images/fr/refused.png)

Certains endroits sont refusés. Le cadre devient rouge et en donne la raison.

| Endroit refusé | Raison |
| --- | --- |
| iCloud, OneDrive ou un autre nuage | Les copies quitteraient aussitôt l'ordinateur |
| Un dossier suivi par Syncthing | Les copies iraient sur un autre appareil |
| Un dossier suivi par Git | Un commit pourrait publier les copies |
| Le dossier des originaux | Les copies se mêleraient aux originaux |
| Un dossier de l'outil, pour un autre répertoire | Les copies des deux répertoires se mêleraient |

Pour voir un refus, collez le chemin du dossier de ce projet, que Git suit. Cliquez ensuite sur **Fermer**, sans rien changer.

Lorsque l'endroit choisi est permis :

- l'outil y crée un dossier qui porte le nom du répertoire. Si c'est le nom d'un client, donnez les copies à l'IA une par une, jamais le dossier ;
- là aussi, les copies sont toutes au même niveau, sans les sous-dossiers des originaux ;
- les copies déjà approuvées y sont déplacées ;
- **la table des vraies valeurs ne change jamais de place**.

Le dossier `~/Depersonnalisation/` suit la même règle, car il contient les vraies valeurs. Si un nuage, Syncthing ou Git le surveille, l'outil refuse d'y écrire quoi que ce soit de nouveau.

Les originaux peuvent se trouver dans un nuage. La fenêtre le signale, sans l'interdire.

## Partie 9. Choisir le modèle local

**But :** choisir le modèle qui repère les noms dans les documents. Il fonctionne sur l'ordinateur et n'a aucun lien avec l'IA publique.

Cliquez sur **Modèle local**, en bas à gauche.

![La liste des modèles, avec leur logo, ce qu'ils ont trouvé et leur vitesse](images/fr/model.png)

Le modèle repère les noms, les adresses et les lieux. Les règles trouvent les numéros, les prix et les dates, quel que soit le modèle choisi.

Chaque ligne présente quatre mesures :

- **valeurs trouvées** : ce que le modèle et les règles ont masqué, sur le total à masquer ;
- **noms et lieux** : la mesure la plus importante, car les règles en trouvent très peu ;
- **s par texte** : le temps moyen pour un texte court ;
- **textes lus** : le nombre de textes traités en 100 secondes. Un modèle lent en a lu moins, et son résultat est donc moins probant.

**Qwen4 35B** est recommandé. Il a tout trouvé dans les textes d'essai, et il est le plus rapide. **Ministral 3 14B**, de Mistral, a manqué 8 noms ou lieux sur 63. Chaque nom manqué doit être trouvé par la personne qui vérifie.

Les textes d'essai étaient fictifs et connus d'avance. Un résultat parfait sur ces textes ne garantit pas un résultat parfait sur d'autres documents.

### Ajouter un modèle

1. Téléchargez le modèle dans oMLX ou Ollama.
2. Dans la fenêtre, cliquez sur **Actualiser la liste**.
3. Si le modèle ne paraît pas, fermez oMLX ou Ollama, puis rouvrez-le.

Un nouveau modèle porte la mention « Jamais essayé ici : on ne sait pas ce qu'il manque. » Ses copies demandent une relecture encore plus attentive.

Le choix vaut pour les prochains documents. Les copies déjà faites ne changent pas.

### Particularités d'Ollama

- **Certains modèles d'Ollama fonctionnent sur Internet.** Leur nom finit par `cloud`. La fenêtre ne les montre pas, et l'outil les refuse : ils liraient le document original.
- **Ollama coupe un texte trop long sans le dire.** Les noms de la partie coupée resteraient lisibles. L'outil vérifie donc la longueur avant chaque lecture. Si le texte est trop long, rien n'est écrit et un message l'explique. Augmentez alors la longueur du contexte (« Context length ») dans les réglages d'Ollama.
- **Aucun modèle n'a encore été mesuré avec Ollama.** Les résultats affichés viennent d'oMLX. Relisez les copies avec plus d'attention.

## Partie 10. Langue, aide et version

**But :** changer la langue de la fenêtre et trouver de l'aide.

### Langue

Cliquez sur **English**, en bas à gauche, pour passer à l'anglais. Cliquez sur **Français** pour revenir au français.

- Rien n'est perdu : ni les corrections, ni la question, ni la réponse collée.
- L'outil conserve ce choix pour les prochaines ouvertures.
- La consigne donnée à l'IA suit la langue de la fenêtre.
- Sur un Mac, le menu tout en haut de l'écran change à la prochaine ouverture.

**Les étiquettes restent en français**, même dans la fenêtre anglaise : `[PERSONNE_1]`, `[PRIX_1]`. La détection a été mesurée avec ces étiquettes. Les traduire obligerait à refaire toutes les mesures.

### Aide

Cliquez sur **Aide**, en bas à gauche, ou appuyez sur F1.

![La fiche d'aide, ouverte à la section de l'écran affiché](images/fr/help.png)

La fiche s'ouvre à la section de l'écran affiché. Elle contient aussi les autres sections : **Documents**, **Vérifier une copie**, **Donner à l'IA**, **Restaurer une réponse**, **Modèle local**, **Où vont mes données**, **Étiquettes et couleurs** et **Raccourcis**. Un clic sur un titre ouvre la section. La touche Échap, ou le bouton **Fermer**, ferme la fiche.

### Version

Cliquez sur le numéro de version, à côté de l'aide.

![La fiche de l'application : son numéro de version et ses nouveautés](images/fr/about.png)

La fiche indique la version utilisée et ses nouveautés. Le [CHANGELOG](../CHANGELOG.md), en anglais, donne l'historique complet.

## Partie 11. Utiliser les commandes du Terminal

**But :** dépersonnaliser un document et restaurer une réponse sans ouvrir la fenêtre.

Les mêmes étapes existent sous forme de commandes, qui répondent en anglais. Lancez-les depuis le dossier du projet.

```bash
uv run --env-file .env deid mask ~/Exemples/Vente/"Acte de vente.docx" --folder essai
uv run deid approve document_1 --folder essai
uv run deid restore ~/Depersonnalisation/reponse.md --folder essai
```

- `mask` crée la copie.
- `approve` affiche la copie, puis attend une instruction : `mask`, `reveal`, `show`, `approve` ou `quit`.
- `restore` remet les vraies valeurs dans la réponse de l'IA. Collez d'abord cette réponse dans un fichier, hors du dossier du projet.

Trois différences avec la fenêtre :

- les commandes utilisent le modèle du fichier `.env`, et non celui qui est choisi dans la fenêtre ;
- elles ne masquent pas la question, et n'expliquent pas les étiquettes à l'IA. Le [README](../README.md#the-commands), en anglais, propose une consigne ;
- elles ne démasquent jamais un nom, même masqué par erreur.

**Dossiers créés avec les commandes.** Le nom donné après `--folder` est celui du dossier de l'outil. La fenêtre, elle, garde une seule ligne par répertoire :

- si deux dossiers de l'outil ont le même répertoire d'originaux, elle montre celui qui a le plus de copies. Cette commande ouvre l'autre : `uv run --env-file .env deid window --folder essai` ;
- si les originaux d'un dossier viennent de plusieurs répertoires, elle montre seulement les documents déjà masqués.

Un PDF numérisé doit d'abord passer par l'OCR, comme dans la [partie 2](#le-pdf-numérisé). Donnez ensuite le fichier `.md` à `mask`.

## Autoévaluation

Il est conseillé de répondre à chaque question avant d'afficher la réponse.

<details>
<summary>1. Une copie ne contient plus aucun nom. Est-elle anonymisée ?</summary>

Non. Elle est dépersonnalisée. La table des étiquettes permet de retrouver les vraies valeurs, et le contexte peut encore désigner quelqu'un. La section [Ce que signifie « dépersonnaliser »](#ce-que-signifie--dépersonnaliser-) explique la différence.
</details>

<details>
<summary>2. L'IA doit calculer une taxe sur le prix. Que faut-il faire ?</summary>

Pendant la vérification, cliquer sur l'étiquette du prix, puis sur **Laisser lisible dans la copie**. L'IA ne peut pas calculer avec une étiquette.
</details>

<details>
<summary>3. La réponse restaurée contient une erreur. Peut-elle être collée dans l'IA pour être corrigée ?</summary>

Non. Elle contient les vrais noms. La remarque doit être écrite dans **Donner à l'IA**, qui la masque.
</details>

<details>
<summary>4. Tous les noms sont masqués, mais la copie dit : « la seule infirmière de l'île, 42 ans ». Peut-elle être approuvée ?</summary>

Pas encore. Ensemble, ces mots peuvent désigner une seule personne. L'outil ne le voit pas. Il faut les sélectionner, puis les masquer avec **Autre**.
</details>

<details>
<summary>5. Un document porte le statut « Original modifié ». Sa copie approuvée peut-elle encore être donnée à l'IA ?</summary>

L'outil le permet, mais la copie ne correspond plus à l'original. Il est préférable de cliquer sur **Refaire la copie**, de la relire et de l'approuver de nouveau.
</details>

<details>
<summary>6. Quel fichier ne doit jamais quitter l'ordinateur ?</summary>

`table.json`, qui relie chaque étiquette à sa vraie valeur. Les textes du dossier `restored/` ne doivent jamais être donnés à une IA non plus.
</details>

## Résolution de problèmes

Consultez d'abord l'**Aide**, en bas à gauche de la fenêtre, puis ce tableau.

| Situation | Solution |
| --- | --- |
| Le modèle local ne répond pas | Ouvrir oMLX ou Ollama. Dans **Modèle local**, cliquer sur **Actualiser la liste** |
| Un texte est trop long pour la mémoire du modèle | Augmenter la longueur du contexte dans Ollama, puis recommencer |
| L'outil dit qu'il n'y a pas assez de mémoire libre | Fermer d'autres applications, surtout un autre modèle en marche, ou choisir un modèle plus petit |
| La clé du serveur manque ou a changé | Vérifier le fichier `.env` du projet, puis rouvrir l'outil |
| Un nom est encore lisible dans la copie | Le sélectionner, puis choisir son type |
| La fenêtre refuse de masquer les mots sélectionnés | Une partie est déjà masquée, ou un mot est coupé. Sélectionner seulement le reste, en mots entiers |
| Le bouton **Approuver la copie** reste pâle | Cocher toutes les cases |
| La copie a changé sur le disque | Un autre programme l'a modifiée. La rouvrir, puis la relire |
| Une copie est grisée dans **Donner à l'IA** | Elle a changé depuis son approbation. La refaire |
| Une étiquette est soulignée après la restauration | L'IA l'a modifiée. La corriger dans le texte de gauche |
| Aucune valeur ne revient | Vérifier le répertoire choisi, en haut à gauche |
| Un document reste sans copie, avec un message en bordeaux | Lire le message : il indique le problème du fichier |
| macOS demande l'accès à un dossier | Accepter, si ce dossier a bien été choisi dans la fenêtre. La question peut nommer « python » |
| L'emplacement d'un répertoire de la liste n'est plus connu | Le choisir dans la liste, puis lire la ligne **Originaux** |

## Emplacement des fichiers

Chaque répertoire de la liste a son dossier dans `~/Depersonnalisation/`. Pour l'ouvrir :

- sur un Mac, choisissez, dans le Finder, le menu Aller, puis « Aller au dossier… », et collez `~/Depersonnalisation` ;
- sous Windows, collez `%USERPROFILE%\Depersonnalisation` dans la barre d'adresse de l'Explorateur de fichiers ;
- sous Linux, ouvrez votre dossier personnel, puis `Depersonnalisation`.

| Fichier | Contient de vraies valeurs | Peut être donné à une IA |
| --- | --- | --- |
| `to_review/` | Peut-être : personne ne l'a encore approuvé | Non |
| `approved/` | Seulement celles qui sont restées lisibles | **Oui** |
| `table.json` | Oui, toutes | Jamais |
| `restored/` | Oui | Jamais |

Un registre, `register.jsonl`, garde aussi la trace de chaque approbation.

## Raccourcis clavier

| Touche | Effet |
| --- | --- |
| F1 | Ouvrir l'aide de l'écran affiché |
| ⌘Z sur un Mac, Ctrl+Z sous Linux et Windows | Annuler la dernière correction, pendant la vérification |
| Échap | Fermer un menu ou une fiche |
| Tab, puis Entrée | Aller à une étiquette de la copie, puis ouvrir son menu |

## Fin de l'exercice

Une fois l'exercice terminé, les fichiers d'essai peuvent être supprimés :

1. Dans la fenêtre, vérifiez que `Vente` correspond à `~/Exemples/Vente`.
2. Mettez `~/Exemples` à la Corbeille.
3. Mettez `~/Depersonnalisation/Vente` à la Corbeille. Ce dossier contient les copies et la table de l'exercice. Sans cette table, une réponse ne peut plus être restaurée. `Vente` disparaît alors de la liste.
4. Si vous avez suivi la partie 11, mettez aussi `~/Depersonnalisation/essai` à la Corbeille.

Pour consolider ces acquis, il est conseillé de refaire l'exercice avec un autre acte fictif, sans le tutoriel.
