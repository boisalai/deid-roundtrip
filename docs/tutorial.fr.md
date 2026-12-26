# Tutoriel : de l'acte à la réponse de l'IA

In English: [tutorial.md](tutorial.md)

Tu vas prendre un petit dossier de vente. Tu vas en faire des copies sans les noms, les relire, les approuver, poser une question à une IA, puis lire sa réponse avec les vrais noms. En chemin, tu essaieras tout ce que la fenêtre sait faire.

> **Des documents fictifs seulement.** L'outil est un prototype. N'y mets jamais un vrai document de client. Ici, tout est inventé.

## Ce que tu vas apprendre

- Pourquoi une étiquette vaut mieux qu'une barre noire.
- Ce que l'outil trouve tout seul, et ce que toi seul peux voir.
- Comment corriger une copie, dans les deux sens : masquer plus, ou masquer moins.
- Ce qui peut aller à une IA, et ce qui ne doit jamais y aller.
- Comment savoir si une copie correspond encore à son original.

## Avant de commencer

1. Installe l'outil et fabrique son icône. Le [README](../README.md#install) explique comment.
2. Copie le dossier d'exercice. Dans le Terminal, depuis le dossier du projet :

   ```bash
   cp -R data/practice/fr ~/Exemples
   ```

3. Ouvre **oMLX**. C'est l'app qui fait tourner le modèle sur ton Mac.
4. Ouvre **Dépersonnaliser** avec Spotlight : ⌘ + Espace, puis son nom.

Le dossier `~/Exemples/Vente` contient cinq fichiers. Chacun montre un cas différent.

| Fichier | Ce qu'il va te montrer |
| --- | --- |
| `Acte de vente.docx` | Un fichier Word, avec un commentaire, un passage supprimé et un croquis |
| `Courriel du vendeur.txt` | Les mêmes personnes, nommées autrement |
| `Annexes/Mandat.pdf` | Un PDF qui contient du texte |
| `Annexes/Reçu numérisé.pdf` | Un PDF qui ne contient qu'une image |
| `Annexes/Budget.xlsx` | Un format que l'outil ne lit pas |

## La fenêtre en un coup d'œil

Tout part de la barre de gauche.

| Dans la barre | À quoi ça sert |
| --- | --- |
| La liste, tout en haut | Choisir le répertoire sur lequel tu travailles, ou en ajouter un |
| **Originaux** et **Copies dépersonnalisées** | Voir où sont tes documents, et où vont les copies approuvées. Un clic permet de changer l'endroit |
| **Documents** | Voir chaque original en face de sa copie |
| **Donner à l'IA** | Préparer ta question et les copies à joindre |
| **Restaurer** | Remettre les vraies valeurs dans la réponse |
| **À vérifier** | Ouvrir une copie qui attend ta lecture |
| **Modèle local** | Choisir le modèle qui repère les noms |
| **Français** et **English** | Changer la langue de la fenêtre |
| **Aide** | Ouvrir une aide courte sur l'écran où tu es |
| **Version** | Voir la version et ses nouveautés |

Deux couleurs te guident partout :

- **le bordeaux** : une vraie valeur. Elle reste sur ton Mac.
- **le vert** : une étiquette, ou une copie qui peut sortir.

La fenêtre n'envoie rien sur Internet. C'est toi qui copies et qui colles. Un message sort de ton Mac seulement quand tu le colles dans une IA en ligne. La section **Où vont mes données**, dans l'aide, le rappelle.

## Partie 1. Choisir le dossier

Une ligne de la liste, en haut à gauche, c'est **un répertoire de ton Mac, avec tous ses fichiers**. Elle porte le nom de ce répertoire.

Garde un répertoire par affaire. Tu verras pourquoi [plus bas](#ajouter-un-autre-répertoire).

### La première fois

![La fenêtre à la première ouverture : aucun dossier choisi, et un bouton pour en choisir un](images/fr/start.png)

Clique sur **Choisir un dossier**. Une boîte s'ouvre.

![La boîte de choix ouverte sur le dossier Vente, avec le nombre de fichiers de chaque sorte](images/fr/choose.png)

Tu as plusieurs façons d'arriver au bon endroit :

- **chercher par le nom** : écris `Vente` dans le champ du haut ;
- **coller un chemin** : `~/Exemples/Vente` ;
- **cliquer** dans la liste, ou dans le chemin affiché au-dessus ;
- **prendre un raccourci** à gauche : **Départ**, **Documents**, **Bureau**, **Téléchargements**. Les endroits déjà choisis paraissent sous **Récents** ;
- **Ouvrir le Finder**, si tu préfères la boîte habituelle de macOS.

Lis le cadre gris avant de valider. Il dit combien de fichiers l'outil voit, sous-dossiers compris. Clique ensuite sur **Choisir ce dossier**.

L'outil ne fait que lire tes originaux. Il ne les modifie jamais.

### Ce que montre la barre de gauche

La liste montre maintenant `Vente`. Deux lignes, juste en dessous, donnent les endroits :

- **Originaux** : `~/Exemples/Vente`. L'outil les lit seulement.
- **Copies dépersonnalisées** : `~/Depersonnalisation/Vente/approved`. Les copies que tu approuves vont là. La [partie 8](#partie-8-choisir-où-vont-les-copies) explique comment choisir un autre endroit.

L'écran **Documents** montre les mêmes endroits. Chacun a un bouton **Changer** et un lien **Ouvrir dans le Finder**.

### Ajouter un autre répertoire

1. Ouvre la liste en haut à gauche.
2. Choisis **Ajouter un dossier…**.
3. Montre le répertoire, puis clique sur **Choisir ce dossier**.

Il entre dans la liste sous son nom. S'il y est déjà, il s'ouvre : tu n'auras jamais de doublon.

Deux répertoires ont le même nom ? La liste ajoute celui qui les contient : `Tremblay/Vente` et `Roy/Vente`.

**Changer**, à côté de **Originaux**, sert à deux choses :

- **tu t'es trompé de répertoire**, et rien n'est encore masqué : le nouveau remplace l'ancien dans la liste ;
- **tu as déplacé ou renommé le répertoire** : montre son nouvel endroit, et tes copies restent liées à leurs originaux.

Dans les autres cas, le nouveau répertoire s'ajoute à la liste, et l'ancien y reste avec ses copies.

**Pourquoi un répertoire par affaire ?** Tous ses documents partagent les mêmes étiquettes. La même personne porte la même étiquette dans l'acte, dans le courriel et dans le mandat. L'IA peut donc faire le lien. Dans un autre répertoire, les numéros recommencent et désignent d'autres personnes.

## Partie 2. Masquer

Clique sur le bouton noir en haut à droite. Il annonce le nombre de documents : **Masquer 4 documents**.

Le modèle les lit un à la fois, sur ton Mac. Tu peux déjà vérifier une copie prête pendant qu'il lit les autres.

![Cinq originaux en face de leurs copies : trois à vérifier, un sans copie, un format non lu](images/fr/documents.png)

Chaque ligne relie un original, à gauche, à sa copie, à droite. Le mot du milieu dit où tu en es.

| Le mot | Ce qu'il veut dire |
| --- | --- |
| **En attente** | Le modèle lira ce document à son tour |
| **Masquage…** | Le modèle le lit maintenant |
| **À vérifier** | La copie est faite, personne ne l'a encore lue |
| **Sans copie** | Il n'y a pas de copie |
| **Format non lu** | L'outil ne sait pas lire ce genre de fichier |

Regarde les noms à droite : `document_1`, `document_2`. La copie ne garde pas le nom du fichier, car il contient souvent le nom d'un client. Tes numéros peuvent être différents de ceux des images.

### Le PDF numérisé

`Reçu numérisé.pdf` reste sans copie. Un message rouge explique pourquoi : « Ce PDF ne contient que des images. Lis-le d'abord avec ocr-pdf. »

Une page numérisée est une photo. Il faut d'abord en tirer le texte : c'est le travail d'un OCR. L'outil [Unlimited-OCR](https://github.com/boisalai/Unlimited-OCR) le fait sur ton Mac :

```bash
cd ~/Exemples/Vente/Annexes
~/Code/Unlimited-OCR/ocr-pdf "Reçu numérisé.pdf" -o "Reçu numérisé.md"
```

Reviens à la fenêtre et clique sur **Comparer de nouveau**. Le nouveau fichier `.md` paraît dans la liste, prêt à être masqué. Compare-le d'abord avec l'image : un mot mal lu par l'OCR reviendra mal écrit à la fin.

Cette étape est facultative. Tu peux suivre le reste du tutoriel sans elle.

### Le classeur Excel

`Budget.xlsx` est marqué **Format non lu**. L'outil lit les fichiers Word (`.docx`), les PDF avec du texte, et les fichiers `.txt` et `.md`. Il montre les autres pour que tu saches qu'ils n'ont pas de copie.

## Partie 3. Vérifier

C'est l'étape la plus importante. L'outil propose, et c'est toi qui décides.

Clique sur **Vérifier** en face de `Acte de vente.docx`.

### Lire

Les vraies valeurs sont à gauche, la copie est à droite, ligne en face de ligne.

**Pourquoi des étiquettes, et pas des barres noires ?** Avec des barres noires, l'IA ne distinguerait pas le vendeur de l'acheteuse. Avec des étiquettes, une personne vend et une autre achète. L'IA suit l'histoire sans savoir qui sont les gens.

Quelques gestes pour lire plus vite :

- **Passe la souris** sur une étiquette : sa vraie valeur s'allume en face.
- **Clique sur une étiquette dans la liste de droite** : le texte défile jusqu'à elle.
- **Change de vue** en haut : **Vraies valeurs**, **Côte à côte** ou **Copie seule**. La dernière montre ce que l'IA lira, sans les vraies valeurs autour.
- **Ouvrir l'original** ouvre le vrai fichier. La feuille de gauche est refaite à partir de la copie : un nom peut y différer par ses majuscules.

**Que veut dire la petite lettre ?** Le chiffre désigne la chose, et la lettre une autre façon de l'écrire. L'acte dit « Hélène MARCHAND-DUGUAY » et le courriel « Marchand-Duguay ». Tu verras donc une étiquette comme `[PROFESSIONNEL_1]` dans l'un, et `[PROFESSIONNEL_1b]` dans l'autre. C'est la même personne.

### Masquer ce qui manque

Lis la copie comme le ferait un inconnu. **Pourrais-tu deviner qui sont ces gens ?**

Les noms ont disparu, mais les métiers sont encore là : « infirmière », « technicien en informatique ». L'outil les laisse exprès, car ce ne sont pas des noms. Dans un petit village, ils pourraient suffire.

1. Dans la copie, sélectionne **infirmière**.
2. Un menu s'ouvre et propose des types.
3. Clique sur **Autre**.

![Le mot « infirmière » est sélectionné, et un menu propose les types d'étiquettes](images/fr/select.png)

Fais la même chose avec **technicien en informatique**.

Il y a une deuxième façon. À droite, sous **Masquer une information**, écris les mots, choisis le type et clique sur **Masquer**. L'outil te dit combien de fois ces mots sont encore lisibles. C'est pratique pour vérifier qu'un nom ne reste nulle part.

Dans les deux cas, l'outil masque les mots partout dans la copie.

### Laisser lisible un prix

Tu demanderas plus loin à l'IA de calculer 2 % du prix. Elle ne peut pas calculer avec une étiquette. Il faut donc lui laisser le prix.

1. Trouve le paragraphe « PRIX » de l'acte.
2. Clique sur l'étiquette verte du prix.
3. Clique sur **Laisser lisible dans la copie**.

![Un clic sur l'étiquette du prix montre sa vraie valeur et le bouton pour la laisser lisible](images/fr/label.png)

La liste de droite range maintenant ce prix sous **Laissées lisibles par toi**. Le bouton **Remasquer** le cache de nouveau.

Tu peux faire de même avec une date ou un lieu. Demande-toi chaque fois si l'IA en a besoin. Sinon, laisse l'étiquette.

### Annuler

Clique sur **Annuler**, ou appuie sur ⌘Z. Chaque fois, ta dernière correction est défaite.

Tes corrections comptent seulement une fois la copie approuvée. Si tu pars avant, la fenêtre te demande si tu veux les abandonner.

### Un nom masqué par erreur

Pour cet essai, approuve d'abord l'acte en suivant la [partie 4](#partie-4-approuver), puis ouvre le courriel du vendeur.

Le courriel dit que le plan de la maison s'inspire de Frank Lloyd Wright. C'est un architecte célèbre. Masquer son nom ne protège personne dans cette affaire.

Le modèle peut l'avoir masqué, ou l'avoir laissé lisible. **S'il est lisible**, masque-le pour t'exercer : sélectionne le nom, puis clique sur **Personne**.

Clique maintenant sur son étiquette. Un nom n'a pas le bouton d'un prix. Il a **Masqué par erreur…**.

![Le menu d'un nom propose « Masqué par erreur… » au lieu de « Laisser lisible »](images/fr/mistake.png)

Clique dessus. La fenêtre te montre les mots exacts que l'IA pourra lire, et combien de fois.

![La fenêtre demande de confirmer avant de démasquer Frank Lloyd Wright](images/fr/unmask.png)

- **Garder masqué** ne change rien.
- **Démasquer** montre le nom. Fais-le seulement s'il ne désigne personne à protéger.

L'outil ne démasque que la forme affichée. Si le même nom est écrit autrement ailleurs, cette autre forme reste masquée.

### Ce qui ne se démasque jamais

| Tu cliques sur | Tu peux |
| --- | --- |
| Un prix, une date, un lieu | Le laisser lisible |
| Une personne, un professionnel, une société | Le démasquer, s'il a été masqué par erreur, après confirmation |
| Une adresse, un code postal, un téléphone, un courriel, une date de naissance, un numéro | Rien : **Ce type d'information reste toujours masqué.** |

Ouvre le mandat pour le voir. Il contient une date de naissance et un numéro d'assurance sociale. Leurs étiquettes n'offrent aucun bouton.

Une correction faite avec **Autre** suit la même règle. Pour la défaire, utilise **Annuler** avant d'approuver.

La liste complète est dans la [norme d'assainissement](sanitization.md), en anglais.

## Partie 4. Approuver

Une copie que personne n'a lue ne peut pas aller à une IA. Approuver, c'est dire : « je l'ai lue ».

![Toutes les cases sont cochées et le bouton « Approuver la copie » est vert](images/fr/approve.png)

Sous **Avant d'approuver**, coche chaque case après avoir fait ce qu'elle dit.

| La case | Pourquoi elle est là |
| --- | --- |
| Commentaires non copiés | Un commentaire Word peut contenir un nom. Il ne va pas dans la copie |
| Passages supprimés non copiés | Word garde parfois un texte supprimé. Il ne va pas dans la copie |
| Images non copiées | L'outil ne lit pas les images. Le croquis de l'acte porte une adresse |
| Le modèle a aussi vu… | Le modèle a cité des mots que l'outil n'a pas retrouvés. Cherche-les |
| Démasqué : … | Tu as démasqué un nom. C'est ta dernière chance d'y penser |
| J'ai lu la copie en entier. | L'outil peut manquer une valeur |

Tu ne verras que les cases utiles au document. Pour l'acte, il y en a au moins quatre. Clique sur **Ouvrir l'original** pour regarder le commentaire, le passage supprimé et le croquis.

Le bouton reste pâle tant qu'une case est vide. Clique ensuite sur **Approuver la copie**.

**Ce n'est pas une formalité.** Ta lecture est la dernière protection.

L'écran suivant te propose la prochaine copie à vérifier. Approuve l'acte et le courriel. Laisse le mandat à vérifier : il servira à la partie 7.

## Partie 5. Donner à l'IA

Clique sur **Donner à l'IA**. En haut, coche la copie de l'acte sous **Copies à joindre**. Seules les copies approuvées y paraissent.

Écris ta question à gauche, **avec les vrais noms** :

> Résume cet acte en trois points pour Mélanie Ouellet : ce qu'elle achète, de qui, et combien font 2 % du prix. Je dois lui répondre avant le 10 janvier 2027.

À droite, tu vois ce que l'IA recevra. Mélanie Ouellet y porte la même étiquette que dans l'acte. Écris toujours ta question ici, jamais directement dans l'IA : elle verrait le vrai nom.

### Corriger la question

La date limite est masquée elle aussi. Elle ne révèle rien, et l'IA peut en avoir besoin. Clique sur son étiquette, à droite, puis sur **Laisser lisible dans la question**.

![Le menu de la date, dans la question, avec le bouton pour la laisser lisible](images/fr/date.png)

Sous la question, une ligne **Laissé lisible :** garde la trace de ton choix. Clique sur la date dans cette ligne pour la remasquer.

L'inverse marche aussi. Sélectionne un mot à droite, choisis son type, et il est masqué.

### Lire le message avant de le copier

Attends la phrase verte : « Question relue par le modèle local. Lis-la aussi avant de la copier. » Clique ensuite sur la ligne qui commence par « Suivi de la consigne ».

![La question masquée à droite, et la consigne donnée à l'IA sur les étiquettes, juste en dessous](images/fr/message.png)

Le message contient trois choses :

- ta question, masquée ;
- une consigne, qui demande à l'IA de recopier les étiquettes sans y toucher ;
- les copies que tu as cochées.

Clique sur **Copier le message**, puis colle-le dans l'IA de ton choix. macOS ne propose pas ce texte à tes autres appareils : il reste dans le presse-papiers de ce Mac.

### Si le modèle local ne répond pas

L'outil cherche quand même les numéros, les prix, les dates et les noms déjà connus du dossier. Mais un nom nouveau lui échapperait. Il te demande donc de relire et de cocher **J'ai relu : aucun nom ne reste.** Le bouton s'active ensuite.

Le mieux reste d'ouvrir oMLX, puis de retoucher ta question pour lancer une nouvelle relecture.

## Partie 6. Restaurer la réponse

Copie la réponse de l'IA. Dans la fenêtre, clique sur **Restaurer** et colle-la à gauche.

![La réponse avec les étiquettes à gauche, et avec les vraies valeurs en bordeaux à droite](images/fr/restore.png)

Les vraies valeurs reviennent à droite. Celles que tu as gardées masquées ne sont jamais allées à l'IA.

Pour ces images, c'est le modèle local qui a joué le rôle de l'IA. Ta réponse sera différente.

### Relire la réponse

**L'outil remet les noms. Il ne corrige pas l'IA.** Vérifie toujours :

- **le calcul** : 2 % de 345 000 $ font 6 900 $ ;
- **les rôles** : qui vend, qui achète ;
- **les accords** : une étiquette ne dit pas s'il faut écrire « le vendeur » ou « la vendeuse ». L'IA peut se tromper.

### Quand l'IA abîme une étiquette

Fais l'essai. Dans le texte de gauche, remplace le numéro d'une étiquette par 99, comme `[PERSONNE_99]`. L'image montre aussi `[ADDRESS_1]` : une IA traduit parfois le mot d'une étiquette.

![Deux étiquettes abîmées sont soulignées à droite, et une ligne rouge les nomme en bas](images/fr/altered.png)

À droite, l'étiquette est soulignée, et une ligne la nomme en bas : **Laissé tel quel, inconnu ou déformé**. L'outil ne devine jamais. Cherche la bonne étiquette dans la copie, puis corrige-la à gauche.

### Garder la réponse

- **Copier** met le texte restauré dans le presse-papiers de ce Mac.
- **Enregistrer** l'écrit dans le dossier `restored/` et ouvre ce dossier.

**Ce texte contient les vrais noms. Il ne retourne jamais à une IA.** Pour poser une autre question, reviens à **Donner à l'IA**.

## Partie 7. Suivre les changements

Un original peut changer après le masquage. La copie ne lui correspond alors plus.

Fais l'essai :

1. Ouvre `Courriel du vendeur.txt` dans TextEdit.
2. Change le numéro de téléphone, puis enregistre.
3. Reviens à **Documents** et clique sur **Comparer de nouveau**.

![Cinq lignes et cinq statuts : à vérifier, original modifié, sans copie, concorde, format non lu](images/fr/match.png)

| Le statut | Ce qu'il veut dire | Quoi faire |
| --- | --- | --- |
| **À vérifier** | Personne n'a encore approuvé la copie | Clique sur **Vérifier** |
| **Original modifié** | L'original a changé depuis le masquage | Clique sur **Refaire la copie**, puis relis |
| **Copie modifiée** | La copie a changé depuis son approbation | Clique sur **Refaire la copie**, puis relis |
| **Sans copie** | Le document n'est pas encore masqué | Clique sur **Masquer** |
| **Non suivie** | La copie vient d'une ancienne version de l'outil | Clique sur **Refaire la copie** pour la suivre |
| **Original introuvable** | L'original a été déplacé ou supprimé | Remets-le dans le dossier. L'outil le reconnaît, même renommé |
| **Concorde** | La copie est approuvée et rien n'a changé | Tu peux la donner à l'IA |
| **Format non lu** | L'outil ne lit pas ce genre de fichier | Enregistre-le en Word ou en PDF |

**Refaire la copie** garde les mêmes étiquettes. Les mots masqués à la main le sont encore. Les prix laissés lisibles sont masqués de nouveau : montre-les encore au besoin. L'ancienne copie approuvée reste à sa place jusqu'à ce que tu approuves la nouvelle.

Au-dessus de la liste, les filtres ne montrent qu'un statut à la fois. Clique sur **Tout** pour revoir la liste entière.

**Comment l'outil sait-il ?** Il ne se fie pas à la date du fichier. Il compare une empreinte : un code court, calculé à partir du contenu. Une seule lettre change, et l'empreinte change aussi.

## Partie 8. Choisir où vont les copies

Par défaut, les copies approuvées vont sous `~/Depersonnalisation/`, dans un dossier qui porte le nom de ton répertoire. Tu peux choisir un autre endroit.

Sur l'écran **Documents**, clique sur **Changer** à côté de **Copies dépersonnalisées**. La ligne du même nom, dans la barre de gauche, ouvre la même boîte.

![Un dossier surveillé par Syncthing est refusé, et le bouton pour le choisir est grisé](images/fr/refused.png)

Certains endroits sont refusés. Le cadre devient rouge et dit pourquoi.

| Refusé | Pourquoi |
| --- | --- |
| iCloud, ou un autre nuage | Les copies partiraient tout de suite ailleurs |
| Un dossier suivi par Syncthing | Elles iraient sur un autre appareil |
| Un dossier suivi par Git | Un commit pourrait les publier |
| Le dossier des originaux | Les copies se mêleraient aux originaux |
| Un dossier de l'outil, pour un autre répertoire | Les copies des deux se mélangeraient |

Pour voir un refus, colle le chemin du dossier de ce projet : Git le suit. Clique ensuite sur **Fermer**, sans rien changer.

Si tu choisis un endroit permis :

- l'outil y crée un dossier qui porte le nom de ton répertoire. Si c'est le nom d'un client, donne les copies à l'IA une par une, jamais le dossier ;
- les copies déjà approuvées y déménagent ;
- **la table des vraies valeurs, elle, ne bouge jamais**.

Tes originaux ont le droit d'être dans un nuage. La fenêtre te le signale seulement.

## Partie 9. Choisir le modèle local

Clique sur **Modèle local**, en bas à gauche.

![La liste des modèles, avec leur logo, ce qu'ils ont trouvé et leur vitesse](images/fr/model.png)

Le modèle repère les noms, les adresses et les lieux. Les règles trouvent les numéros, les prix et les dates, quel que soit ton choix.

Pour lire une ligne :

- **valeurs trouvées** : ce que le modèle et les règles ont masqué, sur tout ce qu'il fallait masquer ;
- **noms et lieux** : la part la plus délicate, car les règles n'y peuvent presque rien ;
- **s par texte** : le temps moyen pour un texte court ;
- **textes lus** : chaque modèle a eu 100 secondes. Un modèle lent en a lu moins, donc son score prouve moins.

**Qwen4 35B** est recommandé. **Ministral 3 14B**, de Mistral, est rapide, mais il a manqué 8 noms ou lieux sur 63. Un nom manqué est un nom que tu dois trouver toi-même.

Ces textes étaient fictifs et connus d'avance. Un score parfait ici ne promet pas un score parfait sur les tiens.

### Ajouter un modèle

1. Télécharge le modèle dans l'app oMLX.
2. Dans la fenêtre, clique sur **Actualiser la liste**.
3. S'il ne paraît pas, ferme oMLX et rouvre-le.

Un nouveau modèle porte la mention « Jamais essayé ici : on ne sait pas ce qu'il manque. » Relis ses copies avec encore plus d'attention.

Ton choix vaut pour les prochains documents. Les copies déjà faites ne changent pas.

## Partie 10. Langue, aide et version

### La langue

Clique sur **English**, en bas à gauche. Toute la fenêtre change de langue. Clique sur **Français** pour revenir.

- Tu ne perds rien : ni tes corrections, ni ta question, ni la réponse collée.
- L'outil se souvient de ton choix.
- La consigne donnée à l'IA suit la langue de la fenêtre.
- Le menu de macOS, tout en haut de l'écran, change à la prochaine ouverture.

**Les étiquettes restent en français**, même dans la fenêtre anglaise : `[PERSONNE_1]`, `[PRIX_1]`. La détection a été mesurée avec ces étiquettes. Les traduire obligerait à tout mesurer de nouveau.

### L'aide

Clique sur **Aide**, en bas à gauche, ou appuie sur F1.

![La fiche d'aide, ouverte à la section de l'écran affiché](images/fr/help.png)

La fiche s'ouvre à la section de l'écran où tu es. Les autres sections sont juste en dessous : **Documents**, **Vérifier une copie**, **Donner à l'IA**, **Restaurer une réponse**, **Modèle local**, **Où vont mes données**, **Étiquettes et couleurs**, **Raccourcis**. Clique sur un titre pour l'ouvrir. Échap, ou **Fermer**, ferme la fiche.

### La version

Clique sur la version, à côté de l'aide.

![La fiche de l'application : son numéro de version et ses nouveautés](images/fr/about.png)

La fiche dit quelle version tu utilises et ce qu'elle apporte. L'histoire complète est dans le [CHANGELOG](../CHANGELOG.md), en anglais.

## Partie 11. Sans la fenêtre

Les mêmes étapes existent dans le Terminal. Les commandes répondent en anglais. Lance-les depuis le dossier du projet.

```bash
uv run --env-file .env deid mask ~/Exemples/Vente/"Acte de vente.docx" --folder essai
uv run deid approve document_1 --folder essai
uv run deid restore ~/Depersonnalisation/reponse.md --folder essai
```

- `mask` fait la copie.
- `approve` te la fait lire. Tape ensuite `mask`, `reveal`, `approve` ou `quit`.
- `restore` remet les vraies valeurs dans un fichier où tu as collé la réponse de l'IA. Garde ce fichier hors du projet.

Trois différences avec la fenêtre :

- les commandes prennent le modèle du fichier `.env`, pas celui que tu as choisi dans la fenêtre ;
- elles ne masquent pas ta question, et tu dois expliquer les étiquettes à l'IA toi-même ;
- elles ne démasquent jamais un nom, même masqué par erreur.

Avec les commandes, c'est toi qui donnes un nom au dossier de l'outil, après `--folder`. La fenêtre garde une seule ligne par répertoire. Si deux dossiers de l'outil ont le même répertoire, elle montre celui qui a le plus de copies. Pour voir l'autre, écris son nom : `uv run --env-file .env deid window --folder essai`. Si les originaux d'un dossier viennent de plusieurs répertoires, la fenêtre montre seulement ceux qui sont déjà masqués.

Pour un PDF numérisé, passe d'abord par l'OCR, comme à la [partie 2](#le-pdf-numérisé).

## Vérifie ce que tu as appris

Essaie de répondre avant d'ouvrir chaque réponse.

<details>
<summary>1. La copie ne contient plus aucun nom. Est-elle anonymisée ?</summary>

Non. Elle est dépersonnalisée. La table des étiquettes permet de revenir en arrière, et le contexte peut encore désigner quelqu'un. La [norme d'assainissement](sanitization.md#de-identified-is-not-anonymized) explique la différence, en anglais.
</details>

<details>
<summary>2. Tu veux que l'IA calcule une taxe sur le prix. Que fais-tu ?</summary>

Pendant la vérification, tu cliques sur l'étiquette du prix, puis sur **Laisser lisible dans la copie**. L'IA ne peut pas calculer avec une étiquette.
</details>

<details>
<summary>3. La réponse restaurée contient une erreur. Peux-tu la recoller dans l'IA pour qu'elle la corrige ?</summary>

Non. Elle contient les vrais noms. Écris ta remarque dans **Donner à l'IA**, qui la masquera.
</details>

<details>
<summary>4. La copie dit : « la seule infirmière de l'île, 42 ans ». Tous les noms sont masqués. Peux-tu l'approuver ?</summary>

Pas tout de suite. Ces mots, mis ensemble, peuvent désigner une seule personne. L'outil ne le voit pas. Sélectionne-les et masque-les avec **Autre**.
</details>

<details>
<summary>5. Un document est marqué « Original modifié ». Sa copie était approuvée. Peux-tu encore la donner ?</summary>

L'outil te laisse faire, mais elle ne dit plus la même chose que l'original. Clique plutôt sur **Refaire la copie**, relis et approuve de nouveau.
</details>

<details>
<summary>6. Quel fichier ne doit jamais quitter ton Mac ?</summary>

`table.json`, qui relie chaque étiquette à sa vraie valeur. Les textes de `restored/` ne vont jamais à une IA non plus.
</details>

## Si quelque chose bloque

Commence par **Aide**, en bas à gauche de la fenêtre. Regarde ensuite ici :

| Ce que tu vois | Quoi faire |
| --- | --- |
| « oMLX ne répond pas » | Ouvre l'app oMLX. Dans **Modèle local**, clique sur **Actualiser la liste** |
| « La clé du serveur manque ou a changé » | Vérifie le fichier `.env` du projet, puis rouvre l'outil |
| Un nom est encore lisible dans la copie | Sélectionne-le et choisis son type |
| « Une partie est déjà masquée » | Ta sélection touche une étiquette. Sélectionne seulement le reste |
| Le bouton **Approuver la copie** reste pâle | Une case n'est pas cochée |
| « La copie a changé sur le disque » | Un autre programme a modifié la copie. Rouvre-la, puis relis |
| Une copie est grisée dans **Donner à l'IA** | Elle a changé depuis son approbation. Refais-la |
| Une étiquette est soulignée après la restauration | L'IA l'a changée. Corrige-la dans le texte de gauche |
| Aucune valeur ne revient | Tu n'es peut-être pas dans le bon répertoire. Change-le en haut à gauche |
| macOS demande l'accès à un dossier | Accepte, si c'est toi qui as choisi ce dossier. La question peut nommer « python » |
| Tu ne sais plus où est un répertoire de la liste | Choisis-le dans la liste, puis lis la ligne **Originaux** en dessous |

## Où sont tes fichiers

Chaque répertoire de la liste a son dossier dans `~/Depersonnalisation/`. Pour y aller, ouvre le Finder, puis le menu Aller, puis « Aller au dossier… », et colle `~/Depersonnalisation`.

| Fichier | Contient des vraies valeurs ? | Peut aller à une IA ? |
| --- | --- | --- |
| `to_review/` | Peut-être : personne ne l'a encore lu | Non |
| `approved/` | Seulement ce qui est resté lisible | **Oui** |
| `table.json` | Oui, toutes | Jamais |
| `restored/` | Oui | Jamais |

Un petit registre, `register.jsonl`, note aussi qui a approuvé chaque copie, et quand.

## Raccourcis

| Touche | Effet |
| --- | --- |
| F1 ou ⌘? | Ouvrir l'aide de l'écran affiché |
| ⌘Z | Annuler la dernière correction, pendant la vérification |
| Échap | Fermer un menu ou une fiche |
| Tab, puis Entrée | Aller à une étiquette de la copie, puis ouvrir son menu |

## Pour finir

- Vérifie d'abord dans la fenêtre que `Vente` correspond à `~/Exemples/Vente`.
- Mets `~/Exemples` à la Corbeille.
- L'outil garde encore ses copies et sa table dans `~/Depersonnalisation/Vente`. Mets aussi ce dossier à la Corbeille : `Vente` quittera la liste. Sans sa table, on ne peut plus restaurer une réponse.
- As-tu essayé la partie 11 ? Mets aussi `~/Depersonnalisation/essai` à la Corbeille.

Tu as maintenant fait le tour. Recommence avec un autre acte fictif, sans le tutoriel. L'endroit où tu hésites est celui à relire.
