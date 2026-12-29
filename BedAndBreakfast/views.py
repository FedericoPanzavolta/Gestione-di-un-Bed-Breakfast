import calendar
from datetime import date, timedelta
from decimal import Decimal

from django.contrib import messages
from django.db import transaction
from django.db.models import Avg, Count, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .models import (
    Camera,
    Include,
    Occupante,
    Ospite,
    Pagamento,
    Personale,
    Prenotazione,
    Pulizia,
    Recensione,
    ServizioAggiuntivo,
    Stagione,
)

# ---------------------------------------------------------------------------
# Costanti
# ---------------------------------------------------------------------------

PENALE_RITARDO = Decimal('0.20')


# ---------------------------------------------------------------------------
# Controlli di accesso (basati sulla sessione).
#
# Ciascuna funzione ritorna True se l'accesso è consentito, False altrimenti;
# la view, se ritorna False, deve fare il redirect.
# ---------------------------------------------------------------------------

# Verifica la presenza dell'identificativo dell'ospite nella sessione.
def ospite_loggato(request):
    """True se un ospite ha effettuato il login, False altrimenti"""
    if not request.session.get('ospite_pk'):
        messages.error(request, "Devi effettuare il login come ospite.")
        return False
    return True

# Verifica che il membro del personale sia autenticato, attivo e abilitato al ruolo richiesto.
def personale_autorizzato(request, *ruoli_ammessi):
    """True se il personale collegato ha uno dei ruoli ammessi."""
    pk = request.session.get('personale_pk')
    persona = Personale.objects.filter(pk=pk, attivo=True).first() if pk else None
    if persona is None:
        request.session.pop('personale_pk', None)
        request.session.pop('ruolo_personale', None)
        messages.error(request, "Accesso non autorizzato.")
        return False
    request.session['ruolo_personale'] = persona.ruolo   # aggiorna anche il menù
    if ruoli_ammessi and persona.ruolo not in ruoli_ammessi:
        messages.error(request, "Accesso non autorizzato.")
        return False
    return True

# ---------------------------------------------------------------------------
# Funzioni di utility
# ---------------------------------------------------------------------------


# Aggiorna lo stato delle prenotazioni attive per cui non risulta effettuato il check-in e la partenza è trascorsa.
def chiudi_prenotazioni_scadute():
    """No-show: prenotazioni attive, senza check-in, con data di partenza già passata."""
    Prenotazione.objects.filter(
        stato='attiva',
        datacheckineffettivo__isnull=True,
        datapartenza__lt=timezone.now().date(),
    ).update(stato='no_show')


# Ricava dalla richiesta il mese da utilizzare, predisponendo l'intervallo temporale corrispondente.
def mese_selezionato(request):
    """Legge ?anno=...&mese=... dalla richiesta (default: il mese corrente).

    Restituisce (primo giorno del mese, primo giorno del mese successivo):
    l'intervallo è semiaperto [inizio, fine), come per le prenotazioni.
    Se i parametri non sono validi si usa il mese corrente.
    """
    oggi = timezone.now().date()
    try:
        primo = date(int(request.GET.get('anno', oggi.year)), int(request.GET.get('mese', oggi.month)), 1)
    except (TypeError, ValueError):
        primo = oggi.replace(day=1)
    giorni_del_mese = calendar.monthrange(primo.year, primo.month)[1]
    return primo, primo + timedelta(days=giorni_del_mese)

# Converte il valore ricevuto in una data, gestendo i valori non convertibili.
def parse_data(valore):
    """Da 'YYYY-MM-DD' a date, oppure None se non valida."""
    try:
        return date.fromisoformat(valore)
    except (TypeError, ValueError):
        return None

# Controlla la validità delle date di arrivo e partenza inserite nella richiesta.
def periodo_valido(request, arrivo, partenza):
    if arrivo is None or partenza is None:
        messages.error(request, "Date non valide.")
        return False
    if arrivo < timezone.now().date():
        messages.error(request, "La data di arrivo non può essere nel passato.")
        return False
    if partenza <= arrivo:
        messages.error(request, "La data di partenza deve essere successiva a quella di arrivo.")
        return False
    return True

# Prepara il dettaglio delle voci che compongono l'importo da pagare per una prenotazione.
def riepilogo_pagamento(prenotazione):
    """Calcola il dettaglio dell'importo di una prenotazione (usato da check_out)."""
    camera = Camera.objects.get(piano=prenotazione.piano, numerocamera=prenotazione.numerocamera)
    notti = (prenotazione.datapartenza - prenotazione.dataarrivo).days

    # Check-out in ritardo: ogni giorno oltre la data di partenza è una notte aggiuntiva
    oggi = timezone.now().date()
    notti_extra = max(0, (oggi - prenotazione.datapartenza).days)

    # Ambiguità 1: il moltiplicatore stagionale si applica solo al prezzo
    # base della camera, non ai servizi aggiuntivi.
    stagione = prenotazione.datainiziostagione
    moltiplicatore = stagione.moltiplicatore if stagione else 1
    costo_notte = camera.prezzobasenotte * moltiplicatore

    servizi = list(
        Include.objects.filter(codiceprenotazione=prenotazione).select_related('nomeservizio')
    )
    totale_servizi = sum(i.nomeservizio.costo for i in servizi)

    totale_camera = round(costo_notte * notti, 2)
    totale_extra = round(costo_notte * notti_extra, 2)
    penale = round(totale_extra * PENALE_RITARDO, 2)

    return {
        'camera': camera,
        'notti': notti,
        'stagione': stagione,
        'moltiplicatore': moltiplicatore,
        'costo_notte': round(costo_notte, 2),
        'servizi': servizi,
        'totale_servizi': totale_servizi,
        'totale_camera': totale_camera,
        'notti_extra': notti_extra,
        'totale_extra': totale_extra,
        'percentuale_penale': PENALE_RITARDO * 100,
        'penale': penale,
        'importo_totale': totale_camera + totale_extra + penale + totale_servizi,
    }

# Determina la data effettiva di fine occupazione della camera in base allo stato del soggiorno.
def fine_effettiva(prenotazione, data_pagamento, oggi):
    """Primo giorno (escluso) in cui la camera non è più occupata dal soggiorno.

    Tiene conto del check-out in ritardo: le notti extra addebitate contano come occupate.
    """
    if prenotazione.stato == 'completata' and data_pagamento:
        return max(prenotazione.datapartenza, data_pagamento)
    if prenotazione.datacheckineffettivo is not None:   # ospite ancora in camera
        return max(prenotazione.datapartenza, oggi)
    return prenotazione.datapartenza

# Seleziona le prenotazioni per cui il check-out risulta ancora da registrare dopo la data prevista.
def prenotazioni_ospiti_in_ritardo():
    """Prenotazioni con check-in fatto, partenza prevista già passata e check-out non registrato."""
    return Prenotazione.objects.filter(
        stato='attiva',
        datacheckineffettivo__isnull=False,
        datapartenza__lt=timezone.now().date(),
    )

# ---------------------------------------------------------------------------
# OSPITE — O1-O6
# ---------------------------------------------------------------------------

# Gestisce la registrazione di un nuovo ospite a partire dai dati inviati dal modulo.
def registrazione_ospite(request):
    """O1 - Registra un nuovo ospite nel sistema."""
    if request.method == 'POST':
        documento_identita = request.POST.get('documento_identita')
        nome = request.POST.get('nome')
        cognome = request.POST.get('cognome')
        telefono = request.POST.get('telefono')
        e_mail = request.POST.get('e_mail')
        password = request.POST.get('password')

        # L'unicità della e-mail va controllata su ENTRAMBE le tabelle,
        # perché il vincolo UNIQUE del database copre solo la singola tabella
        # (si veda la discussione sul collasso verso il basso di 'Utente').
        if Ospite.objects.filter(e_mail=e_mail).exists() or Personale.objects.filter(e_mail=e_mail).exists():
            messages.error(request, "L'indirizzo e-mail è già registrato.")
            return render(request, 'ospiti/registrazione.html')

        if Ospite.objects.filter(documentoidentita=documento_identita).exists() or Personale.objects.filter(documentoidentita=documento_identita).exists():
            messages.error(request, "Documento d'identità già registrato.")
            return render(request, 'ospiti/registrazione.html')

        Ospite.objects.create(
            documentoidentita=documento_identita,
            nome=nome,
            cognome=cognome,
            telefono=telefono,
            e_mail=e_mail,
            password=password,
        )
        messages.success(request, "Registrazione completata: ora puoi accedere.")
        return redirect('BedAndBreakfast:login')

    return render(request, 'ospiti/registrazione.html')


# Ricerca le camere che soddisfano i parametri di capienza e periodo indicati dall'ospite.
def verifica_disponibilita(request):
    """O2 - Elenca le camere con capienza sufficiente e libere nel periodo indicato."""
    camere_disponibili = None

    if request.GET.get('data_arrivo') and request.GET.get('data_partenza'):
        data_arrivo = parse_data(request.GET['data_arrivo'])
        data_partenza = parse_data(request.GET['data_partenza'])
        try:
            numero_ospiti = max(1, int(request.GET.get('numero_ospiti', 1)))
        except ValueError:
            numero_ospiti = 1

        if periodo_valido(request, data_arrivo, data_partenza):

            candidate = Camera.objects.filter(numeromassimoospiti__gte=numero_ospiti, attivo=True)

            # Ambiguità 6: una camera è occupata per il periodo se esiste una
            # prenotazione ATTIVA le cui date si sovrappongono a quelle richieste.
            # Le prenotazioni completate riguardano soggiorni passati, quelle
            # cancellate non vincolano la camera: entrambe vengono ignorate qui.
            prenotazioni_sovrapposte = Prenotazione.objects.filter(
                stato='attiva',
                dataarrivo__lt=data_partenza,
                datapartenza__gt=data_arrivo,
            ).values_list('piano', 'numerocamera')
            camere_occupate = set(prenotazioni_sovrapposte)

            # una camera con un ospite in ritardo sul check-out non è prenotabile
            camere_occupate |= set(
                prenotazioni_ospiti_in_ritardo().values_list('piano', 'numerocamera')
            )

            camere_disponibili = [
                c for c in candidate if (c.piano, c.numerocamera) not in camere_occupate
            ]

    return render(request, 'ospiti/verifica_disponibilita.html', {
        'camere': camere_disponibili,
    })


# Gestisce la richiesta di prenotazione della camera selezionata.
def effettua_prenotazione(request, piano, numero_camera):
    """O3 - Crea una prenotazione (con eventuali servizi aggiuntivi) per la camera indicata."""
    if not ospite_loggato(request):
        return redirect('BedAndBreakfast:login')

    camera = get_object_or_404(Camera, piano=piano, numerocamera=numero_camera, attivo=True)

    if request.method == 'POST':
        data_arrivo = parse_data(request.POST.get('data_arrivo'))
        data_partenza = parse_data(request.POST.get('data_partenza'))
        try:
            numero_ospiti = int(request.POST.get('numero_ospiti'))
        except (TypeError, ValueError):
            numero_ospiti = 0
        nomi_servizi = request.POST.getlist('servizi')

        if not periodo_valido(request, data_arrivo, data_partenza) or numero_ospiti < 1:
            if numero_ospiti < 1:
                messages.error(request, "Numero di ospiti non valido.")
            return redirect('BedAndBreakfast:effettua_prenotazione', piano=piano, numero_camera=numero_camera)

        # Ambiguità 8: capienza della camera
        if numero_ospiti > camera.numeromassimoospiti:
            messages.error(request, "Il numero di ospiti supera la capienza della camera.")
            return redirect('BedAndBreakfast:effettua_prenotazione', piano=piano, numero_camera=numero_camera)

        with transaction.atomic():
            # Blocco della camera, le richieste concorrenti vengono messe in coda fino al completamento dell'operazione
            get_object_or_404(
                Camera.objects.select_for_update(),
                piano=piano, numerocamera=numero_camera, attivo=True,
            )

            # Ambiguità 6: nessuna sovrapposizione con prenotazioni attive
            sovrapposta = Prenotazione.objects.filter(
                piano=piano, numerocamera=numero_camera, stato='attiva',
                dataarrivo__lt=data_partenza, datapartenza__gt=data_arrivo,
            ).exists()
            if sovrapposta:
                messages.error(request, "La camera non è più disponibile per queste date.")
                return redirect('BedAndBreakfast:verifica_disponibilita')

            if prenotazioni_ospiti_in_ritardo().filter(
                piano=piano, numerocamera=numero_camera,
            ).exists():
                messages.error(request, "La camera non è al momento prenotabile: è ancora occupata da un ospite che deve effettuare il check-out.")
                return redirect('BedAndBreakfast:verifica_disponibilita')

            # Ambiguità 2/9: la stagione applicabile è quella in cui ricade
            # la data di arrivo (se nessuna la copre, si applica il prezzo base).
            stagione = Stagione.objects.filter(
                datainizio__lte=data_arrivo, datafine__gte=data_arrivo,
            ).first()

            prenotazione = Prenotazione.objects.create(
                dataarrivo=data_arrivo,
                datapartenza=data_partenza,
                numeroospiti=numero_ospiti,
                stato='attiva',
                datacheckineffettivo=None,
                documentoidentitaospite_id=request.session['ospite_pk'],
                piano=piano,
                numerocamera=numero_camera,
                datainiziostagione=stagione if stagione else None,
            )
            for nome_servizio in nomi_servizi:
                Include.objects.create(
                    codiceprenotazione=prenotazione,
                    nomeservizio_id=nome_servizio,
                )

        messages.success(request, "Prenotazione effettuata con successo.")
        return redirect('BedAndBreakfast:le_mie_prenotazioni')

    servizi = ServizioAggiuntivo.objects.filter(attivo=True)
    return render(request, 'ospiti/effettua_prenotazione.html', {
        'camera': camera,
        'servizi': servizi,
    })


# Gestisce la cancellazione di una prenotazione associata all'ospite.
def cancella_prenotazione(request, codice_prenotazione):
    """O4 - Cancella una prenotazione attiva, solo se il check-in non è ancora avvenuto."""
    if not ospite_loggato(request):
        return redirect('BedAndBreakfast:login')

    if request.method != 'POST':
        return redirect('BedAndBreakfast:le_mie_prenotazioni')

    chiudi_prenotazioni_scadute()

    prenotazione = get_object_or_404(
        Prenotazione,
        codiceprenotazione=codice_prenotazione,
        documentoidentitaospite_id=request.session['ospite_pk'],
    )

    # Ambiguità 7: dopo il check-in la prenotazione non è più cancellabile
    if prenotazione.stato != 'attiva' or prenotazione.datacheckineffettivo is not None:
        messages.error(request, "La prenotazione non può più essere cancellata.")
    else:
        prenotazione.stato = 'cancellata'
        prenotazione.save()
        messages.success(request, "Prenotazione cancellata.")

    return redirect('BedAndBreakfast:le_mie_prenotazioni')


# Recupera e mostra le prenotazioni associate all ospite autenticato.
def le_mie_prenotazioni(request):
    """O5 - Elenca le prenotazioni effettuate dall'ospite loggato."""
    if not ospite_loggato(request):
        return redirect('BedAndBreakfast:login')

    chiudi_prenotazioni_scadute()

    prenotazioni = Prenotazione.objects.filter(
        documentoidentitaospite_id=request.session['ospite_pk'],
    ).select_related('recensione', 'pagamento').order_by('-dataarrivo')

    return render(request, 'ospiti/le_mie_prenotazioni.html', {
        'prenotazioni': prenotazioni,
    })


# Gestisce l'inserimento di una recensione relativa a una prenotazione.
def lascia_recensione(request, codice_prenotazione):
    """O6 - Lascia una recensione per un soggiorno completato (al più una per prenotazione)."""
    if not ospite_loggato(request):
        return redirect('BedAndBreakfast:login')

    prenotazione = get_object_or_404(
        Prenotazione.objects.select_related('pagamento'),
        codiceprenotazione=codice_prenotazione,
        documentoidentitaospite_id=request.session['ospite_pk'],
        stato='completata',
    )

    if Recensione.objects.filter(codiceprenotazione=prenotazione).exists():
        messages.error(request, "Hai già lasciato una recensione per questo soggiorno.")
        return redirect('BedAndBreakfast:le_mie_prenotazioni')

    if request.method == 'POST':
        try:
            voto = int(request.POST.get('voto'))
        except (TypeError, ValueError):
            voto = 0
        if not 1 <= voto <= 5:
            messages.error(request, "Il voto deve essere compreso tra 1 e 5.")
            return render(request, 'ospiti/lascia_recensione.html', {'prenotazione': prenotazione})
        
        commento = request.POST.get('commento') or None  # facoltativo

        Recensione.objects.create(
            codiceprenotazione=prenotazione,
            voto=voto,
            commento=commento,
            data=timezone.now().date(),
        )
        messages.success(request, "Recensione inviata, grazie!")
        return redirect('BedAndBreakfast:le_mie_prenotazioni')

    return render(request, 'ospiti/lascia_recensione.html', {'prenotazione': prenotazione})

# Recupera e mostra la recensione associata alla prenotazione indicata.
def vedi_recensione(request, codice_prenotazione):
    """O6 (consultazione) - Mostra all'ospite la recensione che ha lasciato per un proprio soggiorno."""
    if not ospite_loggato(request):
        return redirect('BedAndBreakfast:login')

    recensione = get_object_or_404(
        Recensione.objects.select_related('codiceprenotazione', 'codiceprenotazione__pagamento'),
        codiceprenotazione_id=codice_prenotazione,
        codiceprenotazione__documentoidentitaospite_id=request.session['ospite_pk'],
    )
    return render(request, 'ospiti/vedi_recensione.html', {
        'recensione': recensione,
        'prenotazione': recensione.codiceprenotazione,
    })


# ---------------------------------------------------------------------------
# RECEPTIONIST — R1-R5
# ---------------------------------------------------------------------------

# Gestisce la registrazione del check-in da parte del personale autorizzato.
def check_in(request, codice_prenotazione):
    """R1 - Registra l'arrivo dell'ospite: la camera passa a 'occupata'."""
    if not personale_autorizzato(request, 'receptionist', 'amministratore'):
            return redirect('BedAndBreakfast:login')
    
    prenotazione = get_object_or_404(Prenotazione, codiceprenotazione=codice_prenotazione, stato='attiva')

    if prenotazione.datacheckineffettivo is not None:
        messages.error(request, "Check-in già registrato per questa prenotazione.")
        return redirect('BedAndBreakfast:arrivi_partenze')

    # dalla data di arrivo (inclusa) fino alla data di partenza (esclusa)
    oggi = timezone.now().date()
    if not (prenotazione.dataarrivo <= oggi < prenotazione.datapartenza):
        messages.error(request, "Il check-in è possibile solo dalla data di arrivo e prima della data di partenza.")
        return redirect('BedAndBreakfast:arrivi_partenze')

    # la camera deve essere libera e pulita
    camera = Camera.objects.get(piano=prenotazione.piano, numerocamera=prenotazione.numerocamera)
    if camera.stato != 'disponibile':
        messages.error(request, f"La camera non è disponibile (stato attuale: {camera.stato}).")
        return redirect('BedAndBreakfast:arrivi_partenze')

    if request.method == 'POST':
        occupanti = []
        for nome, cognome, documento in zip(
            request.POST.getlist('occupante_nome'),
            request.POST.getlist('occupante_cognome'),
            request.POST.getlist('occupante_documento'),
        ):
            documento = documento.strip()
            if documento:
                occupanti.append((nome.strip(), cognome.strip(), documento))

        documenti = [d for _, _, d in occupanti]
        if len(set(documenti)) != len(documenti) \
                or prenotazione.documentoidentitaospite_id in documenti \
                or any(len(d) > 9 or not n or not c for n, c, d in occupanti):
            messages.error(request, "Dati degli occupanti non validi (documenti duplicati, troppo lunghi o dati mancanti).")
            return render(request, 'receptionist/check_in.html', {'prenotazione': prenotazione})

        if len(occupanti) + 1 > prenotazione.numeroospiti:
            messages.error(request, f"Troppi occupanti: la prenotazione è per {prenotazione.numeroospiti} ospiti, titolare compreso.")
            return render(request, 'receptionist/check_in.html', {'prenotazione': prenotazione})

        with transaction.atomic():
            prenotazione.datacheckineffettivo = oggi
            prenotazione.save()

            camera.stato = 'occupata'
            camera.save()

            for nome, cognome, documento in occupanti:
                Occupante.objects.create(
                    codiceprenotazione=prenotazione,
                    documentoidentita=documento,
                    nome=nome,
                    cognome=cognome,
                )

        messages.success(request, "Check-in registrato.")
        return redirect('BedAndBreakfast:arrivi_partenze')

    return render(request, 'receptionist/check_in.html', {'prenotazione': prenotazione})

# Gestisce il check-out, il pagamento e l'aggiornamento dello stato della camera.
def check_out(request, codice_prenotazione):
    """R2/R3 - Registra la partenza, genera il pagamento, la camera passa a 'da pulire'."""
    if not personale_autorizzato(request, 'receptionist', 'amministratore'):
        return redirect('BedAndBreakfast:login')

    prenotazione = get_object_or_404(Prenotazione, codiceprenotazione=codice_prenotazione, stato='attiva')

    if prenotazione.datacheckineffettivo is None:
        messages.error(request, "Impossibile effettuare il check-out: check-in non ancora registrato.")
        return redirect('BedAndBreakfast:arrivi_partenze')

    riepilogo = riepilogo_pagamento(prenotazione)

    if request.method == 'POST':
        metodo = request.POST.get('metodo')  # 'contanti' | 'carta' | 'bonifico'
        if metodo not in ('contanti', 'carta', 'bonifico'):
            messages.error(request, "Metodo di pagamento non valido.")
            return render(request, 'receptionist/check_out.html', {'prenotazione': prenotazione, 'riepilogo': riepilogo})

        camera = riepilogo['camera']
        importo_totale = riepilogo['importo_totale']

        with transaction.atomic():
            Pagamento.objects.create(
                codiceprenotazione=prenotazione,
                importototale=importo_totale,
                metodo=metodo,
                data=timezone.now().date(),
            )
            prenotazione.stato = 'completata'
            prenotazione.save()

            camera.stato = 'da pulire'
            camera.save()

        messages.success(request, f"Check-out registrato. Totale addebitato: {importo_totale} €.")
        return redirect('BedAndBreakfast:arrivi_partenze')

    return render(request, 'receptionist/check_out.html', {'prenotazione': prenotazione, 'riepilogo': riepilogo})


# Raccoglie le prenotazioni relative agli arrivi e alle partenze della data selezionata.
def arrivi_partenze(request):
    """R4 - Mostra gli arrivi e le partenze previsti per una data (default: oggi)."""
    if not personale_autorizzato(request, 'receptionist', 'amministratore'):
        return redirect('BedAndBreakfast:login')

    chiudi_prenotazioni_scadute()
    oggi = timezone.now().date()
    data_selezionata = request.GET.get('data') or oggi.isoformat()

    arrivi = Prenotazione.objects.filter(dataarrivo=data_selezionata, stato='attiva')
    partenze = Prenotazione.objects.filter(datapartenza=data_selezionata, stato='attiva')
    in_ritardo = Prenotazione.objects.filter(
        stato='attiva', datacheckineffettivo__isnull=True,
        dataarrivo__lt=oggi, datapartenza__gt=oggi,
    )

    check_out_in_ritardo = prenotazioni_ospiti_in_ritardo()

    return render(request, 'receptionist/arrivi_partenze.html', {
        'arrivi': arrivi,
        'partenze': partenze,
        'in_ritardo': in_ritardo,
        'data': data_selezionata,
        'check_out_in_ritardo': check_out_in_ritardo,
    })


# R5 (receptionist) e P1 (addetto pulizie) condividono la stessa vista:
# entrambi i ruoli possono consultare la lista delle camere da pulire.

# Recupera l'elenco delle camere che risultano in attesa di pulizia.
def lista_camere_da_pulire(request):
    """R5 / P1 - Elenca le camere nello stato 'da pulire'."""
    if not personale_autorizzato(request, 'receptionist', 'addetto_pulizie', 'amministratore'):
        return redirect('BedAndBreakfast:login')

    camere = Camera.objects.filter(stato='da pulire')
    return render(request, 'pulizie/lista_camere_da_pulire.html', {'camere': camere})


# ---------------------------------------------------------------------------
# ADDETTO PULIZIE — P2 (P1 è sopra, condivisa con R5)
# ---------------------------------------------------------------------------

# Registra l'attività di pulizia della camera e ne aggiorna lo stato.
def camera_pulita(request, piano, numero_camera):
    """P2 - Segna una camera come pulita: la camera torna 'disponibile'."""
    if not personale_autorizzato(request, 'addetto_pulizie'):
        return redirect('BedAndBreakfast:login')

    if request.method != 'POST':
        return redirect('BedAndBreakfast:lista_camere_da_pulire')

    camera = get_object_or_404(Camera, piano=piano, numerocamera=numero_camera, stato='da pulire')

    with transaction.atomic():
        # id: (piano, numeroCamera, data) — si assume una sola pulizia al
        # giorno per camera, come motivato nella progettazione concettuale.
        Pulizia.objects.get_or_create(
            piano=piano,
            numerocamera=numero_camera,
            data=timezone.now().date(),
            defaults={'documentoidentitaaddetto_id': request.session['personale_pk']},
        )
        camera.stato = 'disponibile'
        camera.save()

    messages.success(request, "Camera segnata come pulita.")
    return redirect('BedAndBreakfast:lista_camere_da_pulire')


# ---------------------------------------------------------------------------
# AMMINISTRATORE — A1-A9
# ---------------------------------------------------------------------------

# Gestisce l'inserimento di una nuova camera da parte dell'amministratore.
def aggiungi_camera(request):
    """A1.1 - Aggiunge una nuova camera."""
    if not personale_autorizzato(request, 'amministratore'):
        return redirect('BedAndBreakfast:login')

    if request.method == 'POST':
        Camera.objects.create(
            piano=request.POST.get('piano'),
            numerocamera=request.POST.get('numero_camera'),
            tipologia=request.POST.get('tipologia'),
            numeromassimoospiti=request.POST.get('numero_massimo_ospiti'),
            descrizione=request.POST.get('descrizione'),
            stato='disponibile',
            prezzobasenotte=request.POST.get('prezzo_base_notte'),
            attivo=True,
        )
        messages.success(request, "Camera aggiunta.")
        return redirect('BedAndBreakfast:gestione_camere')

    return render(request, 'admin/aggiungi_camera.html')

# Gestisce la disattivazione della camera selezionata.
def elimina_camera(request, piano, numero_camera):
    """A1.2 - Disattiva una camera (soft delete tramite 'attivo')."""
    if not personale_autorizzato(request, 'amministratore'):
        return redirect('BedAndBreakfast:login')

    if request.method != 'POST':
        return redirect('BedAndBreakfast:gestione_camere')

    camera = get_object_or_404(Camera, piano=piano, numerocamera=numero_camera)
    chiudi_prenotazioni_scadute()
    ancora_attive = Prenotazione.objects.filter(
            piano=piano, numerocamera=numero_camera, stato='attiva',).count()
    if ancora_attive:
        messages.error(request, f"Impossibile disattivare: ci sono {ancora_attive} prenotazioni attive su questa camera.")
        return redirect('BedAndBreakfast:gestione_camere')

    camera.attivo = False
    camera.save()
    messages.success(request, "Camera disattivata.")
    return redirect('BedAndBreakfast:gestione_camere')

# Gestisce la riattivazione della camera precedentemente disattivata.
def riattiva_camera(request, piano, numero_camera):
    """A1.2 (inverso) - Riattiva una camera disattivata."""
    if not personale_autorizzato(request, 'amministratore'):
        return redirect('BedAndBreakfast:login')

    if request.method != 'POST':
        return redirect('BedAndBreakfast:gestione_camere')

    camera = get_object_or_404(Camera, piano=piano, numerocamera=numero_camera)
    camera.attivo = True
    camera.save()
    messages.success(request, "Camera riattivata.")
    return redirect('BedAndBreakfast:gestione_camere')

# Gestisce l'aggiornamento dei dati della camera selezionata.
def modifica_camera(request, piano, numero_camera):
    """A1.3 - Modifica i dettagli di una camera."""
    if not personale_autorizzato(request, 'amministratore'):
        return redirect('BedAndBreakfast:login')

    camera = get_object_or_404(Camera, piano=piano, numerocamera=numero_camera)

    if request.method == 'POST':
        camera.tipologia = request.POST.get('tipologia')
        camera.numeromassimoospiti = request.POST.get('numero_massimo_ospiti')
        camera.descrizione = request.POST.get('descrizione')
        camera.prezzobasenotte = request.POST.get('prezzo_base_notte')
        camera.save()
        messages.success(request, "Camera modificata.")
        return redirect('BedAndBreakfast:gestione_camere')

    return render(request, 'admin/modifica_camera.html', {'camera': camera})

# Gestisce l'inserimento di un nuovo membro del personale.
def aggiungi_personale(request):
    """A2.1 - Aggiunge un nuovo membro del personale."""
    if not personale_autorizzato(request, 'amministratore'):
        return redirect('BedAndBreakfast:login')

    if request.method == 'POST':
        e_mail = request.POST.get('e_mail')
        documento_identita = request.POST.get('documento_identita')

        ruolo = request.POST.get('ruolo')
        if ruolo not in ('amministratore', 'receptionist', 'addetto_pulizie'):
            messages.error(request, "Ruolo non valido.")
            return render(request, 'admin/aggiungi_personale.html')

        # stesso controllo incrociato di unicità e-mail usato in O1
        if Ospite.objects.filter(e_mail=e_mail).exists() or Personale.objects.filter(e_mail=e_mail).exists():
            messages.error(request, "L'indirizzo e-mail è già registrato.")
            return render(request, 'admin/aggiungi_personale.html')

        if Personale.objects.filter(documentoidentita=documento_identita).exists() or Ospite.objects.filter(documentoidentita=documento_identita).exists():
            messages.error(request, "Documento d'identità già registrato.")
            return render(request, 'admin/aggiungi_personale.html')

        Personale.objects.create(
            documentoidentita=documento_identita,
            nome=request.POST.get('nome'),
            cognome=request.POST.get('cognome'),
            telefono=request.POST.get('telefono'),
            e_mail=e_mail,
            password=request.POST.get('password'),
            ruolo=request.POST.get('ruolo'),
            attivo=True,
        )
        messages.success(request, "Membro del personale aggiunto.")
        return redirect('BedAndBreakfast:gestione_personale')

    return render(request, 'admin/aggiungi_personale.html')

# Gestisce la disattivazione del membro del personale selezionato.
def elimina_personale(request, documento_identita):
    """A2.2 - Disattiva un membro del personale (soft delete tramite 'attivo')."""
    if not personale_autorizzato(request, 'amministratore'):
        return redirect('BedAndBreakfast:login')

    if request.method != 'POST':
        return redirect('BedAndBreakfast:gestione_personale')

    persona = get_object_or_404(Personale, documentoidentita=documento_identita)
    persona.attivo = False
    persona.save()
    messages.success(request, "Membro del personale disattivato.")
    return redirect('BedAndBreakfast:gestione_personale')

# Gestisce la riattivazione del membro del personale selezionato.
def riattiva_personale(request, documento_identita):
    """A2.2 (inverso) - Riattiva un membro del personale disattivato."""
    if not personale_autorizzato(request, 'amministratore'):
        return redirect('BedAndBreakfast:login')

    if request.method != 'POST':
        return redirect('BedAndBreakfast:gestione_personale')

    persona = get_object_or_404(Personale, documentoidentita=documento_identita)
    persona.attivo = True
    persona.save()
    messages.success(request, "Membro del personale riattivato.")
    return redirect('BedAndBreakfast:gestione_personale')

# Gestisce l’aggiornamento dei dati del membro del personale selezionato.
def modifica_personale(request, documento_identita):
    """A2.3 - Modifica i dati (es. contatti/ruolo) di un membro del personale."""
    if not personale_autorizzato(request, 'amministratore'):
        return redirect('BedAndBreakfast:login')

    persona = get_object_or_404(Personale, documentoidentita=documento_identita)

    if request.method == 'POST':
        ruolo = request.POST.get('ruolo')
        if ruolo not in ('amministratore', 'receptionist', 'addetto_pulizie'):
            messages.error(request, "Ruolo non valido.")
            return render(request, 'admin/modifica_personale.html', {'persona': persona})
        
        persona.telefono = request.POST.get('telefono')
        persona.ruolo = request.POST.get('ruolo')
        persona.save()
        messages.success(request, "Dati aggiornati.")
        return redirect('BedAndBreakfast:gestione_personale')

    return render(request, 'admin/modifica_personale.html', {'persona': persona})

# Gestisce l’inserimento di un nuovo servizio aggiuntivo.
def aggiungi_servizio(request):
    """A3.1 - Aggiunge un nuovo servizio aggiuntivo."""
    if not personale_autorizzato(request, 'amministratore'):
        return redirect('BedAndBreakfast:login')

    if request.method == 'POST':
        ServizioAggiuntivo.objects.create(
            nome=request.POST.get('nome'),
            descrizione=request.POST.get('descrizione'),
            costo=request.POST.get('costo'),
            attivo=True,
        )
        messages.success(request, "Servizio aggiunto.")
        return redirect('BedAndBreakfast:gestione_servizi')

    return render(request, 'admin/aggiungi_servizio.html')

# Gestisce la disattivazione del servizio aggiuntivo selezionato.
def elimina_servizio(request, nome):
    """A3.2 - Disattiva un servizio aggiuntivo (soft delete tramite 'attivo')."""
    if not personale_autorizzato(request, 'amministratore'):
        return redirect('BedAndBreakfast:login')

    if request.method != 'POST':
        return redirect('BedAndBreakfast:gestione_servizi')

    servizio = get_object_or_404(ServizioAggiuntivo, nome=nome)
    servizio.attivo = False
    servizio.save()
    messages.success(request, "Servizio disattivato.")
    return redirect('BedAndBreakfast:gestione_servizi')

# Gestisce la riattivazione del servizio aggiuntivo selezionato.
def riattiva_servizio(request, nome):
    """A3.2 (inverso) - Riattiva un servizio aggiuntivo disattivato."""
    if not personale_autorizzato(request, 'amministratore'):
        return redirect('BedAndBreakfast:login')

    if request.method != 'POST':
        return redirect('BedAndBreakfast:gestione_servizi')

    servizio = get_object_or_404(ServizioAggiuntivo, nome=nome)
    servizio.attivo = True
    servizio.save()
    messages.success(request, "Servizio riattivato.")
    return redirect('BedAndBreakfast:gestione_servizi')

# Gestisce l'aggiornamento dei dati del servizio aggiuntivo selezionato.
def modifica_servizio(request, nome):
    """A3.3 - Modifica descrizione/costo di un servizio aggiuntivo."""
    if not personale_autorizzato(request, 'amministratore'):
        return redirect('BedAndBreakfast:login')

    servizio = get_object_or_404(ServizioAggiuntivo, nome=nome)

    if request.method == 'POST':
        servizio.descrizione = request.POST.get('descrizione')
        servizio.costo = request.POST.get('costo')
        servizio.save()
        messages.success(request, "Servizio modificato.")
        return redirect('BedAndBreakfast:gestione_servizi')

    return render(request, 'admin/modifica_servizio.html', {'servizio': servizio})

# Gestisce l'inserimento di una nuova stagione e dei relativi parametri.
def aggiungi_stagione(request):
    """A4 - Definisce un nuovo periodo stagionale."""
    if not personale_autorizzato(request, 'amministratore'):
        return redirect('BedAndBreakfast:login')

    if request.method == 'POST':
        data_inizio = parse_data(request.POST.get('data_inizio'))
        data_fine = parse_data(request.POST.get('data_fine'))

        if data_inizio is None or data_fine is None or data_fine < data_inizio:
            messages.error(request, "Il periodo indicato non è valido.")
            return render(request, 'admin/aggiungi_stagione.html')

        # Ambiguità 2: le stagioni non possono sovrapporsi
        sovrapposta = Stagione.objects.filter(
            datainizio__lte=data_fine, datafine__gte=data_inizio,
        ).exists()
        if sovrapposta:
            messages.error(request, "Il periodo indicato si sovrappone a una stagione esistente.")
            return render(request, 'admin/aggiungi_stagione.html')

        Stagione.objects.create(
            datainizio=data_inizio,
            datafine=data_fine,
            nome=request.POST.get('nome'),
            moltiplicatore=request.POST.get('moltiplicatore'),
        )
        messages.success(request, "Stagione aggiunta.")
        return redirect('BedAndBreakfast:gestione_stagioni')

    return render(request, 'admin/aggiungi_stagione.html')

# Prepara i dati utilizzati per rappresentare il tasso di occupazione delle camere.
def tasso_occupazione(request):
    """A5 - Tasso di occupazione di ogni camera in un mese."""
    if not personale_autorizzato(request, 'amministratore'):
        return redirect('BedAndBreakfast:login')

    chiudi_prenotazioni_scadute()
    d_inizio, d_fine = mese_selezionato(request)  # d_fine = primo giorno del mese dopo (escluso)
    notti_totali = (d_fine - d_inizio).days
    oggi = timezone.now().date()
    pagamenti = dict(Pagamento.objects.values_list('codiceprenotazione_id', 'data'))

    risultati = []
    # tutte le camere, non solo quelle attive, una camera disattivata compare
    # solo se nel mese ha avuto soggiorni
    for camera in Camera.objects.all():
        candidate = Prenotazione.objects.filter(
            piano=camera.piano, numerocamera=camera.numerocamera,
            stato__in=['attiva', 'completata'],
            dataarrivo__lt=d_fine,
        )

        soggiorni = []
        for p in candidate:
            fine = fine_effettiva(p, pagamenti.get(p.codiceprenotazione), oggi)
            if fine > d_inizio:
                soggiorni.append((p.dataarrivo, fine))

        if not camera.attivo and not soggiorni:
            continue

        # si contano solo le notti che cadono dentro il mese
        notti_occupate = 0
        for arrivo, fine in soggiorni:
            notti_occupate += (min(fine, d_fine) - max(arrivo, d_inizio)).days

        risultati.append({
            'camera': camera,
            'tasso_percentuale': round(notti_occupate / notti_totali * 100, 1),
        })

    return render(request, 'admin/tasso_occupazione.html', {
        'risultati': risultati,
        'anno': d_inizio.year,
        'mese': d_inizio.month,
    })

# Raccoglie i dati relativi al fatturato per il periodo selezionato.
def fatturato_mensile(request):
    """A6 - Fatturato totale di un mese, suddiviso per tipologia di camera."""
    if not personale_autorizzato(request, 'amministratore'):
        return redirect('BedAndBreakfast:login')

    anno = int(request.GET.get('anno', timezone.now().year))
    mese = int(request.GET.get('mese', timezone.now().month))

    pagamenti = Pagamento.objects.filter(
        data__year=anno, data__month=mese,
    ).select_related('codiceprenotazione')

    fatturato_per_tipologia = {}
    for pagamento in pagamenti:
        prenotazione = pagamento.codiceprenotazione
        camera = Camera.objects.get(piano=prenotazione.piano, numerocamera=prenotazione.numerocamera)
        fatturato_per_tipologia[camera.tipologia] = (
            fatturato_per_tipologia.get(camera.tipologia, 0) + pagamento.importototale
        )

    return render(request, 'admin/fatturato_mensile.html', {
        'fatturato': fatturato_per_tipologia,
        'totale': sum(fatturato_per_tipologia.values()),
        'anno': anno,
        'mese': mese,
    })

# Raccoglie i servizi aggiuntivi più richiesti.
def servizi_piu_richiesti(request):
    """A7 - I 3 servizi aggiuntivi più richiesti in un mese.

    Un servizio appartiene al mese in cui ARRIVA l'ospite che lo ha richiesto.
    """
    if not personale_autorizzato(request, 'amministratore'):
        return redirect('BedAndBreakfast:login')

    chiudi_prenotazioni_scadute()
    d_inizio, d_fine = mese_selezionato(request)  # d_fine = primo giorno del mese dopo (escluso)

    risultati = (
        Include.objects
        .filter(
            codiceprenotazione__dataarrivo__gte=d_inizio,
            codiceprenotazione__dataarrivo__lt=d_fine,
            codiceprenotazione__stato__in=['attiva', 'completata'],
        )
        .values('nomeservizio')
        .annotate(richieste=Count('nomeservizio'))
        .order_by('-richieste', 'nomeservizio')[:3]
    )

    return render(request, 'admin/servizi_piu_richiesti.html', {
        'risultati': risultati,
        'anno': d_inizio.year,
        'mese': d_inizio.month,
    })


# Recupera le camere, per ogni tipologia, con la d=media recensioni più alta e quella più bassa.
def recensioni_estreme(request):
    """A8 - Per ogni tipologia di camera, la camera con media recensioni più alta e più bassa."""
    if not personale_autorizzato(request, 'amministratore'):
        return redirect('BedAndBreakfast:login')

    medie_per_camera = (
        Recensione.objects
        .values('codiceprenotazione__piano', 'codiceprenotazione__numerocamera')
        .annotate(media_voto=Avg('voto'), numero_recensioni=Count('codicerecensione'))
    )

    # una sola query su Camera (una ventina di righe), poi lookup in memoria
    tipologia_per_camera = {
        (c.piano, c.numerocamera): c.tipologia for c in Camera.objects.all()
    }

    per_tipologia = {}
    for riga in medie_per_camera:
        chiave = (riga['codiceprenotazione__piano'], riga['codiceprenotazione__numerocamera'])
        per_tipologia.setdefault(tipologia_per_camera[chiave], []).append(riga)

    def ordine(riga): 
        return (riga['codiceprenotazione__piano'], riga['codiceprenotazione__numerocamera'])

    estremi_per_tipologia = {
        tipologia: {
            # a parita' di media vince la camera con piano e numero piu' bassi
            'migliore': min(righe, key=lambda r: (-r['media_voto'], *ordine(r))),
            'peggiore': min(righe, key=lambda r: (r['media_voto'], *ordine(r))),
        }
        for tipologia, righe in sorted(per_tipologia.items())
    }

    return render(request, 'admin/recensioni_estreme.html', {'estremi': estremi_per_tipologia})

# Individua i servizi che rientrano sotto la soglia richiesta.
def servizi_sotto_soglia(request):
    """A9 - Servizi aggiuntivi il cui fatturato in una data stagione non supera una soglia.

    Si controllano TUTTI i servizi (non solo quelli con almeno una richiesta),
    così da individuare anche quelli con fatturato pari a zero nella stagione.
    """
    if not personale_autorizzato(request, 'amministratore'):
        return redirect('BedAndBreakfast:login')

    chiudi_prenotazioni_scadute()
    risultati = None
    data_inizio_stagione = request.GET.get('stagione')  # PK di Stagione = dataInizio
    soglia = request.GET.get('soglia')

    if data_inizio_stagione and soglia:
        soglia = float(soglia)
        risultati = {}
        for servizio in ServizioAggiuntivo.objects.filter(attivo=True):
            totale = Include.objects.filter(
                nomeservizio=servizio,
                codiceprenotazione__datainiziostagione=data_inizio_stagione,
                codiceprenotazione__stato='completata',
            ).aggregate(s=Sum('nomeservizio__costo'))['s'] or 0

            if totale < soglia:
                risultati[servizio.nome] = totale

    return render(request, 'admin/servizi_sotto_soglia.html', {
        'risultati': risultati,
        'stagioni': Stagione.objects.all().order_by('datainizio'),
    })

# !!!!!!!!!!!! Nuova operazione admin, correggere relazione!!!!!!!!!!!!

# Recupera l'elenco delle recensioni da mostrare nella relativa pagina.
def elenco_recensioni(request):
    """Admin - Elenco delle camere con numero e media delle recensioni"""
    if not personale_autorizzato(request, 'amministratore'):
        return redirect('BedAndBreakfast:login')

    # numero e media recensioni per ogni camera che ne ha
    riepilogo_per_camera = {
        (r['codiceprenotazione__piano'], r['codiceprenotazione__numerocamera']): r
        for r in Recensione.objects
        .values('codiceprenotazione__piano', 'codiceprenotazione__numerocamera')
        .annotate(numero=Count('codicerecensione'), media=Avg('voto'))
    }

    camere = list(Camera.objects.all().order_by('piano', 'numerocamera'))
    for camera in camere:
        riga = riepilogo_per_camera.get((camera.piano, camera.numerocamera))
        camera.numero_recensioni = riga['numero'] if riga else 0
        camera.media_recensioni = riga['media'] if riga else None

    return render(request, 'admin/elenco_recensioni.html', {'camere': camere})

# Recupera le recensioni riferite alla camera identificata dai parametri ricevuti.
def recensioni_camera(request, piano, numero_camera):
    """Admin - Tutte le recensioni lasciate per una camera, dalla più recente."""
    if not personale_autorizzato(request, 'amministratore'):
        return redirect('BedAndBreakfast:login')

    camera = get_object_or_404(Camera, piano=piano, numerocamera=numero_camera)
    recensioni = (
        Recensione.objects
        .filter(codiceprenotazione__piano=piano, codiceprenotazione__numerocamera=numero_camera)
        .select_related('codiceprenotazione__documentoidentitaospite')
        .order_by('-data', '-codicerecensione')
    )
    riepilogo = recensioni.aggregate(numero=Count('codicerecensione'), media=Avg('voto'))

    return render(request, 'admin/recensioni_camera.html', {
        'camera': camera,
        'recensioni': recensioni,
        'riepilogo': riepilogo,
    })


# ---------------------------------------------------------------------------
# Views di gestione per l'amministratore
# ---------------------------------------------------------------------------

# Prepara l'elenco delle camere per la pagina di gestione amministrativa.
def gestione_camere(request):
    """Elenco di tutte le camere, con accesso alle azioni di modifica/disattivazione."""
    if not personale_autorizzato(request, 'amministratore'):
        return redirect('BedAndBreakfast:login')

    camere = Camera.objects.all().order_by('piano', 'numerocamera')
    return render(request, 'admin/gestione_camere.html', {'camere': camere})

# Prepara l'elenco dei membri del personale per la pagina di gestione amministrativa.
def gestione_personale(request):
    """Elenco di tutto il personale, con accesso alle azioni di modifica/disattivazione."""
    if not personale_autorizzato(request, 'amministratore'):
        return redirect('BedAndBreakfast:login')

    personale = Personale.objects.all().order_by('cognome', 'nome')
    return render(request, 'admin/gestione_personale.html', {'personale': personale})

# Prepara l'elenco dei servizi aggiuntivi per la pagina di gestione amministrativa.
def gestione_servizi(request):
    """Elenco di tutti i servizi aggiuntivi, con accesso alle azioni di modifica/disattivazione."""
    if not personale_autorizzato(request, 'amministratore'):
        return redirect('BedAndBreakfast:login')

    servizi = ServizioAggiuntivo.objects.all().order_by('nome')
    return render(request, 'admin/gestione_servizi.html', {'servizi': servizi})

# Prepara l'elenco delle stagioni per la pagina di gestione amministrativa.
def gestione_stagioni(request):
    """Elenco delle stagioni definite (nessuna modifica/eliminazione prevista, Ambiguità 9)."""
    if not personale_autorizzato(request, 'amministratore'):
        return redirect('BedAndBreakfast:login')

    stagioni = Stagione.objects.all().order_by('datainizio')
    return render(request, 'admin/gestione_stagioni.html', {'stagioni': stagioni})


# ---------------------------------------------------------------------------
# Login / logout (necessari per popolare la sessione usata sopra)
# ---------------------------------------------------------------------------

# Gestisce l'autenticazione di ospiti e personale e la memorizzazione dei dati nella sessione.
def login_view(request):
    """Login unico per ospiti e personale: prova prima su Ospite, poi su Personale."""
    if request.method == 'POST':
        e_mail = request.POST.get('e_mail')
        password = request.POST.get('password')

        ospite = Ospite.objects.filter(e_mail=e_mail, password=password).first()
        if ospite:
            request.session['ospite_pk'] = ospite.documentoidentita
            return redirect('BedAndBreakfast:le_mie_prenotazioni')

        persona = Personale.objects.filter(e_mail=e_mail, password=password, attivo=True).first()
        if persona:
            request.session['personale_pk'] = persona.documentoidentita
            request.session['ruolo_personale'] = persona.ruolo
            return redirect('BedAndBreakfast:home')

        messages.error(request, "Credenziali non valide.")

    return render(request, 'login.html')

# Termina la sessione corrente e reindirizza alla pagina iniziale.
def logout_view(request):
    request.session.flush()
    return redirect('BedAndBreakfast:home')