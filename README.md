# Equilibra 0.1.0

Gestione delle finanze personali per macOS e Windows. Interfaccia italiana, importi in euro. Nessun account, servizio remoto, telemetria, pubblicità o aggiornamento in rete. Dopo l’installazione tutte le funzioni operano localmente. Il programma usa Qt Widgets e SQLite tramite SQLAlchemy. Richiede un solo utente alla volta per archivio.

## Primi passi

1. Crea un conto dalla panoramica. Indica il tipo (ad esempio Contanti, Carta o Conto bancario) e il saldo prima del primo movimento.
2. Registra uscite con ⌘N su Mac o Ctrl+N su Windows. Aggiungi Maiusc per le entrate. Inserisci importi positivi come 12,50 o 12.50, senza separatori delle migliaia. Il saldo iniziale può essere negativo.
3. In Movimenti cerca nella descrizione, imposta filtri e date inclusive, ordina dalle intestazioni. Fai doppio clic per modificare. Dopo un salvataggio la vista si ricarica e i filtri vengono azzerati.
4. Assegna un budget per mese e categoria di uscita. Le uscite del mese solare riducono il residuo, anche sotto zero. Le categorie collegate sono protette da eliminazioni e cambi di tipo incompatibili. I conti con movimenti sono protetti dall’eliminazione.
5. Nei desideri indica manualmente l’accantonamento. Non sposta denaro. Lo stato passa a Raggiunto quando il valore raggiunge o supera l’obiettivo. Le barre mostrano percentuali intere arrotondate per difetto, fino al 100%.
6. Report apre l’intervallo da inizio anno a oggi. Mostra quote di spesa per categoria e mesi con registrazioni nel periodo. La panoramica comprende tutto il mese corrente.

Gli importi sono centesimi interi. Per ogni conto il saldo è il saldo iniziale più tutte le entrate meno tutte le uscite registrate, anche future. Il totale somma i saldi di tutti i conti. La differenza del periodo esclude i saldi iniziali e considera solo le operazioni delle date selezionate. Gli elenchi sono caricati in memoria per semplicità, per archivi personali di dimensioni contenute.

## Privacy e copie

SQLite, backup e CSV **non sono cifrati**. Chi può leggere i file può vedere i dati. Proteggi l’accesso al computer e scegli cartelle locali protette, fuori da servizi di sincronizzazione. Le impostazioni di sistema e un eventuale software di backup possono creare copie autonomamente.

Impostazioni indica il percorso effettivo, determinato da QStandardPaths.AppLocalDataLocation. Percorsi previsti:

- macOS — ~/Library/Application Support/Equilibra/equilibra.sqlite
- Windows — %LOCALAPPDATA%\Equilibra\equilibra.sqlite

L’app conserva la preferenza per la cartella tramite QSettings. File → Crea backup (⌘B o Ctrl+B) propone Backup accanto al database. Scegli un nome nuovo, possibilmente su un secondo supporto. Cambia cartella dalle impostazioni. Non sono previste copie periodiche.

Per recuperare i dati, usa File → Ripristina e seleziona un backup affidabile della stessa revisione. Dopo conferma l’app copia il file in una cartella temporanea locale, verifica integrità, chiavi esterne, versione, schema e dati, salva l’archivio corrente come prima-ripristino-*.sqlite accanto al database e sostituisce il file con os.replace. Per annullare, ripristina la copia precedente. Non aprire il database con altri programmi durante l’operazione. Le copie di sicurezza rimangono finché non le rimuovi.

Esporta CSV salva un nuovo file UTF-8 con BOM, separatore punto e virgola, date ISO e importi con virgola. In Movimenti esporta la selezione filtrata, altrove tutti i movimenti. I campi testuali con prefissi da formula sono preceduti da un apostrofo. Il CSV non contiene tutto l’archivio. L’importazione CSV è esclusa da questa versione.

## Sviluppo

Usa CPython 3.11 a 64 bit con SQLite e un ambiente dedicato. Riferimento macOS Apple Silicon e Windows 11 x64. La prima installazione delle dipendenze richiede accesso a PyPI o una raccolta locale delle wheel. Esegui i comandi nella radice del progetto.

### macOS (Terminale)

~~~sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r dev.txt
python main.py
~~~

### Windows (PowerShell)

~~~powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r dev.txt
.\.venv\Scripts\python.exe main.py
~~~

Nei comandi seguenti su Windows sostituisci python con .\.venv\Scripts\python.exe. Per il solo avvio sono sufficienti le dipendenze di requirements.txt. Le versioni dirette sono fissate. Le dipendenze transitive possono variare.

~~~sh
python -m pytest -q
python main.py --smoke-test
python build.py
~~~

I test usano archivi temporanei. In ambienti senza schermo imposta QT_QPA_PLATFORM=offscreen. Lo smoke test apre le sezioni, verifica la presenza della documentazione ed esce senza usare il database personale. Il test GUI blocca socket.connect di Python. Non è un monitoraggio di tutto il traffico del sistema.

## Creare e distribuire i pacchetti

PyInstaller in modalità onedir mantiene le librerie separate. Costruisci sul sistema e sull’architettura di destinazione. Ogni esecuzione produce una nuova cartella in dist con data e ora. Non includere database o ambienti di sviluppo. Per aggiornare sostituisci solo l’app chiusa dopo un backup. Alembic esegue le migrazioni all’avvio.

- **Mac** — Esegui python build.py con gli strumenti da riga di comando di Xcode installati. Prova Equilibra.app/Contents/MacOS/Equilibra --smoke-test dalla cartella di output. Copia Equilibra.app in Applicazioni. La firma locale ad hoc non identifica lo sviluppatore. Per il rilascio usa un certificato Developer ID Application e configura --codesign-identity in PyInstaller per i componenti e il bundle. Verifica hardened runtime, timestamp e firma con codesign. Crea un archivio ZIP con ditto, invialo con xcrun notarytool submit e credenziali nel portachiavi, attendi l’accettazione, applica xcrun stapler staple alla app e ricrea lo ZIP. Verifica Gatekeeper su un Mac pulito. Per un PKG firmato serve anche Developer ID Installer. [Guida Apple](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution)
- **Windows** — Esegui python build.py localmente. Dalla cartella di output prova .\Equilibra\Equilibra.exe --smoke-test e controlla il codice di uscita. Distribuisci l’intera cartella Equilibra, inclusa _internal. Per un installer puoi impacchettarla con Inno Setup conservando la struttura ed escludendo dai percorsi di rimozione la cartella dei dati. Per la distribuzione firmata usa un certificato di firma codice e [SignTool del Windows SDK](https://learn.microsoft.com/en-us/windows/win32/seccrypto/signtool) con SHA-256 e timestamp RFC 3161 per eseguibile e installer. Verifica firme e avvio su Windows pulito.

Prima del rilascio prova senza rete su ciascuna piattaforma inserimento, modifica, cancellazione, riavvio, esportazione, ripristino, aggiornamento e disinstallazione preservando i dati. La configurazione non crea installer firmati.

## Contribuire

La cartella equilibra/ui contiene finestre, moduli e tabelle. models.py definisce le entità, database.py gestisce connessioni e copie, services.py le regole e i riepiloghi. Per cambiare schema aggiungi una revisione in equilibra/migrations/versions collegata alla precedente senza riscrivere quelle pubblicate. Aggiorna anche la verifica di compatibilità dei backup e testa un archivio dalla versione precedente. Invia modifiche piccole con test pytest, istruzioni per riprodurre eventuali problemi e dati esclusivamente sintetici. Non includere file personali.

## Licenza

Equilibra è distribuito sotto GNU GPL versione 3 (GPL-3.0-only), senza garanzia. Vedi LICENSE. La cartella iniziale non conteneva una licenza. La scelta consente la distribuzione di software libero con i componenti Qt selezionati.

- [Qt for Python](https://doc.qt.io/qtforpython-6/), PySide6 Essentials e Shiboken6 6.10.2 offrono LGPLv3 o GPLv3 tra le opzioni open source. Si usano Qt Core, Gui e Widgets come librerie dinamiche, con l’opzione LGPLv3 dove disponibile. Nessun modulo Qt Charts. Conserva avvisi e testi GPL e LGPL, consenti sostituzione delle librerie e debugging delle modifiche, fornisci istruzioni di ricostruzione e installazione. Vedi gli [obblighi Qt](https://www.qt.io/development/open-source-lgpl-obligations).
- SQLAlchemy, Alembic, Mako e pytest sono MIT. MarkupSafe è BSD-3-Clause. Python e typing_extensions usano licenze PSF. SQLite è di pubblico dominio. Queste condizioni consentono l’uso in un progetto GPLv3 conservando gli avvisi applicabili. pytest serve ai test.
- [PyInstaller](https://pyinstaller.org/en/stable/license.html) usa GPL con eccezione per i programmi impacchettati e alcuni file Apache 2.0. L’eccezione consente di mantenere la licenza del progetto.
- build.py raccoglie testi da legal e dai metadati dei pacchetti. Prima di pubblicare binari verifica l’inventario effettivo inclusi plugin Qt, componenti nativi e avvisi di terze parti. Completa eventuali testi mancanti e distribuisci accanto ai binari il sorgente corrispondente di Equilibra, script e sorgenti esatti delle librerie copyleft incluse, con eventuali modifiche. I soli link ai progetti non bastano.
