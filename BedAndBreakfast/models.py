
# Modulo di modelli Django generato automaticamente a partire dal database.
# È necessario verificare manualmente l'ordine dei modelli, le chiavi primarie,
# le relazioni tra tabelle e le opzioni di gestione delle tabelle.
# I nomi dei campi e delle tabelle rispecchiano quelli presenti nel database.

from django.db import models


# Rappresenta una camera della struttura alberghiera.
class Camera(models.Model):
    # Chiave primaria composta da piano e numero della camera.
    pk = models.CompositePrimaryKey('piano', 'numerocamera')

    # Tipologia della camera (es. singola, doppia, suite).
    tipologia = models.CharField(max_length=15)

    # Numero massimo di ospiti che possono soggiornare nella camera.
    numeromassimoospiti = models.DecimalField(db_column='numeroMassimoOspiti', max_digits=2, decimal_places=0)  # Field name made lowercase.

    # Piano dell'edificio in cui si trova la camera.
    piano = models.DecimalField(max_digits=2, decimal_places=0)

    # Descrizione delle caratteristiche della camera.
    descrizione = models.CharField(max_length=200)

    # Stato attuale della camera.
    stato = models.CharField(max_length=12)

    # Prezzo base per una notte nella camera.
    prezzobasenotte = models.DecimalField(db_column='prezzoBaseNotte', max_digits=8, decimal_places=2)  # Field name made lowercase.

    # Numero identificativo della camera all'interno del piano.
    numerocamera = models.DecimalField(db_column='numeroCamera', max_digits=3, decimal_places=0)  # Field name made lowercase.

    # Indica se la camera è attualmente attiva.
    attivo = models.BooleanField()

    class Meta:
        
        managed = False

        # Nome della tabella corrispondente nel database.
        db_table = 'CAMERA'

        # Impedisce la presenza di camere con la stessa combinazione di piano e numero.
        unique_together = (('piano', 'numerocamera'),)
        


# Rappresenta l'associazione tra una prenotazione e i servizi aggiuntivi inclusi.
class Include(models.Model):
    # Chiave primaria composta dalla prenotazione e dal servizio aggiuntivo.
    pk = models.CompositePrimaryKey('codiceprenotazione', 'nomeservizio')

    # Riferimento al servizio aggiuntivo incluso nella prenotazione.
    # PROTECT impedisce l'eliminazione di un servizio ancora associato a una prenotazione.
    nomeservizio = models.ForeignKey('ServizioAggiuntivo', models.PROTECT, db_column='nomeServizio')  # Field name made lowercase.

    # Riferimento alla prenotazione a cui è associato il servizio.
    # CASCADE elimina l'associazione quando viene eliminata la prenotazione.
    codiceprenotazione = models.ForeignKey('Prenotazione', models.CASCADE, db_column='codicePrenotazione')  # Field name made lowercase.

    class Meta:
        managed = False

        # Nome della tabella corrispondente nel database.
        db_table = 'INCLUDE'

        # Impedisce di associare più volte lo stesso servizio alla stessa prenotazione.
        unique_together = (('codiceprenotazione', 'nomeservizio'),)


# Rappresenta una persona che soggiorna durante una prenotazione.
class Occupante(models.Model):
    # Chiave primaria composta dal codice della prenotazione e dal documento d'identità.
    pk = models.CompositePrimaryKey('codiceprenotazione', 'documentoidentita')

    # Prenotazione a cui appartiene l'occupante.
    # CASCADE elimina l'occupante quando viene eliminata la prenotazione.
    codiceprenotazione = models.ForeignKey('Prenotazione', models.CASCADE, db_column='codicePrenotazione')  # Field name made lowercase.

    # Nome dell'occupante.
    nome = models.CharField(max_length=25)

    # Cognome dell'occupante.
    cognome = models.CharField(max_length=25)

    # Documento d'identità utilizzato per identificare univocamente l'occupante.
    documentoidentita = models.CharField(db_column='documentoIdentita', max_length=9)  # Field name made lowercase.

    class Meta:
        managed = False

        # Nome della tabella corrispondente nel database.
        db_table = 'OCCUPANTE'

        # Impedisce di registrare più volte lo stesso documento per una prenotazione.
        unique_together = (('codiceprenotazione', 'documentoidentita'),)


# Rappresenta un ospite registrato presso la struttura.
class Ospite(models.Model):
    # Nome dell'ospite.
    nome = models.CharField(max_length=25)

    # Cognome dell'ospite.
    cognome = models.CharField(max_length=25)

    # Numero di telefono dell'ospite.
    telefono = models.CharField(max_length=15)

    # Indirizzo e-mail, che deve essere univoco per ogni ospite.
    e_mail = models.CharField(unique=True, max_length=50)

    # Password associata all'account dell'ospite.
    password = models.CharField(max_length=16)

    # Documento d'identità utilizzato come chiave primaria della tabella.
    documentoidentita = models.CharField(db_column='documentoIdentita', primary_key=True, max_length=9)  # Field name made lowercase.

    class Meta:
        managed = False

        # Nome della tabella corrispondente nel database.
        db_table = 'OSPITE'


# Rappresenta il pagamento effettuato per una prenotazione.
class Pagamento(models.Model):
    # Codice identificativo del pagamento generato automaticamente.
    codicepagamento = models.AutoField(db_column='codicePagamento', primary_key=True)

    # Prenotazione a cui si riferisce il pagamento.
    # La relazione OneToOneField stabilisce un'associazione uno a uno.
    # CASCADE elimina il pagamento quando viene eliminata la prenotazione.
    codiceprenotazione = models.OneToOneField('Prenotazione', models.CASCADE, db_column='codicePrenotazione')  # Field name made lowercase.

    # Importo complessivo pagato per la prenotazione.
    importototale = models.DecimalField(db_column='importoTotale', max_digits=8, decimal_places=2)  # Field name made lowercase.

    # Metodo utilizzato per effettuare il pagamento.
    metodo = models.CharField(max_length=20)

    # Data in cui è stato effettuato il pagamento.
    data = models.DateField()

    class Meta:
        managed = False

        # Nome della tabella corrispondente nel database.
        db_table = 'PAGAMENTO'


# Rappresenta un membro del personale della struttura.
class Personale(models.Model):
    # Nome del dipendente.
    nome = models.CharField(max_length=25)

    # Cognome del dipendente.
    cognome = models.CharField(max_length=25)

    # Numero di telefono del dipendente.
    telefono = models.CharField(max_length=15)

    # Indirizzo e-mail, che deve essere univoco per ogni membro del personale.
    e_mail = models.CharField(unique=True, max_length=50)

    # Password associata all'account del dipendente.
    password = models.CharField(max_length=16)

    # Documento d'identità utilizzato come chiave primaria della tabella.
    documentoidentita = models.CharField(db_column='documentoIdentita', primary_key=True, max_length=9)  # Field name made lowercase.

    # Ruolo ricoperto dal dipendente all'interno della struttura.
    ruolo = models.CharField(max_length=25)

    # Indica se il dipendente è attualmente attivo.
    attivo = models.BooleanField()

    class Meta:
        managed = False

        # Nome della tabella corrispondente nel database.
        db_table = 'PERSONALE'


# Rappresenta una prenotazione effettuata da un ospite.
class Prenotazione(models.Model):
    # Codice identificativo della prenotazione generato automaticamente.
    codiceprenotazione = models.AutoField(db_column='codicePrenotazione', primary_key=True)

    # Data prevista di arrivo dell'ospite.
    dataarrivo = models.DateField(db_column='dataArrivo')  # Field name made lowercase.

    # Data prevista di partenza dell'ospite.
    datapartenza = models.DateField(db_column='dataPartenza')  # Field name made lowercase.

    # Numero di ospiti previsti per la prenotazione.
    numeroospiti = models.DecimalField(db_column='numeroOspiti', max_digits=2, decimal_places=0)  # Field name made lowercase.

    # Stato attuale della prenotazione.
    stato = models.CharField(max_length=12)

    # Data in cui è stato effettivamente effettuato il check-in.
    # Può essere NULL se il check-in non è ancora avvenuto.
    datacheckineffettivo = models.DateField(db_column='dataCheckInEffettivo', blank=True, null=True)  # Field name made lowercase.

    # Ospite che ha effettuato la prenotazione.
    # PROTECT impedisce l'eliminazione dell'ospite finché esistono prenotazioni associate.
    documentoidentitaospite = models.ForeignKey(Ospite, models.PROTECT, db_column='documentoIdentitaOspite')  # Field name made lowercase.

    # Piano della camera assegnata alla prenotazione.
    piano = models.DecimalField(max_digits=2, decimal_places=0)

    # Numero della camera assegnata alla prenotazione.
    numerocamera = models.DecimalField(db_column='numeroCamera', max_digits=3, decimal_places=0) # Field name made lowercase.

    # Riferimento alla camera identificata dalla combinazione di piano e numero.
    # from_fields indica i campi locali utilizzati per individuare la camera.
    # to_fields indica i campi corrispondenti nel modello Camera.
    camera = models.ForeignObject(
        Camera,
        on_delete=models.DO_NOTHING,
        from_fields=('piano', 'numerocamera'),
        to_fields=('piano', 'numerocamera'),
    )

    # Stagione tariffaria associata alla prenotazione.
    # PROTECT impedisce l'eliminazione della stagione se utilizzata da una prenotazione.
    # Il campo può essere NULL e non obbligatorio nei moduli.
    datainiziostagione = models.ForeignKey('Stagione', models.PROTECT, db_column='dataInizioStagione', blank=True, null=True)  # Field name made lowercase.

    class Meta:
        managed = False

        # Nome della tabella corrispondente nel database.
        db_table = 'PRENOTAZIONE'


# Rappresenta un intervento di pulizia effettuato in una camera.
class Pulizia(models.Model):
    # Chiave primaria composta da piano, numero della camera e data della pulizia.
    pk = models.CompositePrimaryKey('piano', 'numerocamera', 'data')

    # Piano in cui si trova la camera da pulire.
    piano = models.DecimalField(max_digits=2, decimal_places=0)

    # Numero identificativo della camera da pulire.
    numerocamera = models.DecimalField(db_column='numeroCamera', max_digits=3, decimal_places=0)  # Field name made lowercase.

    # Riferimento alla camera oggetto dell'intervento di pulizia.
    # La camera viene identificata tramite piano e numero.
    camera = models.ForeignObject(
        Camera,
        on_delete=models.DO_NOTHING,
        from_fields=('piano', 'numerocamera'),
        to_fields=('piano', 'numerocamera'),
    )

    # Data in cui è stato effettuato l'intervento di pulizia.
    data = models.DateField()

    # Dipendente che ha effettuato la pulizia.
    # PROTECT impedisce l'eliminazione del dipendente se associato a una pulizia.
    documentoidentitaaddetto = models.ForeignKey(Personale, models.PROTECT, db_column='documentoIdentitaAddetto')  # Field name made lowercase.

    class Meta:
        managed = False
        
        # Nome della tabella corrispondente nel database.
        db_table = 'PULIZIA'

        # Impedisce di registrare più interventi per la stessa camera nella stessa data.
        unique_together = (('piano', 'numerocamera', 'data'),)


# Rappresenta una recensione lasciata dopo una prenotazione.
class Recensione(models.Model):
    # Codice identificativo della recensione generato automaticamente.
    codicerecensione = models.AutoField(db_column='codiceRecensione', primary_key=True)

    # Prenotazione a cui è associata la recensione.
    # La relazione uno a uno permette una sola recensione per prenotazione.
    # CASCADE elimina la recensione quando viene eliminata la prenotazione.
    codiceprenotazione = models.OneToOneField(Prenotazione, models.CASCADE, db_column='codicePrenotazione')  # Field name made lowercase.

    # Valutazione numerica assegnata alla struttura, compresa tra 1 e 5.
    voto = models.DecimalField(max_digits=2, decimal_places=0)

    # Commento testuale facoltativo lasciato dall'ospite.
    commento = models.CharField(max_length=300, blank=True, null=True)

    # Data in cui è stata inserita la recensione.
    data = models.DateField()

    class Meta:
        managed = False

        # Nome della tabella corrispondente nel database.
        db_table = 'RECENSIONE'

        # Vincolo che impone al voto di essere compreso tra 1 e 5.
        constraints = [models.CheckConstraint(condition=models.Q(voto__gte=1, voto__lte=5), name='chk_voto')]


# Rappresenta un servizio aggiuntivo disponibile presso la struttura.
class ServizioAggiuntivo(models.Model):
    # Nome del servizio, utilizzato come chiave primaria.
    nome = models.CharField(primary_key=True, max_length=40)

    # Descrizione delle caratteristiche del servizio.
    descrizione = models.CharField(max_length=200)

    # Costo del servizio aggiuntivo.
    costo = models.DecimalField(max_digits=5, decimal_places=2)

    # Indica se il servizio è attualmente disponibile.
    attivo = models.BooleanField()

    class Meta:
        managed = False
        
        # Nome della tabella corrispondente nel database.
        db_table = 'SERVIZIO_AGGIUNTIVO'


# Rappresenta una stagione tariffaria della struttura.
class Stagione(models.Model):
    # Nome identificativo della stagione (es. alta o bassa stagione).
    nome = models.CharField(max_length=40)

    # Fattore moltiplicativo applicato al prezzo base della camera.
    moltiplicatore = models.DecimalField(max_digits=3, decimal_places=2)

    # Data di inizio della stagione, utilizzata come chiave primaria.
    datainizio = models.DateField(db_column='dataInizio', primary_key=True)  # Field name made lowercase.

    # Data di fine della stagione.
    datafine = models.DateField(db_column='dataFine')  # Field name made lowercase.

    class Meta:
        managed = False
        
        # Nome della tabella corrispondente nel database.
        db_table = 'STAGIONE'
