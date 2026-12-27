-- *********************************************
-- * Dati minimi di test — Gestione di un Bed & Breakfast
-- *
-- * Da eseguire su Workbench DOPO aver creato lo schema con seed.sql.
-- * Svuota tutte le tabelle (rispettando le chiavi esterne) e inserisce
-- * una situazione di test pensata per coprire i casi principali:
-- *
-- *  - personale con i tre ruoli (receptionist, addetto pulizie, amministratore)
-- *  - ospiti, camere di tipologie diverse, servizi aggiuntivi, due stagioni
-- *  - prenotazioni in tutti gli stati rilevanti:
-- *      * attiva, senza check-in          -> per testare disponibilità/check-in/cancellazione
-- *      * attiva, con check-in già fatto  -> per testare il check-out
-- *      * completata, con pagamento e recensione (x2, voti diversi)   -> per testare statistiche e recensioni
-- *      * cancellata                      -> verifica che non blocchi la disponibilità della camera nello stesso periodo (Ambiguità 6)
-- *  - una camera 'occupata' e due 'da pulire' -> per testare le pulizie
-- *
-- *********************************************

USE bedandbreakfast;

-- --------------------------------------------
-- Svuotamento (disabilito temporaneamente i controlli sulle FK
-- per poter usare TRUNCATE, che resetta anche gli AUTO_INCREMENT)
-- --------------------------------------------

SET @oggi = CURRENT_DATE;
SET FOREIGN_KEY_CHECKS = 0;

TRUNCATE TABLE INCLUDE;
TRUNCATE TABLE OCCUPANTE;
TRUNCATE TABLE PULIZIA;
TRUNCATE TABLE PAGAMENTO;
TRUNCATE TABLE RECENSIONE;
TRUNCATE TABLE PRENOTAZIONE;
TRUNCATE TABLE OSPITE;
TRUNCATE TABLE PERSONALE;
TRUNCATE TABLE CAMERA;
TRUNCATE TABLE STAGIONE;
TRUNCATE TABLE SERVIZIO_AGGIUNTIVO;

SET FOREIGN_KEY_CHECKS = 1;

-- Personale (l'ultimo è disattivato)
INSERT INTO PERSONALE (documentoIdentita, nome, cognome, telefono, e_mail, password, ruolo, attivo) VALUES
('PRS000001', 'Giulia', 'Bianchi', '3331112222', 'giulia.reception@locanda.it', 'test1234', 'receptionist', TRUE),
('PRS000002', 'Marco', 'Verdi', '3332223333', 'marco.pulizie@locanda.it', 'test1234', 'addetto_pulizie', TRUE),
('PRS000003', 'Anna', 'Rossi', '3333334444', 'anna.admin@locanda.it', 'test1234', 'amministratore', TRUE),
('PRS000004', 'Elena', 'Gallo', '3334445555', 'elena.reception@locanda.it', 'test1234', 'receptionist', TRUE),
('PRS000005', 'Chiara', 'Fontana', '3335556666', 'chiara.pulizie@locanda.it', 'test1234', 'addetto_pulizie', TRUE),
('PRS000006', 'Davide', 'Moretti', '3336667777', 'davide.reception@locanda.it', 'test1234', 'receptionist', FALSE);
 
-- Ospiti
INSERT INTO OSPITE (documentoIdentita, nome, cognome, telefono, e_mail, password) VALUES
('OSP000001', 'Luca', 'Ferrari', '3209876543', 'luca.ferrari@example.com', 'ospite123'),
('OSP000002', 'Sara', 'Colombo', '3401234567', 'sara.colombo@example.com', 'ospite123'),
('OSP000003', 'Paolo', 'Russo', '3457654321', 'paolo.russo@example.com', 'ospite123'),
('OSP000004', 'Giorgia', 'Esposito', '3331239876', 'giorgia.esposito@example.com', 'ospite123'),
('OSP000005', 'Matteo', 'Romano', '3342345678', 'matteo.romano@example.com', 'ospite123'),
('OSP000006', 'Francesca', 'Gallo', '3283456789', 'francesca.gallo@example.com', 'ospite123'),
('OSP000007', 'Andrea', 'Conti', '3394567890', 'andrea.conti@example.com', 'ospite123'),
('OSP000008', 'Martina', 'De Luca', '3475678901', 'martina.deluca@example.com', 'ospite123');
 
-- Camere (la 304 è disattivata)
INSERT INTO CAMERA (piano, numeroCamera, tipologia, numeroMassimoOspiti, descrizione, stato, prezzoBaseNotte, attivo) VALUES
(1, 101, 'singola', 1, 'Camera singola luminosa con vista giardino.', 'disponibile', 60.00, TRUE),
(1, 102, 'doppia', 2, 'Camera doppia con bagno privato.', 'occupata', 90.00, TRUE),
(1, 103, 'doppia', 2, 'Camera doppia con vista sul cortile interno.', 'disponibile', 90.00, TRUE),
(2, 201, 'matrimoniale', 2, 'Camera matrimoniale con balcone.', 'disponibile', 100.00, TRUE),
(2, 202, 'suite', 4, 'Suite con angolo salotto.', 'occupata', 160.00, TRUE),
(2, 203, 'matrimoniale', 2, 'Camera matrimoniale con bagno con vasca.', 'occupata', 105.00, TRUE),
(3, 301, 'doppia', 2, 'Camera doppia mansardata.', 'da pulire', 85.00, TRUE),
(3, 302, 'singola', 1, 'Camera singola mansardata.', 'occupata', 62.00, TRUE),
(3, 303, 'suite', 4, 'Suite panoramica con terrazza.', 'da pulire', 190.00, TRUE),
(3, 304, 'doppia', 2, 'Camera doppia (in ristrutturazione).', 'disponibile', 88.00, FALSE);
 
-- Servizi aggiuntivi (l'ultimo è disattivato)
INSERT INTO SERVIZIO_AGGIUNTIVO (nome, descrizione, costo, attivo) VALUES
('Colazione', 'Colazione continentale in sala.', 10.00, TRUE),
('Transfer aeroporto', 'Transfer da/per l''aeroporto.', 25.00, TRUE),
('Noleggio biciclette', 'Noleggio bici giornaliero.', 8.00, TRUE),
('Late check-out', 'Check-out posticipato alle 14:00.', 15.00, TRUE),
('Parcheggio', 'Posto auto privato nel cortile.', 6.00, TRUE),
('Cena tipica', 'Cena con prodotti locali (servizio sospeso).', 28.00, FALSE);
 
-- Stagioni (relative a oggi)
INSERT INTO STAGIONE (nome, moltiplicatore, dataInizio, dataFine) VALUES
('Alta stagione', 1.40, @oggi - INTERVAL 150 DAY, @oggi - INTERVAL 46 DAY),
('Media stagione', 1.10, @oggi - INTERVAL 45 DAY, @oggi + INTERVAL 20 DAY),
('Bassa stagione', 0.85, @oggi + INTERVAL 21 DAY, @oggi + INTERVAL 120 DAY);
 
-- Prenotazioni (dataInizioStagione = stagione che contiene la data di arrivo)
INSERT INTO PRENOTAZIONE (codicePrenotazione, dataArrivo, dataPartenza, numeroOspiti, stato, dataCheckInEffettivo, documentoIdentitaOspite, piano, numeroCamera, dataInizioStagione) VALUES
(1, @oggi - INTERVAL 90 DAY, @oggi - INTERVAL 87 DAY, 1, 'completata', @oggi - INTERVAL 90 DAY, 'OSP000001', 1, 101, @oggi - INTERVAL 150 DAY),  -- 1: camera 101, completata con recensione
(2, @oggi - INTERVAL 85 DAY, @oggi - INTERVAL 82 DAY, 2, 'completata', @oggi - INTERVAL 85 DAY, 'OSP000002', 2, 201, @oggi - INTERVAL 150 DAY),  -- 2: camera 201, completata
(3, @oggi - INTERVAL 70 DAY, @oggi - INTERVAL 66 DAY, 3, 'completata', @oggi - INTERVAL 70 DAY, 'OSP000003', 2, 202, @oggi - INTERVAL 150 DAY),  -- 3: camera 202, completata con occupanti
(4, @oggi - INTERVAL 60 DAY, @oggi - INTERVAL 58 DAY, 2, 'completata', @oggi - INTERVAL 60 DAY, 'OSP000004', 1, 102, @oggi - INTERVAL 150 DAY),  -- 4: camera 102, completata
(5, @oggi - INTERVAL 50 DAY, @oggi - INTERVAL 46 DAY, 4, 'completata', @oggi - INTERVAL 50 DAY, 'OSP000005', 3, 303, @oggi - INTERVAL 150 DAY),  -- 5: camera 303, completata, alta stagione
(6, @oggi - INTERVAL 40 DAY, @oggi - INTERVAL 37 DAY, 2, 'completata', @oggi - INTERVAL 40 DAY, 'OSP000006', 3, 301, @oggi - INTERVAL 45 DAY),  -- 6: camera 301, completata, voto basso
(7, @oggi - INTERVAL 33 DAY, @oggi - INTERVAL 30 DAY, 2, 'completata', @oggi - INTERVAL 33 DAY, 'OSP000007', 2, 203, @oggi - INTERVAL 45 DAY),  -- 7: camera 203, completata
(8, @oggi - INTERVAL 30 DAY, @oggi - INTERVAL 28 DAY, 2, 'cancellata', NULL, 'OSP000003', 2, 201, @oggi - INTERVAL 45 DAY),  -- 8: camera 201, cancellata
(9, @oggi - INTERVAL 25 DAY, @oggi - INTERVAL 23 DAY, 1, 'completata', @oggi - INTERVAL 25 DAY, 'OSP000008', 1, 103, @oggi - INTERVAL 45 DAY),  -- 9: camera 103, completata senza recensione
(10, @oggi - INTERVAL 20 DAY, @oggi - INTERVAL 18 DAY, 1, 'completata', @oggi - INTERVAL 20 DAY, 'OSP000002', 1, 101, @oggi - INTERVAL 45 DAY),  -- 10: camera 101, completata
(11, @oggi - INTERVAL 15 DAY, @oggi - INTERVAL 12 DAY, 1, 'completata', @oggi - INTERVAL 15 DAY, 'OSP000003', 3, 302, @oggi - INTERVAL 45 DAY),  -- 11: camera 302, completata
(12, @oggi - INTERVAL 10 DAY, @oggi - INTERVAL 7 DAY, 2, 'completata', @oggi - INTERVAL 10 DAY, 'OSP000001', 2, 201, @oggi - INTERVAL 45 DAY),  -- 12: camera 201, completata
(13, @oggi - INTERVAL 9 DAY, @oggi - INTERVAL 6 DAY, 2, 'completata', @oggi - INTERVAL 9 DAY, 'OSP000005', 2, 202, @oggi - INTERVAL 45 DAY),  -- 13: camera 202, completata
(14, @oggi - INTERVAL 6 DAY, @oggi - INTERVAL 4 DAY, 2, 'no_show', NULL, 'OSP000007', 2, 201, @oggi - INTERVAL 45 DAY),  -- 14: camera 201, no_show
(15, @oggi - INTERVAL 5 DAY, @oggi - INTERVAL 2 DAY, 1, 'attiva', @oggi - INTERVAL 5 DAY, 'OSP000005', 3, 302, @oggi - INTERVAL 45 DAY),  -- 15: camera 302, CHECK-OUT IN RITARDO (2 notti extra + penale)
(16, @oggi - INTERVAL 4 DAY, @oggi - INTERVAL 1 DAY, 2, 'completata', @oggi - INTERVAL 4 DAY, 'OSP000004', 3, 301, @oggi - INTERVAL 45 DAY),  -- 16: camera 301, check-out di ieri: camera da pulire
(17, @oggi - INTERVAL 3 DAY, @oggi, 2, 'attiva', @oggi - INTERVAL 3 DAY, 'OSP000001', 1, 102, @oggi - INTERVAL 45 DAY),  -- 17: camera 102, partenza di oggi (check-out da fare)
(18, @oggi - INTERVAL 3 DAY, @oggi, 3, 'completata', @oggi - INTERVAL 3 DAY, 'OSP000006', 3, 303, @oggi - INTERVAL 45 DAY),  -- 18: camera 303, check-out di oggi: camera da pulire
(19, @oggi - INTERVAL 2 DAY, @oggi + INTERVAL 2 DAY, 3, 'attiva', @oggi - INTERVAL 2 DAY, 'OSP000007', 2, 202, @oggi - INTERVAL 45 DAY),  -- 19: camera 202, ospiti in camera
(20, @oggi - INTERVAL 1 DAY, @oggi + INTERVAL 2 DAY, 1, 'attiva', NULL, 'OSP000006', 1, 101, @oggi - INTERVAL 45 DAY),  -- 20: camera 101, arrivo in ritardo (check-in non fatto)
(21, @oggi - INTERVAL 1 DAY, @oggi + INTERVAL 3 DAY, 2, 'attiva', @oggi - INTERVAL 1 DAY, 'OSP000008', 2, 203, @oggi - INTERVAL 45 DAY),  -- 21: camera 203, ospiti in camera
(22, @oggi, @oggi + INTERVAL 3 DAY, 2, 'attiva', NULL, 'OSP000002', 1, 103, @oggi - INTERVAL 45 DAY),  -- 22: camera 103, arrivo di oggi (check-in da fare)
(23, @oggi + INTERVAL 2 DAY, @oggi + INTERVAL 4 DAY, 2, 'attiva', NULL, 'OSP000002', 3, 301, @oggi - INTERVAL 45 DAY),  -- 23: camera 301, futura
(24, @oggi + INTERVAL 3 DAY, @oggi + INTERVAL 6 DAY, 2, 'attiva', NULL, 'OSP000003', 1, 102, @oggi - INTERVAL 45 DAY),  -- 24: camera 102, futura
(25, @oggi + INTERVAL 3 DAY, @oggi + INTERVAL 5 DAY, 2, 'cancellata', NULL, 'OSP000005', 1, 103, @oggi - INTERVAL 45 DAY),  -- 25: camera 103, cancellata
(26, @oggi + INTERVAL 4 DAY, @oggi + INTERVAL 6 DAY, 2, 'cancellata', NULL, 'OSP000007', 1, 102, @oggi - INTERVAL 45 DAY),  -- 26: camera 102, cancellata (non blocca la camera)
(27, @oggi + INTERVAL 5 DAY, @oggi + INTERVAL 7 DAY, 2, 'attiva', NULL, 'OSP000005', 2, 201, @oggi - INTERVAL 45 DAY),  -- 27: camera 201, futura
(28, @oggi + INTERVAL 6 DAY, @oggi + INTERVAL 9 DAY, 2, 'attiva', NULL, 'OSP000004', 2, 203, @oggi - INTERVAL 45 DAY),  -- 28: camera 203, futura
(29, @oggi + INTERVAL 8 DAY, @oggi + INTERVAL 12 DAY, 2, 'attiva', NULL, 'OSP000008', 2, 202, @oggi - INTERVAL 45 DAY),  -- 29: camera 202, futura
(30, @oggi + INTERVAL 10 DAY, @oggi + INTERVAL 14 DAY, 4, 'attiva', NULL, 'OSP000007', 3, 303, @oggi - INTERVAL 45 DAY),  -- 30: camera 303, futura
(31, @oggi + INTERVAL 12 DAY, @oggi + INTERVAL 14 DAY, 1, 'attiva', NULL, 'OSP000004', 1, 101, @oggi - INTERVAL 45 DAY),  -- 31: camera 101, futura
(32, @oggi + INTERVAL 30 DAY, @oggi + INTERVAL 33 DAY, 1, 'attiva', NULL, 'OSP000001', 3, 302, @oggi + INTERVAL 21 DAY),  -- 32: camera 302, futura, bassa stagione
(33, @oggi + INTERVAL 150 DAY, @oggi + INTERVAL 153 DAY, 3, 'attiva', NULL, 'OSP000006', 2, 202, NULL);  -- 33: camera 202, futura FUORI STAGIONE
 
-- Servizi richiesti
INSERT INTO INCLUDE (nomeServizio, codicePrenotazione) VALUES
('Colazione', 1),
('Colazione', 3),
('Parcheggio', 3),
('Noleggio biciclette', 4),
('Colazione', 5),
('Transfer aeroporto', 6),
('Late check-out', 7),
('Colazione', 10),
('Colazione', 11),
('Colazione', 12),
('Late check-out', 12),
('Colazione', 15),
('Colazione', 18),
('Colazione', 19),
('Parcheggio', 19),
('Transfer aeroporto', 22),
('Colazione', 24),
('Colazione', 26),
('Parcheggio', 30),
('Colazione', 32);
 
-- Occupanti registrati al check-in
INSERT INTO OCCUPANTE (codicePrenotazione, nome, cognome, documentoIdentita) VALUES
(3, 'Marta', 'Villa', 'OCC000001'),
(3, 'Giovanni', 'Serra', 'OCC000002'),
(5, 'Ilaria', 'Leone', 'OCC000003'),
(5, 'Tommaso', 'Pellegrini', 'OCC000004'),
(5, 'Beatrice', 'Ferri', 'OCC000005'),
(12, 'Silvia', 'Monti', 'OCC000006'),
(18, 'Daniele', 'Longo', 'OCC000007'),
(18, 'Camilla', 'Testa', 'OCC000008'),
(19, 'Lorenzo', 'Neri', 'OCC000009'),
(19, 'Arianna', 'Gentile', 'OCC000010'),
(21, 'Pietro', 'Orlando', 'OCC000011');
 
-- Pagamenti: prezzo base x moltiplicatore x notti + servizi
INSERT INTO PAGAMENTO (codicePrenotazione, importoTotale, metodo, data) VALUES
(1, 262.00, 'carta', @oggi - INTERVAL 87 DAY),
(2, 420.00, 'contanti', @oggi - INTERVAL 82 DAY),
(3, 912.00, 'carta', @oggi - INTERVAL 66 DAY),
(4, 260.00, 'bonifico', @oggi - INTERVAL 58 DAY),
(5, 1074.00, 'carta', @oggi - INTERVAL 46 DAY),
(6, 305.50, 'carta', @oggi - INTERVAL 37 DAY),
(7, 361.50, 'contanti', @oggi - INTERVAL 30 DAY),
(9, 198.00, 'carta', @oggi - INTERVAL 23 DAY),
(10, 142.00, 'bonifico', @oggi - INTERVAL 18 DAY),
(11, 214.60, 'carta', @oggi - INTERVAL 12 DAY),
(12, 355.00, 'carta', @oggi - INTERVAL 7 DAY),
(13, 528.00, 'contanti', @oggi - INTERVAL 6 DAY),
(16, 280.50, 'contanti', @oggi - INTERVAL 1 DAY),
(18, 637.00, 'carta', @oggi);
 
-- Recensioni
INSERT INTO RECENSIONE (codicePrenotazione, voto, commento, data) VALUES
(1, 5, 'Soggiorno fantastico, torneremo sicuramente!', @oggi - INTERVAL 86 DAY),
(2, 3, 'Nella media, camera un po'' rumorosa.', @oggi - INTERVAL 81 DAY),
(3, 5, 'Suite splendida, personale gentilissimo.', @oggi - INTERVAL 65 DAY),
(4, 4, 'Ottimo soggiorno, camera comoda.', @oggi - INTERVAL 57 DAY),
(5, 5, 'Vista meravigliosa dalla terrazza.', @oggi - INTERVAL 45 DAY),
(6, 2, 'Letto scomodo e poca insonorizzazione.', @oggi - INTERVAL 36 DAY),
(7, 4, 'Molto bene, qualche piccola cosa da migliorare.', @oggi - INTERVAL 29 DAY),
(10, 4, 'Camera piccola ma accogliente.', @oggi - INTERVAL 17 DAY),
(11, 3, 'Soggiorno discreto.', @oggi - INTERVAL 11 DAY),
(12, 5, 'Tutto perfetto, consigliatissimo.', @oggi - INTERVAL 6 DAY),
(13, 4, 'Camera ampia e pulita.', @oggi - INTERVAL 5 DAY);
 
-- Pulizie eseguite (le camere 'da pulire' non hanno quella dell'ultimo check-out)
INSERT INTO PULIZIA (piano, numeroCamera, data, documentoIdentitaAddetto) VALUES
(1, 101, @oggi - INTERVAL 87 DAY, 'PRS000002'),
(2, 201, @oggi - INTERVAL 82 DAY, 'PRS000005'),
(2, 202, @oggi - INTERVAL 66 DAY, 'PRS000002'),
(1, 102, @oggi - INTERVAL 58 DAY, 'PRS000005'),
(3, 303, @oggi - INTERVAL 46 DAY, 'PRS000002'),
(3, 301, @oggi - INTERVAL 37 DAY, 'PRS000005'),
(2, 203, @oggi - INTERVAL 30 DAY, 'PRS000002'),
(1, 103, @oggi - INTERVAL 23 DAY, 'PRS000005'),
(1, 101, @oggi - INTERVAL 18 DAY, 'PRS000002'),
(3, 302, @oggi - INTERVAL 12 DAY, 'PRS000005'),
(2, 201, @oggi - INTERVAL 7 DAY, 'PRS000002'),
(2, 202, @oggi - INTERVAL 6 DAY, 'PRS000005');